#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
1688 货源同步

做什么：
    按关键词从 1688 开放平台拉商品 → 只留「已授权」货源 → 按规则算出前台零售价并锁定
    → 把商品图转存到本站 → 写进 dg_1688_catalog（前台列表）+ dg_products（详情快照）

用法：
    python scripts/sync_1688.py --dry-run                       # 只看会同步什么，不写库
    python scripts/sync_1688.py --keyword 帆布鞋 --keyword 托特包
    python scripts/sync_1688.py --limit 50 --prune 14           # 顺带把 14 天没同步到的下架
    python scripts/sync_1688.py --allow-unknown                 # 允许「授权状态未知」的货上架

前置：
    1. config/ali1688config.py 填好 appkey / appsecret（格式见 example）
    2. python scripts/init_db.py  建好 dg_1688_catalog 表
    3. 应用已在开放平台拿到「商品搜索」接口权限

没有 Key 也能演练：设置 DG_1688_FIXTURE=tests/fixtures/1688_search.json，
此时只会被授权过滤挡下（fixture 没带授权标记），用来验证过滤逻辑是通的。
"""

import argparse
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from config import settings  # noqa: E402
from src.logger import logger  # noqa: E402
from src.services import ali1688_sync  # noqa: E402
from src.services.sources.ali1688 import load_config  # noqa: E402


def print_stats(stats):
    print('关键词        : %s' % ', '.join(stats['keywords']))
    print('抓取 / 上架   : %d / %d' % (stats['fetched'], stats['kept']))
    print('未授权丢弃    : %d' % stats['skipped_unauthorized'])
    print('授权未知丢弃  : %d' % stats['skipped_unknown_auth'])
    print('价格锁定      : %d 条（沿用旧锁 %d 条）' % (stats['priced'], stats['reused_lock']))
    print('图片转存      : %d 张' % stats['mirrored'])
    if stats.get('errors'):
        print('失败明细      : %s' % '; '.join(stats['errors']))
    for item in stats['items'][:20]:
        print('  - %-10s ¥%-8s → $%-7s 毛利 $%s  %s' % (
            item['offer_id'], item['cost_cny'], item['retail_usd'],
            item['margin_usd'], (item['title'] or '')[:40]))
    if len(stats['items']) > 20:
        print('  … 其余 %d 条略' % (len(stats['items']) - 20))


def main():
    # Windows 控制台默认 GBK，输出里的 ▸ / 中文符号会炸，这里统一切 UTF-8
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass

    parser = argparse.ArgumentParser(description='1688 货源同步')
    parser.add_argument('--keyword', action='append', default=None,
                        help='同步关键词，可重复；不传则用 DG_ALI1688_SYNC_KEYWORDS')
    parser.add_argument('--limit', type=int, default=settings.ALI1688_SYNC_LIMIT,
                        help='每个关键词最多取多少条（默认 %d）' % settings.ALI1688_SYNC_LIMIT)
    parser.add_argument('--dry-run', action='store_true', help='不写库、不下载图片')
    parser.add_argument('--allow-unknown', action='store_true',
                        help='允许授权状态未知的商品上架（需自备供应商书面授权）')
    parser.add_argument('--no-image', action='store_true', help='不转存图片（沿用源图地址，仅调试）')
    parser.add_argument('--prune', type=int, default=0, metavar='DAYS',
                        help='把超过 N 天没同步到的商品下架（0 不处理）')
    args = parser.parse_args()

    conf = load_config()
    if not conf['configured'] and not os.environ.get('DG_1688_FIXTURE'):
        print('[fail] 没有配置 1688 appkey/appsecret。')
        print('       cp config/ali1688config.example.py config/ali1688config.py 然后填 key，')
        print('       或设置 DG_1688_FIXTURE 用录制数据演练。')
        return 2

    print('==========================================')
    print('1688 同步（%s）' % ('演练，不写库' if args.dry_run else '正式写入'))
    print('==========================================')

    try:
        stats = ali1688_sync.sync(
            keywords=args.keyword,
            limit_per=args.limit,
            dry_run=args.dry_run,
            allow_unknown=args.allow_unknown,
            mirror_images=(False if args.no_image else None),
        )
    except Exception as exc:
        print('[fail] 同步失败: %s' % exc)
        print('       表建好了吗？先跑 python scripts/init_db.py；')
        print('       appkey 对吗？用 --dry-run 先验证取数。')
        return 3
    print_stats(stats)

    if args.prune and not args.dry_run:
        try:
            removed = ali1688_sync._DbStore().mark_stale(args.prune)
            print('下架超期商品  : %d 条（超过 %d 天未同步）' % (removed or 0, args.prune))
        except Exception as exc:
            logger.warning('下架超期商品失败: %s', exc)

    if not stats['kept']:
        print('')
        print('[!] 没有商品上架。常见原因：')
        print('   1) 链接的商品没有「跨境专供 / 分销」授权标记（合规过滤，正常）')
        print('   2) 接口参数名不对（keywords / beginPage / pageSize 以控制台文档为准）')
        print('   3) 应用还没有「商品搜索」接口权限')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
