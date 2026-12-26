# -*- coding: utf-8 -*-

"""
1688 货源同步服务

把「1688 上能卖的货」变成「本站能展示的商品」，中间做三件必须做的事：

1. 授权过滤（合规）
   只保留带「跨境专供 / 分销 / 跨境」标记的商品。1688 的商品默认是站内零售，
   并不授权第三方站点展示图片和文案；没有授权标记的商品一律不上架。
   接口没返回任何标记时属于「未知」，默认也不上架（--allow-unknown 才放行，
   但你要能拿出供应商的书面授权）。

2. 价格锁定（体验）
   同步时按 pricing 规则算出零售价并写进 price_locked_at，之后前台就读这个价。
   供应商改价、做活动都不会让前台价格跳动；到 ALI1688_PRICE_LOCK_DAYS 天才重新算。
   例外：如果锁定价比新成本还低（要亏钱），立即重算，不做亏本生意。

3. 图片转存（可用 + 版权）
   下载到本站静态目录，前台只引用自己的域名，避免防盗链和图片授权范围问题。

数据落两张表：
   dg_1688_catalog  同步表（前台列表读它，字段化，方便按价格/时间查询）
   dg_products      商品快照（详情页/分享链接靠它，orders.lookup 读它）

跑法见 scripts/sync_1688.py。
"""

import json
import os
from datetime import datetime, timedelta, timezone

from config import settings
from src.logger import logger
from src.services import media, pricing
from src.services.sources import SourceError
from src.services.sources.ali1688 import Ali1688Source, load_config

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

STATUS_ACTIVE = 'active'
STATUS_STALE = 'stale'


# ============================================================
# 配置读取（都带默认值，settings 里没有也能跑）
# ============================================================
def _cfg(name, default):
    return getattr(settings, name, default)


def _image_dir():
    configured = _cfg('ALI1688_IMAGE_DIR', 'src/static/img/mirror/1688')
    if os.path.isabs(configured):
        return configured
    return os.path.join(PROJECT_ROOT, configured.replace('/', os.sep))


def _image_url_prefix():
    return _cfg('ALI1688_IMAGE_URL_PREFIX', '/static/img/mirror/1688')


