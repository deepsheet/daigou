# -*- coding: utf-8 -*-

"""
登录态与权限

- web_server.py 注册全局 before_request：每个请求把当前用户挂到 g.user。
- 页面/接口用 @login_required / @admin_required 守卫。
- 角色只有两级：admin（管理员）/ user（普通用户）。
"""

from functools import wraps

from flask import abort, g, redirect, request, session, url_for

from src.common import db


def load_current_user():
    """请求前加载当前用户（禁用账号即时生效：session 清除）"""
    g.user = None
    uid = session.get('user_id')
    if not uid:
        return
    row = db.query_one(
        'SELECT id, username, nickname, avatar, avatar_url, email, provider, role, status, bio, created_at '
        'FROM dg_users WHERE id=%s',
        (uid,),
    )
    if not row or row['status'] != 1:
        session.clear()
        return
    g.user = row


def login_user(user):
    session.clear()
    session['user_id'] = user['id']
    session.permanent = True


def logout_user():
    session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.get('user'):
            return redirect(url_for('account.login', next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = g.get('user')
        if not user:
            return redirect(url_for('account.login', next=request.path))
        if user['role'] != 'admin':
            abort(403)
        return view(*args, **kwargs)

    return wrapped
