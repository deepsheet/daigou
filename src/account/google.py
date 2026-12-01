# -*- coding: utf-8 -*-

"""
Google 登录路由

/account/google           发起授权
/account/google/callback  接收 Google 回调，换 token、取用户信息、建号/登录

用户表里靠 (provider, provider_uid) 认人，邮箱只做兜底绑定，
这样同一个 Google 账号第二次登录不会再建新用户。
"""

import re
import time

from flask import Blueprint, flash, redirect, request, session, url_for

from config import settings

from src.common import db
from src.common.auth import login_user
from src.logger import logger
from src.services import google_oauth, i18n


def _lang():
    return i18n.detect_lang(request.args.get('lang'), session.get('lang'))


def _t(key, **kwargs):
    return i18n.t(_lang(), key, **kwargs)

google_bp = Blueprint('google_auth', __name__)

STATE_KEY = 'google_oauth_state'
STATE_TS_KEY = 'google_oauth_state_ts'
STATE_TTL = 600  # 授权链接 10 分钟内有效


# ============================================================
# 用户落库
# ============================================================
def _clean_username(profile):
    """邮箱前缀 → 符合 USERNAME_RE 的登录名；不合法就退化成 g_<hash>"""
    local = (profile['email'].split('@')[0] or '')
    local = re.sub(r'[^a-zA-Z0-9_]', '', local)[:20]
    if len(local) < 3:
        local = 'g_' + google_oauth.short_hash(profile['sub'])
    return local


def _clean_nickname(profile):
    """Google 昵称可能带空格/emoji，收敛到 2-16 位的允许字符集"""
    raw = (profile.get('name') or '').strip() or profile['email'].split('@')[0]
    raw = re.sub(r'[^\w\u4e00-\u9fff-]', '', raw.replace(' ', ''))
    if len(raw) < 2:
        raw = 'User' + google_oauth.short_hash(profile['sub'], 4)
    return raw[:16]


def _unique(username_col, base, max_len):
    """返回数据库里没被占用的值：base、base1、base2……"""
    candidate = base[:max_len]
    if not db.query_one('SELECT id FROM dg_users WHERE %s=%%s' % username_col, (candidate,)):
        return candidate
    for index in range(1, 100):
        suffix = str(index)
        candidate = (base[:max_len - len(suffix)] + suffix)
        if not db.query_one('SELECT id FROM dg_users WHERE %s=%%s' % username_col, (candidate,)):
            return candidate
    return base[:max_len - 8] + google_oauth.short_hash(str(time.time()))


def find_or_create_user(profile):
    """
    按 Google 身份找用户，找不到就建一个。

    @returns {tuple} (user_row, created)
    """
    sub = profile['sub']
    email = profile['email']
    picture = (profile.get('picture') or '')[:255]

    row = db.query_one(
        'SELECT * FROM dg_users WHERE provider=%s AND provider_uid=%s',
        ('google', sub),
    )
    if row:
        # 头像/邮箱可能在 Google 侧改过，顺手同步
        if row.get('avatar_url') != picture or row.get('email') != email:
            db.execute(
                'UPDATE dg_users SET email=%s, avatar_url=%s, updated_at=NOW() WHERE id=%s',
                (email, picture, row['id']),
            )
            row = db.query_one('SELECT * FROM dg_users WHERE id=%s', (row['id'],))
        return row, False

    # 同邮箱的本地账号：直接绑定（Google 邮箱已验证）
    row = db.query_one('SELECT * FROM dg_users WHERE email=%s', (email,))
    if row:
        db.execute(
            'UPDATE dg_users SET provider=%s, provider_uid=%s, avatar_url=%s, updated_at=NOW() WHERE id=%s',
            ('google', sub, picture, row['id']),
        )
        logger.info('Google 账号绑定到已有用户 id=%s email=%s', row['id'], email)
        return db.query_one('SELECT * FROM dg_users WHERE id=%s', (row['id'],)), False

    username = _unique('username', _clean_username(profile), 32)
    nickname = _unique('nickname', _clean_nickname(profile), 16)
    uid = db.insert(
        'INSERT INTO dg_users (username, password_hash, nickname, avatar, avatar_url, email, '
        "provider, provider_uid, role, status, bio, created_at, updated_at) "
        "VALUES (%s, '', %s, %s, %s, %s, 'google', %s, 'user', 1, '', NOW(), NOW())",
        (username, nickname, '🙂', picture, email, sub),
    )
    logger.info('Google 新用户 id=%s username=%s email=%s', uid, username, email)
    return db.query_one('SELECT * FROM dg_users WHERE id=%s', (uid,)), True


# ============================================================
# 路由
# ============================================================
@google_bp.route('/google')
def start():
    conf = google_oauth.load_config()
    if not google_oauth.is_configured(conf):
        logger.warning('未配置 Google OAuth，/account/google 被访问')
        flash(_t('flash_google_not_configured'), 'warning')
        return redirect(url_for('account.login'))

    state = google_oauth.new_state()
    session[STATE_KEY] = state
    session[STATE_TS_KEY] = int(time.time())
    redirect_uri = google_oauth.resolve_redirect_uri(conf, request)
    return redirect(google_oauth.build_authorize_url(conf, redirect_uri, state))


@google_bp.route('/google/callback')
def callback():
    conf = google_oauth.load_config()
    if not google_oauth.is_configured(conf):
        flash(_t('flash_google_not_configured'), 'warning')
        return redirect(url_for('account.login'))

    # 用户在 Google 页面点了取消
    if request.args.get('error'):
        logger.info('Google 登录被取消/拒绝: %s', request.args.get('error'))
        flash(_t('flash_google_cancelled'), 'info')
        return redirect(url_for('account.login'))

    expected_state = session.pop(STATE_KEY, None)
    issued_at = session.pop(STATE_TS_KEY, 0) or 0
    if not google_oauth.check_state(expected_state, request.args.get('state')):
        logger.warning('Google 回调 state 不匹配（可能是 CSRF 或页面过期）')
        flash(_t('flash_google_state'), 'error')
        return redirect(url_for('account.login'))
    if time.time() - int(issued_at) > STATE_TTL:
        flash(_t('flash_google_expired'), 'error')
        return redirect(url_for('account.login'))

    code = request.args.get('code')
    if not code:
        flash(_t('flash_google_no_code'), 'error')
        return redirect(url_for('account.login'))

    try:
        redirect_uri = google_oauth.resolve_redirect_uri(conf, request)
        access_token = google_oauth.exchange_code(conf, code, redirect_uri)
        profile = google_oauth.fetch_userinfo(conf, access_token)
        user_row, created = find_or_create_user(profile)
    except google_oauth.GoogleOAuthError as exc:
        logger.warning('Google 登录失败: %s', exc)
        flash(str(exc), 'error')
        return redirect(url_for('account.login'))
    except Exception:
        logger.exception('Google 登录出现未预期错误')
        flash(_t('flash_google_failed'), 'error')
        return redirect(url_for('account.login'))

    if not user_row or user_row.get('status') != 1:
        flash(_t('flash_account_disabled'), 'error')
        return redirect(url_for('account.login'))

    login_user(user_row)
    flash(_t('flash_welcome_join' if created else 'flash_welcome_back',
              site=settings.SITE_NAME_EN, name=user_row['nickname']), 'success')
    logger.info('Google 登录成功 id=%s created=%s', user_row['id'], created)
    return redirect(url_for('home.index'))
