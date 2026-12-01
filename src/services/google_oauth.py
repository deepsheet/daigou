# -*- coding: utf-8 -*-

"""
Google 登录（OAuth 2.0 授权码流程）

只依赖 requests，不引第三方 OAuth 库，和项目「少依赖」的风格一致。

流程：
1. GET /account/google             → 生成 state 存 session，302 到 Google
2. 用户同意后 Google 回调 /account/google/callback?code=...&state=...
3. 校验 state → 用 code 换 access_token → 取 userinfo（sub / email / name / picture）
4. 按 provider_uid 找用户，找不到就用邮箱用户名建号，然后写 session 登录

安全点：
- state 每次随机、用 hmac.compare_digest 比对，防 CSRF
- 只接受 email_verified=true 的 Google 账号
- 密钥只从 config/oauthconfig.py 或环境变量读取，不落日志
"""

import hashlib
import hmac
import os
import secrets
from urllib.parse import urlencode

import requests

from src.logger import logger

DEFAULT_AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
DEFAULT_TOKEN_URL = 'https://oauth2.googleapis.com/token'
DEFAULT_USERINFO_URL = 'https://openidconnect.googleapis.com/v1/userinfo'
SCOPE = 'openid email profile'


class GoogleOAuthError(Exception):
    """Google 登录过程中的可预期错误（页面上要把 message 展示给用户）"""


def _env(name, default=''):
    return (os.environ.get(name) or default).strip()


def load_config():
    """
    读取 Google OAuth 配置。

    优先级：环境变量 > config/oauthconfig.py > 空。
    文件不存在时也返回默认空配置，保证全新克隆能直接启动。
    """
    conf = {}
    try:
        from config import oauthconfig  # type: ignore
        conf = dict(getattr(oauthconfig, 'GOOGLE_OAUTH', {}) or {})
    except Exception:
        conf = {}

    return {
        'client_id': _env('GOOGLE_CLIENT_ID', conf.get('client_id') or ''),
        'client_secret': _env('GOOGLE_CLIENT_SECRET', conf.get('client_secret') or ''),
        'redirect_uri': _env('GOOGLE_REDIRECT_URI', conf.get('redirect_uri') or ''),
        'allowed_domains': conf.get('allowed_domains') or [],
        'timeout': int(conf.get('timeout') or 15),
        # 测试用：可指向本地假 IdP，默认是 Google 官方地址
        'auth_url': _env('GOOGLE_AUTH_URL', DEFAULT_AUTH_URL),
        'token_url': _env('GOOGLE_TOKEN_URL', DEFAULT_TOKEN_URL),
        'userinfo_url': _env('GOOGLE_USERINFO_URL', DEFAULT_USERINFO_URL),
    }


def is_configured(conf=None):
    conf = conf or load_config()
    return bool(conf.get('client_id') and conf.get('client_secret'))


def resolve_redirect_uri(conf, request):
    """配置里写了就用配置，否则按当前请求拼绝对地址"""
    if conf.get('redirect_uri'):
        return conf['redirect_uri']
    return request.url_root.rstrip('/') + '/account/google/callback'


def new_state():
    return secrets.token_urlsafe(24)


def check_state(expected, received):
    if not expected or not received:
        return False
    return hmac.compare_digest(expected, received)


def build_authorize_url(conf, redirect_uri, state):
    params = {
        'client_id': conf['client_id'],
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': SCOPE,
        'state': state,
        'prompt': 'select_account',
        'access_type': 'online',
    }
    return conf['auth_url'] + '?' + urlencode(params)


def exchange_code(conf, code, redirect_uri):
    """用授权码换 access_token"""
    try:
        resp = requests.post(
            conf['token_url'],
            data={
                'code': code,
                'client_id': conf['client_id'],
                'client_secret': conf['client_secret'],
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
            },
            timeout=conf['timeout'],
        )
    except requests.RequestException as exc:
        raise GoogleOAuthError('无法连接 Google 换取令牌：%s' % exc)

    if resp.status_code != 200:
        logger.warning('Google token 交换失败 HTTP %s: %s', resp.status_code, resp.text[:300])
        raise GoogleOAuthError('Google 拒绝了这次登录（token 交换失败）')

    data = resp.json()
    access_token = data.get('access_token')
    if not access_token:
        raise GoogleOAuthError('Google 没有返回 access_token')
    return access_token


def fetch_userinfo(conf, access_token):
    """拿用户的 openid profile 信息"""
    try:
        resp = requests.get(
            conf['userinfo_url'],
            headers={'Authorization': 'Bearer %s' % access_token},
            timeout=conf['timeout'],
        )
    except requests.RequestException as exc:
        raise GoogleOAuthError('无法获取 Google 用户信息：%s' % exc)

    if resp.status_code != 200:
        logger.warning('Google userinfo 失败 HTTP %s: %s', resp.status_code, resp.text[:300])
        raise GoogleOAuthError('无法读取 Google 账号信息')

    profile = resp.json()
    if not profile.get('sub'):
        raise GoogleOAuthError('Google 返回的用户信息缺少 sub')

    email = (profile.get('email') or '').strip().lower()
    if not email:
        raise GoogleOAuthError('Google 账号没有可用的邮箱')

    # Google 对第三方应用返回的邮箱一律是已验证的（email_verified），这里再兜一层
    if profile.get('email_verified') is False:
        raise GoogleOAuthError('Google 账号邮箱未验证，无法登录')

    allowed = [d.strip().lower() for d in (conf.get('allowed_domains') or []) if d]
    if allowed:
        domain = email.rsplit('@', 1)[-1]
        if domain not in allowed:
            raise GoogleOAuthError('这个邮箱域名不允许登录：%s' % domain)

    profile['email'] = email
    return profile


def short_hash(text, size=8):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:size]
