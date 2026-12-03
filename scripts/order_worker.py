# -*- coding: utf-8 -*-

"""
订单自动推进 + 超时提醒（P1）

规则（阈值都在 config/settings.py，可用 DG_ 环境变量覆盖）：
    paid      → sourcing   超过 DG_AUTO_SOURCING_HOURS（默认 24h）
    sourcing  → shipped    超过 DG_AUTO_SHIP_HOURS（默认 72h）
    shipped   → delivered  超过 DG_AUTO_DELIVER_HOURS（默认 168h）
    paid 超过 DG_PAID_REMINDER_HOURS（默认 12h）且还没发过提醒 → 发一次提醒邮件

每次变更都会：写 dg_order_events + 发状态通知邮件（console 后端写 userdata/emails/）。

用法：
    python scripts/order_worker.py --dry-run
    python scripts/order_worker.py

Windows 计划任务里可以每天跑一次，或配合 scripts/run_workers.ps1 循环。
"""

import argparse
import os
import sys
from datetime import datetime, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from config import settings  # noqa: E402
from src.common import db  # noqa: E402
from src.logger import logger  # noqa: E402
from src.services import notifications, orders  # noqa: E402


def hours_since(value, now=None):
    """距离某个时间点过了多少小时；取不到时间返回 0"""
    if not value:
        return 0.0
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        delta = now - value
    except TypeError:
        return 0.0
    return max(0.0, delta.total_seconds() / 3600.0)


def decide(order, now=None):
    """
    纯函数：根据订单当前状态和停留时长，返回应该推进到的状态（或 None）。

    @returns {str|None}
    """
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    status = order.get('status')
    reference = order.get('status_updated_at') or order.get('created_at')
    age = hours_since(reference, now)

    if status == 'paid' and age >= settings.AUTO_SOURCING_HOURS:
        return 'sourcing'
    if status == 'sourcing' and age >= settings.AUTO_SHIP_HOURS:
        return 'shipped'
    if status == 'shipped' and age >= settings.AUTO_DELIVER_HOURS:
        return 'delivered'
    return None


def needs_reminder(order, now=None):
    """paid 超过提醒阈值、且还没提醒过"""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    if order.get('status') != 'paid':
        return False
    if hours_since(order.get('created_at'), now) < settings.PAID_REMINDER_HOURS:
        return False
    return not _reminder_sent(order['order_no'])


def _reminder_sent(order_no):
    row = db.query_one(
        "SELECT id FROM dg_order_events WHERE order_no=%s AND note LIKE 'reminder%%' LIMIT 1",
        (order_no,),
    )
    return bool(row)


def main(argv=None):
    parser = argparse.ArgumentParser(description='订单自动推进 + 超时提醒')
    parser.add_argument('--dry-run', action='store_true', help='只打印，不改数据')
    parser.add_argument('--limit', type=int, default=200)
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = db.query_all(
        "SELECT * FROM dg_orders WHERE status IN ('paid','sourcing','shipped') ORDER BY id ASC LIMIT %s",
        (args.limit,),
    )
    advanced = reminded = 0
    for order in rows:
        target = decide(order, now)
        if target:
            print('[advance] %s %s -> %s' % (order['order_no'], order['status'], target))
            if not args.dry_run:
                ok, err = orders.set_status(order['order_no'], target, note='auto')
                if ok:
                    notifications.order_status_changed(order['order_no'], target)
                    advanced += 1
                else:
                    logger.warning('自动推进失败 %s: %s', order['order_no'], err)
            continue

        if needs_reminder(order, now):
            print('[remind]  %s paid for %.1fh' % (order['order_no'], hours_since(order.get('created_at'), now)))
            if not args.dry_run:
                orders.add_event(order['order_no'], 'paid', 'reminder sent')
                notifications.order_reminder(order['order_no'], int(hours_since(order.get('created_at'), now)))
                reminded += 1

    print('done: advanced=%d reminded=%d scanned=%d%s' % (advanced, reminded, len(rows),
                                                          ' (dry-run)' if args.dry_run else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
