# -*- coding: utf-8 -*-

"""
价格提醒（P1）

- 详情页提交「低于目标价通知我」→ 写入 dg_price_alerts；
- scripts/price_alert_worker.py 定期检查，命中就发邮件并标记 triggered；
- 同一邮箱 + 商品只保留一条 active，避免重复轰炸。
"""

import json

from src.common import db
from src.logger import logger


def create_or_update(email, product_id, target_usd, snapshot=None, user_id=None):
    """
    新建/更新一条价格提醒。

    @returns {tuple} (alert_id, created)
    """
    email = (email or '').strip().lower()
    row = db.query_one(
        "SELECT id FROM dg_price_alerts WHERE email=%s AND product_id=%s AND status='active'",
        (email, product_id),
    )
    payload = json.dumps(snapshot or {}, ensure_ascii=False)
    if row:
        db.execute(
            'UPDATE dg_price_alerts SET target_usd=%s, snapshot=%s WHERE id=%s',
            (round(float(target_usd), 2), payload, row['id']),
        )
        return row['id'], False
    alert_id = db.insert(
        "INSERT INTO dg_price_alerts (email, user_id, product_id, target_usd, snapshot, status, created_at) "
        "VALUES (%s, %s, %s, %s, %s, 'active', NOW())",
        (email, user_id, product_id, round(float(target_usd), 2), payload),
    )
    return alert_id, True


def list_active(limit=200):
    return db.query_all(
        "SELECT id, email, product_id, target_usd, snapshot, created_at FROM dg_price_alerts "
        "WHERE status='active' ORDER BY id ASC LIMIT %s",
        (int(limit),),
    )


def list_for_email(email, limit=50):
    rows = db.query_all(
        'SELECT id, product_id, target_usd, snapshot, status, created_at, triggered_at '
        'FROM dg_price_alerts WHERE email=%s ORDER BY id DESC LIMIT %s',
        ((email or '').lower(), int(limit)),
    )
    items = []
    for row in rows:
        item = dict(row)
        try:
            snap = json.loads(row['snapshot'] or '{}')
        except (TypeError, ValueError):
            snap = {}
        item['snapshot_title'] = snap.get('title_en') or snap.get('title_zh') or item['product_id']
        item['product_image'] = snap.get('image') or ''
        item['current_usd'] = snap.get('total_usd') or 0
        items.append(item)
    return items


def cancel(alert_id, email):
    """取消（只能取消自己邮箱的）"""
    row = db.query_one('SELECT id, email FROM dg_price_alerts WHERE id=%s', (alert_id,))
    if not row:
        return False
    if (row['email'] or '').lower() != (email or '').strip().lower():
        return False
    if row:
        db.execute("UPDATE dg_price_alerts SET status='cancelled' WHERE id=%s", (alert_id,))
        return True
    return False


def cancel_by_id(alert_id):
    """按 id 取消（调用方已确认权限）"""
    db.execute("UPDATE dg_price_alerts SET status='cancelled' WHERE id=%s", (alert_id,))
    return True


def mark_triggered(alert_id):
    db.execute(
        "UPDATE dg_price_alerts SET status='triggered', triggered_at=NOW() WHERE id=%s",
        (alert_id,),
    )
    logger.info('价格提醒已触发 alert_id=%s', alert_id)


def current_price(snapshot):
    """当前到手价：优先用快照里的 total_usd"""
    try:
        return float((snapshot or {}).get('total_usd') or 0)
    except (TypeError, ValueError):
        return 0.0
