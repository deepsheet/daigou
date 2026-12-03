# -*- coding: utf-8 -*-

"""
站内结账 / 订单

- 商品信息在渲染列表时放进 session，结账时按 id 取回，避免前端篡改价格。
- 支付未接真实通道：确认后订单直接记为 paid，并标注为演示环境。
- 订单带收货地址（JSON）与状态时间线（dg_order_events）。
"""

import json
import os
import re
import secrets
from datetime import datetime

from flask import session

from src.common import db
from src.logger import logger

RECENT_KEY = 'recent_products'
MAX_RECENT = 120

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$')

# 结账只需要这些字段，避免把整条商品都塞进 session
KEEP_FIELDS = ('id', 'title_zh', 'title_en', 'title_i18n', 'image', 'emoji', 'platform', 'platform_name',
               'platform_name_zh', 'price_usd', 'ship_usd', 'total_usd', 'seller_en', 'seller_zh',
               'rating', 'sold')

# ============================================================
# 收货地址
# ============================================================
ADDRESS_FIELDS = ('recipient', 'phone', 'country', 'state', 'city', 'postal', 'line1', 'line2')
ADDRESS_REQUIRED = ('recipient', 'phone', 'country', 'state', 'city', 'postal', 'line1')
ADDRESS_MAX = {'recipient': 60, 'phone': 32, 'country': 2, 'state': 60, 'city': 60,
               'postal': 16, 'line1': 120, 'line2': 120}

COUNTRIES = (
    ('US', 'United States'), ('CA', 'Canada'), ('GB', 'United Kingdom'),
    ('AU', 'Australia'), ('DE', 'Germany'), ('FR', 'France'), ('ES', 'Spain'),
    ('MX', 'Mexico'), ('JP', 'Japan'), ('SG', 'Singapore'),
)

# ============================================================
# 订单状态
# ============================================================
STATUS_TRANSITIONS = {
    'paid': ('sourcing', 'cancelled', 'refunded'),
    'sourcing': ('shipped', 'cancelled', 'refunded'),
    'shipped': ('delivered', 'refunded'),
    'delivered': ('refunded',),
    'cancelled': (),
    'refunded': (),
}
ALL_STATUSES = ('paid', 'sourcing', 'shipped', 'delivered', 'cancelled', 'refunded')


def next_statuses(status):
    return STATUS_TRANSITIONS.get(status, ())


def remember(products):
    """
    把本次展示过的商品放进 session（快路径）并落库（兜底）。

    落库之后，详情页/结账链接可以随便分享：别人没有这个 session 也能查得到。
    """
    if not products:
        return
    stored = session.get(RECENT_KEY) or {}
    snaps = []
    for item in products:
        snapshot = {key: item.get(key) for key in KEEP_FIELDS}
        stored[item['id']] = snapshot
        snaps.append(snapshot)
    if len(stored) > MAX_RECENT:
        stored = dict(list(stored.items())[-MAX_RECENT:])
    session[RECENT_KEY] = stored
    _persist(snaps)


def _persist(snapshots):
    """批量 upsert 商品快照（失败不影响页面）"""
    rows = []
    for snap in snapshots:
        rows.append((snap['id'], json.dumps(snap, ensure_ascii=False)))
    if not rows:
        return
    try:
        for start in range(0, len(rows), 50):
            chunk = rows[start:start + 50]
            placeholders = ','.join(['(%s, %s, NOW(), NOW())'] * len(chunk))
            args = [value for row in chunk for value in row]
            db.execute(
                'INSERT INTO dg_products (id, payload, created_at, updated_at) VALUES ' + placeholders +
                ' ON DUPLICATE KEY UPDATE payload=VALUES(payload), updated_at=NOW()',
                tuple(args),
            )
    except Exception as exc:  # 表没建好时也不要影响页面
        logger.warning('商品快照落库失败: %s', exc)


def lookup(product_id):
    """按 id 取商品：先看 session，再查数据库（分享链接时只有数据库里有）"""
    stored = session.get(RECENT_KEY) or {}
    hit = stored.get(product_id)
    if hit:
        return hit
    try:
        row = db.query_one('SELECT payload FROM dg_products WHERE id=%s', (product_id,))
    except Exception as exc:
        logger.warning('商品快照查询失败: %s', exc)
        return None
    if not row:
        return None
    try:
        snap = json.loads(row['payload'])
    except (TypeError, ValueError):
        return None
    stored[product_id] = snap
    session[RECENT_KEY] = stored
    return snap


def valid_email(email):
    return bool(EMAIL_RE.match((email or '').strip()))


def mask_email(email):
    """j***@example.com：订单页只展示打码后的邮箱"""
    email = (email or '').strip()
    if '@' not in email:
        return '***'
    local, domain = email.split('@', 1)
    if len(local) <= 1:
        return '*@' + domain
    return local[0] + '***@' + domain


