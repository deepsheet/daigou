# -*- coding: utf-8 -*-

"""
价格提醒检查（P1）

遍历 dg_price_alerts 里 active 的提醒：当前到手价 <= 目标价 → 发邮件 + 标记 triggered。
当前价用创建提醒时保存的商品快照（真实数据接入后换成实时报价即可）。

用法：
    python scripts/price_alert_worker.py --dry-run
    python scripts/price_alert_worker.py
"""

import argparse
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.services import alerts, notifications  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description='价格提醒检查')
    parser.add_argument('--dry-run', action='store_true', help='只打印，不发邮件、不改状态')
    args = parser.parse_args(argv)

    rows = alerts.list_active()
    triggered = 0
    for alert in rows:
        try:
            snapshot = json.loads(alert['snapshot'] or '{}')
        except (TypeError, ValueError):
            snapshot = {}
        current = alerts.current_price(snapshot)
        target = float(alert['target_usd'] or 0)
        if not current or current > target:
            continue
        print('[hit] alert_id=%s %s current=$%.2f target=$%.2f' % (alert['id'], alert['product_id'], current, target))
        if not args.dry_run:
            notifications.price_alert(alert, snapshot, current)
            alerts.mark_triggered(alert['id'])
            triggered += 1

    print('done: active=%d triggered=%d%s' % (len(rows), triggered, ' (dry-run)' if args.dry_run else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
