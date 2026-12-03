# -*- coding: utf-8 -*-

"""账户模块：注册 / 登录 / 登出"""

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from config import settings
from src.common import db
from src.common.auth import login_required, login_user, logout_user
from src.common.utils import validate_nickname, validate_username
from src.logger import logger
from src.services import addresses, alerts, i18n, library, orders


def _lang():
    return i18n.detect_lang(request.args.get('lang'), session.get('lang'))


def _t(key, **kwargs):
    return i18n.t(_lang(), key, **kwargs)

account_bp = Blueprint('account', __name__)


@account_bp.route('/register', methods=['GET', 'POST'])
def register():
    if g.user:
        return redirect(url_for('home.index'))

    form = {'username': '', 'nickname': '', 'email': ''}
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        nickname = (request.form.get('nickname') or '').strip()
        email = (request.form.get('email') or '').strip().lower()
        password = request.form.get('password') or ''
        password2 = request.form.get('password2') or ''
        form = {'username': username, 'nickname': nickname, 'email': email}

        error = None
        if validate_username(username):
            error = validate_username(username, _lang())
        elif validate_nickname(nickname, _lang()):
            error = validate_nickname(nickname, _lang())
        elif len(password) < settings.MIN_PASSWORD_LEN:
            error = _t('flash_pw_short', n=settings.MIN_PASSWORD_LEN)
        elif password != password2:
            error = _t('flash_pw_mismatch')
        elif db.query_one('SELECT id FROM dg_users WHERE username=%s', (username,)):
            error = _t('flash_username_taken')
        elif db.query_one('SELECT id FROM dg_users WHERE nickname=%s', (nickname,)):
            error = _t('flash_nickname_taken')
        elif email and not orders.valid_email(email):
            error = _t('flash_email_bad')
        elif email and db.query_one('SELECT id FROM dg_users WHERE LOWER(email)=%s', (email,)):
            error = _t('flash_email_taken')

        if error:
            flash(error, 'error')
        else:
            uid = db.insert(
                'INSERT INTO dg_users (username, password_hash, nickname, email, avatar, role, status, bio, created_at, updated_at) '
                "VALUES (%s, %s, %s, %s, %s, 'user', 1, %s, NOW(), NOW())",
                (username, generate_password_hash(password), nickname, email or None, '🙂', ''),
            )
            logger.info('新用户注册 id=%s username=%s', uid, username)
            row = db.query_one('SELECT * FROM dg_users WHERE id=%s', (uid,))
            login_user(row)
            flash(_t('flash_welcome_join', site=settings.SITE_NAME_EN, name=nickname), 'success')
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
            flash(_t('flash_login_bad'), 'error')
        elif row['status'] != 1:
            flash(_t('flash_account_disabled'), 'error')
        elif not check_password_hash(row['password_hash'], password):
            flash(_t('flash_login_bad'), 'error')
        else:
            login_user(row)
            flash(_t('flash_welcome_back', name=row['nickname']), 'success')
            if next_path.startswith('/') and not next_path.startswith('//'):
                return redirect(next_path)
            return redirect(url_for('home.index'))

    return render_template('account/login.html', next=next_path)


@account_bp.route('/logout', methods=['POST'])
def logout():
    logout_user()
    flash(_t('flash_logged_out'), 'info')
    return redirect(url_for('home.index'))


# ============================================================
# 账户中心：识图记录 / 我的订单 / 收藏
# ============================================================
@account_bp.route('/')
@login_required
def profile():
    lang = _lang()
    tab = (request.args.get('tab') or 'scans').strip().lower()
    if tab not in ('scans', 'orders', 'favorites', 'alerts'):
        tab = 'scans'

    user = g.user
    scans = library.list_scans(user['id']) if tab == 'scans' else []
    user_orders = orders.list_orders(user_id=user['id'], email=user.get('email')) if tab == 'orders' else []
    favorites = library.list_favorites(user['id']) if tab == 'favorites' else []
    price_alerts = alerts.list_for_email(user.get('email')) if tab == 'alerts' and user.get('email') else []

    return render_template(
        'account/profile.html',
        lang=lang,
        tab=tab,
        scans=scans,
        orders=user_orders,
        favorites=favorites,
        price_alerts=price_alerts,
        t=lambda key, **kw: i18n.t(lang, key, **kw),
        status_labels={s: i18n.t(lang, 'status_' + s) for s in orders.ALL_STATUSES},
    )


# ============================================================
# 地址簿（P1）
# ============================================================
@account_bp.route('/addresses', methods=['GET', 'POST'])
@login_required
def addresses_page():
    lang = _lang()
    user_id = g.user['id']
    error = ''
    form = {field: '' for field in addresses.FIELDS}

    if request.method == 'POST':
        action = (request.form.get('action') or 'save').strip()
        address_id = request.form.get('address_id') or ''

        if action == 'delete' and address_id:
            addresses.delete(int(address_id), user_id)
            flash(_t('addr_deleted'), 'success')
            return redirect(url_for('account.addresses_page'))

        if action == 'default' and address_id:
            addresses.set_default(int(address_id), user_id)
            flash(_t('addr_default_set'), 'success')
            return redirect(url_for('account.addresses_page'))

        data, addr_error = orders.normalize_address(request.form)
        if addr_error:
            error = _t('addr_phone_bad' if addr_error == 'phone' else 'addr_required')
            form = {field: (request.form.get(field) or '').strip() for field in addresses.FIELDS}
        else:
            make_default = bool(request.form.get('is_default'))
            if address_id:
                addresses.update(int(address_id), user_id, data)
                if make_default:
                    addresses.set_default(int(address_id), user_id)
                flash(_t('addr_saved'), 'success')
            else:
                addresses.create(user_id, data, make_default=make_default)
                flash(_t('addr_saved'), 'success')
            return redirect(url_for('account.addresses_page'))

    edit_id = (request.args.get('edit') or '').strip()
    if edit_id and request.method == 'GET':
        row = addresses.get(int(edit_id), user_id)
        if row:
            form = addresses.to_dict(row)

    return render_template(
        'account/addresses.html',
        items=addresses.list_for_user(user_id),
        form=form,
        edit_id=edit_id,
        error=error,
        countries=orders.COUNTRIES,
        t=lambda key, **kw: i18n.t(lang, key, **kw),
    )


# ============================================================
# 修改密码（P1）
# ============================================================
@account_bp.route('/password', methods=['GET', 'POST'])
@login_required
def password():
    lang = _lang()
    error = ''

    if request.method == 'POST':
        current = request.form.get('current') or ''
        new = request.form.get('new') or ''
        new2 = request.form.get('new2') or ''
        row = db.query_one('SELECT * FROM dg_users WHERE id=%s', (g.user['id'],))

        if not row or not check_password_hash(row['password_hash'], current):
            error = _t('pw_bad_current')
        elif len(new) < settings.MIN_PASSWORD_LEN:
            error = _t('flash_pw_short', n=settings.MIN_PASSWORD_LEN)
        elif new != new2:
            error = _t('flash_pw_mismatch')
        elif new == current:
            error = _t('pw_same')
        else:
            db.execute('UPDATE dg_users SET password_hash=%s, updated_at=NOW() WHERE id=%s',
                       (generate_password_hash(new), g.user['id']))
            logger.info('用户修改密码 id=%s', g.user['id'])
            flash(_t('pw_changed'), 'success')
            return redirect(url_for('account.profile'))

    return render_template('account/password.html', error=error,
                           t=lambda key, **kw: i18n.t(lang, key, **kw))