# ============================================================
# 同步
# ============================================================
def sync(keywords=None, limit_per=20, dry_run=False, allow_unknown=False, mirror_images=None,
         source=None, store=None):
    """
    拉取 → 过滤 → 定价 → 转图 → 落库。

    @param {list} keywords - 关键词列表；空则用 settings.ALI1688_SYNC_KEYWORDS
    @param {int} limit_per - 每个关键词最多取多少条
    @param {bool} dry_run - 只统计不写库（也不下载图片）
    @param {bool} allow_unknown - 允许「授权状态未知」的商品上架（默认不允许）
    @param {bool} mirror_images - 是否转存图片，默认读 settings
    @param {Ali1688Source} source - 注入数据源（测试用）
    @param {object} store - 注入存储（测试用），需实现 load/upsert
    @returns {dict} 统计结果
    """
    keywords = [k.strip() for k in (keywords or _default_keywords()) if (k or '').strip()]
    if not keywords:
        raise ValueError('没有同步关键词：传 --keyword 或配置 DG_ALI1688_SYNC_KEYWORDS')

    if mirror_images is None:
        mirror_images = bool(_cfg('ALI1688_IMAGE_MIRROR', True))

    # 同步永远走 API（有 fixture 时 fixture 优先），不受前台 DG_ALI1688_MODE=catalog 影响
    source = source or Ali1688Source(mode='api')
    store = store or _DbStore()

    stats = {
        'keywords': keywords,
        'fetched': 0,
        'kept': 0,
        'skipped_unauthorized': 0,
        'skipped_unknown_auth': 0,
        'mirrored': 0,
        'priced': 0,
        'reused_lock': 0,
        'items': [],
        'dry_run': bool(dry_run),
    }

    seen = set()
    for keyword in keywords:
        try:
            rows = source.search_by_keyword(keyword, limit=limit_per) or []
        except SourceError as exc:
            logger.warning('同步取数失败 keyword=%s err=%s', keyword, exc)
            stats.setdefault('errors', []).append('%s: %s' % (keyword, exc))
            continue

        for row in rows:
            stats['fetched'] += 1
            offer_id = row.get('supplier_offer_id') or ''
            if not offer_id or offer_id in seen:
                continue
            seen.add(offer_id)

            authorized = row.get('authorized')
            if authorized is not True:
                if authorized is False:
                    stats['skipped_unauthorized'] += 1
                    continue
                if allow_unknown:
                    row['authorized'] = False  # 未知放行，但明确标记成未授权
                else:
                    stats['skipped_unknown_auth'] += 1
                    continue

            product = _apply_price_lock(row, store)
            if product.get('_lock_reused'):
                stats['reused_lock'] += 1
            else:
                stats['priced'] += 1
            product.pop('_lock_reused', None)

            if mirror_images and not dry_run:
                local = media.mirror(
                    product.get('image_remote'), offer_id,
                    dest_dir=_image_dir(), url_prefix=_image_url_prefix(),
                    max_kb=int(_cfg('ALI1688_IMAGE_MAX_KB', 2048)),
                )
                if local:
                    product['image'] = local
                    stats['mirrored'] += 1

            stats['kept'] += 1
            stats['items'].append({
                'offer_id': offer_id,
                'title': product.get('title_zh'),
                'cost_cny': product.get('cost_cny'),
                'retail_usd': product.get('retail_usd'),
                'margin_usd': product.get('margin_usd'),
                'image': product.get('image'),
            })

            if not dry_run:
                store.upsert(offer_id, product)

    return stats


def _default_keywords():
    raw = _cfg('ALI1688_SYNC_KEYWORDS', '') or ''
    if isinstance(raw, (list, tuple)):
        return list(raw)
    return [x for x in str(raw).split(',') if x.strip()]


def _apply_price_lock(row, store):
    """
    价格锁：有效期内沿用旧零售价；过期或会亏本时重算。

    @param {dict} row - 数据源产出的商品
    @param {object} store - 存储，用于读取上一次的 payload
    @returns {dict} 更新后的商品（带 _lock_reused 标记）
    """
    product = dict(row)
    days = int(_cfg('ALI1688_PRICE_LOCK_DAYS', 30) or 0)
    offer_id = product.get('supplier_offer_id') or ''

    previous = store.load(offer_id) if offer_id else None
    locked_at = (previous or {}).get('price_locked_at') or ''
    locked_price = (previous or {}).get('retail_usd')

    if locked_price and pricing.lock_is_fresh(locked_at, days):
        cost_usd = float(product.get('cost_usd') or 0)
        if float(locked_price) >= cost_usd:
            ship_usd = float(product.get('ship_usd') or 0)
            product['retail_usd'] = float(locked_price)
            product['price_usd'] = float(locked_price)
            product['total_usd'] = round(float(locked_price) + ship_usd, 2)
            product['margin_usd'] = round(float(locked_price) - cost_usd, 2)
            product['price_locked_at'] = locked_at
            product['_lock_reused'] = True
            return product

    product['price_locked_at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    return product


# ============================================================
# 存储
# ============================================================
class _DbStore(object):
    """MySQL 存储：dg_1688_catalog（列表）+ dg_products（详情快照）"""

    def load(self, offer_id):
        from src.common import db
        try:
            row = db.query_one('SELECT payload FROM dg_1688_catalog WHERE offer_id=%s', (offer_id,))
        except Exception as exc:
            logger.warning('读取同步表失败（表是否已创建？）: %s', exc)
            return None
        if not row:
            return None
        try:
            return json.loads(row['payload'])
        except (TypeError, ValueError):
            return None

    def upsert(self, offer_id, product):
        from src.common import db
        payload = json.dumps(product, ensure_ascii=False)
        title = (product.get('title_zh') or product.get('title_en') or '')[:255]
        authorized = 1 if product.get('authorized') is True else 0

        db.execute(
            'INSERT INTO dg_1688_catalog '
            '(offer_id, payload, title, cost_cny, retail_usd, authorized, status, synced_at, updated_at) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), NOW()) '
            'ON DUPLICATE KEY UPDATE payload=VALUES(payload), title=VALUES(title), '
            'cost_cny=VALUES(cost_cny), retail_usd=VALUES(retail_usd), '
            'authorized=VALUES(authorized), status=VALUES(status), synced_at=NOW(), updated_at=NOW()',
            (offer_id, payload, title, float(product.get('cost_cny') or 0),
             float(product.get('retail_usd') or 0), authorized, STATUS_ACTIVE),
        )

        # 详情页 / 分享链接靠 dg_products 这张快照表
        db.execute(
            'INSERT INTO dg_products (id, payload, created_at, updated_at) VALUES (%s, %s, NOW(), NOW()) '
            'ON DUPLICATE KEY UPDATE payload=VALUES(payload), updated_at=NOW()',
            (product.get('id'), payload),
        )

    def mark_stale(self, days):
        """把超过 N 天没同步到的商品下架（不再出现在前台）"""
        from src.common import db
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=int(days))
        return db.execute(
            "UPDATE dg_1688_catalog SET status=%s, updated_at=NOW() "
            "WHERE status=%s AND synced_at < %s",
            (STATUS_STALE, STATUS_ACTIVE, cutoff.strftime('%Y-%m-%d %H:%M:%S')),
        )


