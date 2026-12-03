# -*- coding: utf-8 -*-

"""
用户中心的数据：识图记录（dg_scans）与收藏（dg_favorites）。

- 识图记录只在登录后保存，避免匿名数据无限增长。
- 收藏存商品快照，商品下架也能显示。
"""

import json

from src.common import db
from src.logger import logger


# ============================================================
# 识图记录
# ============================================================
def save_scan(scan_id, user_id, mode, detected, products, image=''):
    """登录用户的识图结果入库（失败不影响识图主流程）"""
    try:
        db.execute(
            'INSERT INTO dg_scans (scan_id, user_id, mode, detected, products, image, created_at) '
            'VALUES (%s, %s, %s, %s, %s, %s, NOW()) '
            'ON DUPLICATE KEY UPDATE mode=VALUES(mode), detected=VALUES(detected), '
            'products=VALUES(products), image=VALUES(image)',
            (
                scan_id[:32], user_id, (mode or 'mock')[:24],
                json.dumps(detected or {}, ensure_ascii=False),
                json.dumps(products or [], ensure_ascii=False),
                (image or '')[:255],
            ),
        )
    except Exception as exc:
        logger.warning('识图记录入库失败 scan_id=%s: %s', scan_id, exc)


def list_scans(user_id, limit=30):
    rows = db.query_all(
        'SELECT scan_id, mode, detected, products, image, created_at FROM dg_scans '
        'WHERE user_id=%s ORDER BY id DESC LIMIT %s',
        (user_id, int(limit)),
    )
    items = []
    for row in rows:
        try:
            detected = json.loads(row['detected'] or '{}')
        except (TypeError, ValueError):
            detected = {}
        try:
            products = json.loads(row['products'] or '[]')
        except (TypeError, ValueError):
            products = []
        items.append({
            'scan_id': row['scan_id'],
            'mode': row['mode'],
            'title': detected.get('title_en') or detected.get('title_zh') or detected.get('category') or '—',
            'category': detected.get('category') or '',
            'count': len(products),
            'top': products[0] if products else None,
            'image': row['image'] or (products[0]['image'] if products else ''),
            'created_at': row['created_at'],
        })
    return items


# ============================================================
# 收藏
# ============================================================
def is_favorite(user_id, product_id):
    if not user_id:
        return False
    row = db.query_one(
        'SELECT id FROM dg_favorites WHERE user_id=%s AND product_id=%s',
        (user_id, product_id),
    )
    return bool(row)


def toggle_favorite(user_id, product_id, snapshot):
    """
    收藏 / 取消收藏。

    @returns {bool} True = 现在已收藏，False = 已取消
    """
    row = db.query_one(
        'SELECT id FROM dg_favorites WHERE user_id=%s AND product_id=%s',
        (user_id, product_id),
    )
    if row:
        db.execute('DELETE FROM dg_favorites WHERE id=%s', (row['id'],))
        return False
    db.insert(
        'INSERT INTO dg_favorites (user_id, product_id, snapshot, created_at) VALUES (%s, %s, %s, NOW())',
        (user_id, product_id, json.dumps(snapshot or {}, ensure_ascii=False)),
    )
    return True


def list_favorites(user_id, limit=60):
    rows = db.query_all(
        'SELECT product_id, snapshot, created_at FROM dg_favorites '
        'WHERE user_id=%s ORDER BY id DESC LIMIT %s',
        (user_id, int(limit)),
    )
    items = []
    for row in rows:
        try:
            snap = json.loads(row['snapshot'] or '{}')
        except (TypeError, ValueError):
            snap = {}
        if not snap:
            continue
        snap['favorited_at'] = row['created_at']
        items.append(snap)
    return items


def favorite_ids(user_id, product_ids):
    """批量判断哪些商品已收藏（结果页/列表用）"""
    if not user_id or not product_ids:
        return set()
    rows = db.query_all(
        'SELECT product_id FROM dg_favorites WHERE user_id=%s', (user_id,)
    )
    owned = {row['product_id'] for row in rows}
    return {pid for pid in product_ids if pid in owned}

def get_scan(scan_id):
    """按 scan_id 取一条识图记录（分享页用）"""
    row = db.query_one(
        'SELECT scan_id, user_id, mode, detected, products, image, created_at '
        'FROM dg_scans WHERE scan_id=%s', (scan_id,)
    )
    if not row:
        return None
    try:
        detected = json.loads(row['detected'] or '{}')
    except (TypeError, ValueError):
        detected = {}
    try:
        products = json.loads(row['products'] or '[]')
    except (TypeError, ValueError):
        products = []
    return {
        'scan_id': row['scan_id'],
        'mode': row['mode'],
        'detected': detected,
        'products': products,
        'image': row['image'],
        'created_at': row['created_at'],
    }
