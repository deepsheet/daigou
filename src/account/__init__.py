# -*- coding: utf-8 -*-

"""账户模块：注册 / 登录 / 登出"""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from config import settings
from src.common import db
from src.common.auth import login_user, logout_user
from src.common.utils import validate_nickname, validate_username
from src.logger import logger

account_bp = Blueprint('account', __name__)


@account_bp.route('/register', methods=['GET', 'POST'])
def register():
    if g.user:
        return redirect(url_for('home.index'))

    form = {'username': '', 'nickname': ''}
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        nickname = (request.form.get('nickname') or '').strip()
        password = request.form.get('password') or ''
        password2 = request.form.get('password2') or ''
        form = {'username': username, 'nickname': nickname}

        error = None
        if validate_username(username):
            error = validate_username(username)
        elif validate_nickname(nickname):
            error = validate_nickname(nickname)
        elif len(password) < settings.MIN_PASSWORD_LEN:
            error = '密码至少 %d 位' % settings.MIN_PASSWORD_LEN
        elif password != password2:
            error = '两次输入的密码不一致'
        elif db.query_one('SELECT id FROM dg_users WHERE username=%s', (username,)):
            error = '登录名已被占用'
        elif db.query_one('SELECT id FROM dg_users WHERE nickname=%s', (nickname,)):
            error = '昵称已被占用'

        if error:
            flash(error, 'error')
        else:
            uid = db.insert(
                'INSERT INTO dg_users (username, password_hash, nickname, avatar, role, status, bio, created_at, updated_at) '
                "VALUES (%s, %s, %s, %s, 'user', 1, %s, NOW(), NOW())",
                (username, generate_password_hash(password), nickname, '🙂', ''),
            )
            logger.info('新用户注册 id=%s username=%s', uid, username)
            row = db.query_one('SELECT * FROM dg_users WHERE id=%s', (uid,))
            login_user(row)
            flash('欢迎加入 %s，%s！' % (settings.SITE_NAME_EN, nickname), 'success')
            return redirect(url_for('home.index'))

    return render_template('account/register.html', form=form)


@account_bp.route('/login', methods=['GET', 'POST'])
def login():
    if g.user:
        return redirect(url_for('home.index'))

    next_path = request.values.get('next') or ''
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''
        row = db.query_one('SELECT * FROM dg_users WHERE username=%s', (username,))

        if not row:
            flash('登录名或密码不正确', 'error')
        elif row['status'] != 1:
            flash('该账号已被禁用，请联系管理员', 'error')
        elif not check_password_hash(row['password_hash'], password):
            flash('登录名或密码不正确', 'error')
        else:
            login_user(row)
            flash('欢迎回来，%s' % row['nickname'], 'success')
            if next_path.startswith('/') and not next_path.startswith('//'):
                return redirect(next_path)
            return redirect(url_for('home.index'))

    return render_template('account/login.html', next=next_path)


@account_bp.route('/logout', methods=['POST'])
def logout():
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('home.index'))
