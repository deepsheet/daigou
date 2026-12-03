# -*- coding: utf-8 -*-

"""
CSRF 防护（P2）

- 每个会话一个 token，表单里放隐藏字段 _csrf；fetch 请求用 X-CSRF-Token 头。
- 所有 POST/PUT/DELETE 默认校验；/api/* 与 /feedback 走 JSON，单独放行（后续可加 header 校验）。
- 校验失败返回 400（页面会显示 400 错误页）。
"""

import secrets

from flask import abort, request, session

SESSION_KEY = '_csrf_token'
EXEMPT_PREFIXES = ('/api/',)
EXEMPT_PATHS = ('/feedback',)
SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS', 'TRACE')


def token():
    """取当前会话的 CSRF token（没有就生成）"""
    value = session.get(SESSION_KEY)
    if not value:
        value = secrets.token_urlsafe(24)
        session[SESSION_KEY] = value
    return value


def validate(value):
    expected = session.get(SESSION_KEY)
    return bool(expected and value and secrets.compare_digest(str(expected), str(value)))


def check():
    """before_request 钩子里调用；不通过直接 400"""
    if request.method in SAFE_METHODS:
        return None
    path = request.path or ''
    if path.startswith(EXEMPT_PREFIXES) or path in EXEMPT_PATHS:
        return None
    value = request.form.get('_csrf') or request.headers.get('X-CSRF-Token')
    if not value and request.is_json:
        value = (request.get_json(silent=True) or {}).get('_csrf')
    if not validate(value):
        abort(400, description='CSRF token missing or invalid')
    return None