def normalize_address(form):
    """
    从表单里取出收货信息并校验。

    @returns {tuple} (address_dict | None, error_field | None)
    """
    data = {}
    for field in ADDRESS_FIELDS:
        value = (form.get(field) or '').strip()
        data[field] = value[:ADDRESS_MAX[field]]
    data['country'] = (data['country'] or 'US').upper()[:2]

    for field in ADDRESS_REQUIRED:
        if not data[field]:
            return None, field
    if not re.match(r'^[0-9+\-() ]{6,32}$', data['phone']):
        return None, 'phone'
    return data, None


def address_lines(address):
    """给模板用的地址摘要行"""
    if not address:
        return []
    lines = [address.get('line1') or '', address.get('line2') or '']
    tail = ', '.join(x for x in (address.get('city'), address.get('state'), address.get('postal')) if x)
    if tail:
        lines.append(tail)
    lines.append(address.get('country') or '')
    return [line for line in lines if line]


def new_order_no():
    return 'SG' + datetime.now().strftime('%y%m%d') + secrets.token_hex(3).upper()


def create_order(product, email, user_id=None, note='', size_label='',
                 price_usd=None, ship_usd=None, total_usd=None, address=None,
                 currency='USD', fx_rate=1.0):
    """写一条订单（演示支付：直接 paid），并记录第一条状态事件"""
    order_no = new_order_no()
    address_json = json.dumps(address, ensure_ascii=False) if address else None
    db.insert(
        'INSERT INTO dg_orders (order_no, user_id, email, address, product_id, title, platform, image, '
        'price_usd, ship_usd, total_usd, currency, fx_rate, total_local, size_label, status, '
        'status_updated_at, note, created_at, paid_at) '
        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s, NOW(), NOW())',
        (
            order_no, user_id, email, address_json, product['id'],
            product.get('title_en') or product.get('title_zh') or '',
            product.get('platform') or '', product.get('image') or '',
            price_usd if price_usd is not None else (product.get('price_usd') or 0),
            ship_usd if ship_usd is not None else (product.get('ship_usd') or 0),
            total_usd if total_usd is not None else (product.get('total_usd') or 0),
            (currency or 'USD')[:3].upper(), float(fx_rate or 1),
            round((total_usd if total_usd is not None else (product.get('total_usd') or 0)) * float(fx_rate or 1), 2),
            (size_label or '')[:16], 'paid', note,
        ),
    )
    add_event(order_no, 'paid', note or 'payment received (demo)')
    logger.info('订单创建 order_no=%s product=%s total=%s', order_no, product['id'],
                total_usd if total_usd is not None else (product.get('total_usd') or 0))
    return order_no


def add_event(order_no, status, note=''):
    try:
        db.insert(
            'INSERT INTO dg_order_events (order_no, status, note, created_at) VALUES (%s, %s, %s, NOW())',
            (order_no, status, (note or '')[:255]),
        )
    except Exception as exc:
        logger.warning('写入订单事件失败 order_no=%s: %s', order_no, exc)


def set_status(order_no, status, note=''):
    """
    推进订单状态（只允许合法流转）。

    @returns {tuple} (ok, error)
    """
    order = get_order(order_no)
    if not order:
        return False, 'not_found'
    if status not in ALL_STATUSES:
        return False, 'bad_status'
    if status not in next_statuses(order['status']):
        return False, 'bad_transition'
    db.execute('UPDATE dg_orders SET status=%s, status_updated_at=NOW() WHERE order_no=%s',
               (status, order_no))
    add_event(order_no, status, note)
    logger.info('订单状态变更 order_no=%s %s -> %s', order_no, order['status'], status)
    return True, ''


def get_order(order_no):
    return db.query_one('SELECT * FROM dg_orders WHERE order_no=%s', (order_no,))


def get_order_with_extras(order_no):
    """订单 + 解析后的地址 + 状态时间线"""
    order = get_order(order_no)
    if not order:
        return None, [], []
    try:
        address = json.loads(order['address']) if order.get('address') else None
    except (TypeError, ValueError):
        address = None
    events = db.query_all(
        'SELECT status, note, created_at FROM dg_order_events WHERE order_no=%s ORDER BY id ASC',
        (order_no,),
    )
    return order, address, events


def order_owner(order, user):
    """当前登录用户是否是这个订单的主人（按 user_id 或邮箱）"""
    if not order or not user:
        return False
    if order.get('user_id') and user.get('id') == order.get('user_id'):
        return True
    return bool(order.get('email') and user.get('email') and
                order['email'].lower() == user['email'].lower())


def list_orders(user_id=None, email=None, limit=50):
    """用户中心用：按 user_id 或邮箱查订单"""
    conditions = []
    args = []
    if user_id:
        conditions.append('user_id=%s')
        args.append(user_id)
    if email:
        conditions.append('LOWER(email)=%s')
        args.append((email or '').lower())
    if not conditions:
        return []
    sql = ('SELECT * FROM dg_orders WHERE (' + ' OR '.join(conditions) + ') '
           'ORDER BY id DESC LIMIT %s')
    args.append(int(limit))
    return db.query_all(sql, tuple(args))