# ============================================================
# 读取（给数据源 catalog 模式用）
# ============================================================
def catalog_rows(keyword='', limit=20):
    """
    从同步表读商品（已经过授权过滤 + 价格锁）。

    @param {str} keyword - 标题关键词（空则取全部）
    @param {int} limit - 条数
    @returns {list} 商品 dict 列表（统一字段）
    """
    from src.common import db

    sql = "SELECT payload FROM dg_1688_catalog WHERE status=%s"
    args = [STATUS_ACTIVE]
    if (keyword or '').strip():
        sql += ' AND title LIKE %s'
        args.append('%%%s%%' % keyword.strip())
    sql += ' ORDER BY retail_usd ASC LIMIT %s'
    args.append(int(limit))

    try:
        rows = db.query_all(sql, tuple(args))
    except Exception as exc:
        raise SourceError('读取 1688 同步表失败: %s' % exc)

    items = []
    for row in rows:
        try:
            items.append(json.loads(row['payload']))
        except (TypeError, ValueError):
            continue
    return items


def stats():
    """后台展示用：同步了多少、多少已授权、最后一次同步时间"""
    from src.common import db

    out = {'total': 0, 'authorized': 0, 'active': 0, 'last_sync': None}
    try:
        row = db.query_one(
            'SELECT COUNT(*) AS total, '
            'SUM(authorized=1) AS authorized, '
            'SUM(status=%s) AS active, '
            'MAX(synced_at) AS last_sync FROM dg_1688_catalog', (STATUS_ACTIVE,))
    except Exception:
        return out
    if row:
        out['total'] = int(row.get('total') or 0)
        out['authorized'] = int(row.get('authorized') or 0)
        out['active'] = int(row.get('active') or 0)
        out['last_sync'] = row.get('last_sync')
    return out


def config_status():
    """把「配置齐不齐」和「同步表里有多少货」合成一份状态，给后台用"""
    conf = load_config()
    status = {'configured': conf['configured'], 'namespace': conf['namespace'],
              'search_api': conf['search_api'], 'mode': os.environ.get('DG_ALI1688_MODE')
              or _cfg('ALI1688_MODE', 'auto')}
    try:
        status.update(stats())
    except Exception:
        pass
    status['image_dir'] = _image_dir()
    return status
