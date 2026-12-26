# -*- coding: utf-8 -*-

"""
运营后台（P1-12）

最小可用版：
- 今日概览：识图数 / 订单数 / GMV
- 订单列表（按状态、关键词筛选）+ 改状态
- 用户列表 + 禁用/启用
- 识图日志 / 反馈数

所有页面要求 admin 角色（src.common.auth.admin_required）。
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from src.common import db
from src.common.auth import admin_required
from src.logger import logger
from src.services import ali1688_sync, i18n, notifications, orders

admin_bp = Blueprint('admin', __name__)


def _lang():
    from flask import session
    return i18n.detect_lang(request.args.get('lang'), session.get('lang'))


@admin_bp.route('/')
@admin_required
def dashboard():
    lang = _lang()
    status = (request.args.get('status') or '').strip().lower()
    q = (request.args.get('q') or '').strip()

    stats = {
        'scans_today': db.query_one(
            'SELECT COUNT(*) AS n FROM dg_scans WHERE created_at >= CURDATE()')['n'],
        'orders_today': db.query_one(
            'SELECT COUNT(*) AS n FROM dg_orders WHERE created_at >= CURDATE()')['n'],
        'gmv_today': db.query_one(
            "SELECT COALESCE(SUM(total_usd), 0) AS s FROM dg_orders "
            "WHERE created_at >= CURDATE() AND status IN ('paid','sourcing','shipped','delivered')")['s'],
        'orders_total': db.query_one('SELECT COUNT(*) AS n FROM dg_orders')['n'],
        'users_total': db.query_one('SELECT COUNT(*) AS n FROM dg_users')['n'],
        'feedback_total': db.query_one('SELECT COUNT(*) AS n FROM dg_feedback')['n'],
    }

    sql = 'SELECT * FROM dg_orders WHERE 1=1'
    args = []
    if status in orders.ALL_STATUSES:
        sql += ' AND status=%s'
        args.append(status)
    if q:
        sql += ' AND (order_no LIKE %s OR email LIKE %s OR title LIKE %s)'
        like = '%%%s%%' % q
        args += [like, like, like]
    sql += ' ORDER BY id DESC LIMIT 100'
    order_rows = db.query_all(sql, tuple(args))

    users = db.query_all(
        'SELECT id, username, nickname, email, role, status, created_at FROM dg_users '
        'ORDER BY id DESC LIMIT 100'
    )
    scans = db.query_all(
        'SELECT scan_id, mode, detected, created_at FROM dg_scans ORDER BY id DESC LIMIT 30'
    )
    try:
        ali1688_status = ali1688_sync.config_status()
    except Exception as exc:  # 数据库没初始化 / 配置没填，都不该让后台打不开
        logger.warning('读取 1688 对接状态失败: %s', exc)
        ali1688_status = {'configured': False, 'total': 0, 'authorized': 0, 'active': 0,
                          'last_sync': None, 'error': str(exc), 'image_dir': ''}
    for row in scans:
        try:
            import json
            detected = json.loads(row['detected'] or '{}')
        except (TypeError, ValueError):
            detected = {}
        row['title'] = detected.get('title_en') or detected.get('title_zh') or detected.get('category') or '—'

    return render_template(
        'admin/index.html',
        lang=lang,
        status=status,
        q=q,
        stats=stats,
        order_rows=order_rows,
        users=users,
        scans=scans,
        ali1688=ali1688_status,
        next_statuses={row['order_no']: orders.next_statuses(row['status']) for row in order_rows},
        t=lambda key, **kw: i18n.t(lang, key, **kw),
    )


@admin_bp.route('/order/<order_no>/status', methods=['POST'])
@admin_required
def order_status(order_no):
    target = (request.form.get('status') or '').strip().lower()
    ok, err = orders.set_status(order_no, target)
    if ok:
        notifications.order_status_changed(order_no, target)
        flash('Order %s → %s' % (order_no, target), 'success')
    else:
        flash('Cannot change %s: %s' % (order_no, err), 'error')
    return redirect(request.referrer or url_for('admin.dashboard'))


@admin_bp.route('/user/<int:user_id>/toggle', methods=['POST'])
@admin_required
def user_toggle(user_id):
    from flask import g
    row = db.query_one('SELECT id, username, role, status FROM dg_users WHERE id=%s', (user_id,))
    if not row:
        flash('User not found', 'error')
    elif row['id'] == (g.get('user') or {}).get('id'):
        flash('You cannot disable your own account', 'error')
    elif row['role'] == 'admin':
        flash('Admin accounts cannot be disabled here', 'error')
    else:
        new_status = 0 if row['status'] == 1 else 1
        db.execute('UPDATE dg_users SET status=%s, updated_at=NOW() WHERE id=%s', (new_status, user_id))
        logger.info('管理员 %s 修改用户 %s 状态为 %s', (g.get('user') or {}).get('username'), row['username'], new_status)
        flash('User %s %s' % (row['username'], 'enabled' if new_status else 'disabled'), 'success')
    return redirect(request.referrer or url_for('admin.dashboard'))
