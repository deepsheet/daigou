# -*- coding: utf-8 -*-

"""
站内结账（第一期：只做「下单 + 演示支付」）

设计要点：
- 用户不跳淘宝/拼多多，也不暴露外链；商品以「来源平台」的形式展示，付款在站内完成。
- 商品信息在渲染列表时放进 session，结账时按 id 取回，避免前端篡改价格。
- 支付未接真实通道：确认后订单直接记为 paid，并标注为演示环境。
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
KEEP_FIELDS = ('id', 'title_zh', 'title_en', 'image', 'emoji', 'platform', 'platform_name',
               'platform_name_zh', 'price_usd', 'ship_usd', 'total_usd', 'seller_en', 'seller_zh',
               'rating', 'sold')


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
    # 回填 session，后续结账更快
    stored[product_id] = snap
    session[RECENT_KEY] = stored
    return snap


def valid_email(email):
    return bool(EMAIL_RE.match((email or '').strip()))


def new_order_no():
    return 'SG' + datetime.now().strftime('%y%m%d') + secrets.token_hex(3).upper()


def create_order(product, email, user_id=None, note='', size_label='',
                 price_usd=None, ship_usd=None, total_usd=None):
    """写一条订单（演示支付：直接 paid）；选中码数时用该码数的价格"""
    order_no = new_order_no()
    db.insert(
        'INSERT INTO dg_orders (order_no, user_id, email, product_id, title, platform, image, '
        'price_usd, ship_usd, total_usd, size_label, status, note, created_at, paid_at) '
        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())',
        (
            order_no, user_id, email, product['id'], product.get('title_en') or product.get('title_zh') or '',
            product.get('platform') or '', product.get('image') or '',
            price_usd if price_usd is not None else (product.get('price_usd') or 0),
            ship_usd if ship_usd is not None else (product.get('ship_usd') or 0),
            total_usd if total_usd is not None else (product.get('total_usd') or 0),
            (size_label or '')[:16], 'paid', note,
        ),
    )
    logger.info('订单创建 order_no=%s product=%s total=%s', order_no, product['id'], product.get('total_usd'))
    return order_no


def get_order(order_no):
    return db.query_one('SELECT * FROM dg_orders WHERE order_no=%s', (order_no,))
