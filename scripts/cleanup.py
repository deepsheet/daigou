# -*- coding: utf-8 -*-

"""
清理脚本（P1-8）：删除过期上传图片 / 识图 JSON / 数据库识图记录。

默认保留 30 天：
    python scripts/cleanup.py --days 30 --dry-run
    python scripts/cleanup.py --days 30

清理范围：
- userdata/uploads/YYYYMMDD/*            上传原图
- userdata/scans/YYYYMMDD/*.json         识图结果 JSON
- dg_scans 里 created_at 早于阈值的记录
"""

import argparse
import os
import sys
import time

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.common import db  # noqa: E402
from src.logger import logger  # noqa: E402

DIRECTORIES = (
    os.path.join(PROJECT_ROOT, 'userdata', 'uploads'),
    os.path.join(PROJECT_ROOT, 'userdata', 'scans'),
)


def clean_files(cutoff_ts, dry_run):
    removed = 0
    for root in DIRECTORIES:
        if not os.path.isdir(root):
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            for name in filenames:
                path = os.path.join(dirpath, name)
                try:
                    if os.path.getmtime(path) >= cutoff_ts:
                        continue
                except OSError:
                    continue
                removed += 1
                print('[file] %s' % os.path.relpath(path, PROJECT_ROOT))
                if not dry_run:
                    try:
                        os.remove(path)
                    except OSError as exc:
                        logger.warning('删除文件失败 %s: %s', path, exc)
            if not dry_run and not os.listdir(dirpath) and dirpath != root:
                try:
                    os.rmdir(dirpath)
                except OSError:
                    pass
    return removed


def clean_scans(cutoff_days, dry_run):
    rows = db.query_all(
        'SELECT scan_id, created_at FROM dg_scans WHERE created_at < (NOW() - INTERVAL %s DAY)',
        (int(cutoff_days),),
    )
    for row in rows:
        print('[scan] %s (%s)' % (row['scan_id'], row['created_at']))
        if not dry_run:
            db.execute('DELETE FROM dg_scans WHERE scan_id=%s', (row['scan_id'],))
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description='清理过期上传与识图记录')
    parser.add_argument('--days', type=int, default=30)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)

    cutoff_ts = time.time() - args.days * 86400
    files = clean_files(cutoff_ts, args.dry_run)
    scans = clean_scans(args.days, args.dry_run)
    print('done: files=%d scans=%d days=%d%s' % (files, scans, args.days,
                                                 ' (dry-run)' if args.dry_run else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
