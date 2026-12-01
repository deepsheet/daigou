# -*- coding: utf-8 -*-

"""
站内结账（第一期：只做「下单 + 演示支付」）

设计要点：
- 用户不跳淘宝/拼多多，也不暴露外链；商品以「来源平台」的形式展示，付款在站内完成。
- 商品信息在渲染列表时放进 session，结账时按 id 取回，避免前端篡改价格。
- 支付未接真实通道：确认后订单直接记为 paid，并标注为演示环境。
"""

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
    """把本次展示过的商品放进 session，供 /checkout 按 id 取回"""
    if not products:
        return
    stored = session.get(RECENT_KEY) or {}
    for item in products:
        stored[item['id']] = {key: item.get(key) for key in KEEP_FIELDS}
    if len(stored) > MAX_RECENT:
        # 保留最近写入的一批（dict 保序，超出就丢最早的）
        stored = dict(list(stored.items())[-MAX_RECENT:])
    session[RECENT_KEY] = stored


def lookup(product_id):
    """按 id 取回之前展示过的商品；取不到返回 None"""
    stored = session.get(RECENT_KEY) or {}
    return stored.get(product_id)


def valid_email(email):
    return bool(EMAIL_RE.match((email or '').strip()))


def new_order_no():
    return 'SG' + datetime.now().strftime('%y%m%d') + secrets.token_hex(3).upper()


def create_order(product, email, user_id=None, note=''):
    """写一条订单（演示支付：直接 paid）"""
    order_no = new_order_no()
    db.insert(
        'INSERT INTO dg_orders (order_no, user_id, email, product_id, title, platform, image, '
        'price_usd, ship_usd, total_usd, status, note, created_at, paid_at) '
        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())',
        (
            order_no, user_id, email, product['id'], product.get('title_en') or product.get('title_zh') or '',
            product.get('platform') or '', product.get('image') or '',
            product.get('price_usd') or 0, product.get('ship_usd') or 0, product.get('total_usd') or 0,
            'paid', note,
        ),
    )
    logger.info('订单创建 order_no=%s product=%s total=%s', order_no, product['id'], product.get('total_usd'))
    return order_no


def get_order(order_no):
    return db.query_one('SELECT * FROM dg_orders WHERE order_no=%s', (order_no,))
