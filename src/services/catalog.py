# -*- coding: utf-8 -*-

"""
商品检索聚合层（P0-3）

职责只有四件事：聚合 → 去重 → 排序 → 降级。
具体某个平台怎么取数，在 src/services/sources/ 下，一个平台一个文件。

开关（config/settings.py，可用 DG_ 环境变量覆盖）：
    DG_CATALOG_MODE   = auto | live | mock   （默认 auto：先真实源，失败/为空回落 mock）
    DG_LIVE_SOURCES   = ali1688,xxx          （真实源优先级）
    DG_SOURCE_TIMEOUT = 3                    （单源超时秒数，实现方自行使用）
"""

import hashlib
import time

from config import settings
from src.logger import logger
from src.services.sources import SourceError, get_source
from src.services.sources.mock import MockSource, scenario_for, subcategory_for, subcategory_label  # noqa: F401

# ============================================================
# 首页橱窗：海内外价对比（固定用演示数据，保证首页不抖）
# ============================================================
OVERSEAS_FACTORS = (1.8, 2.15, 2.4, 2.65, 2.9, 3.2)

HOME_ROWS = (
    ('sneakers', 'Sneakers', '运动鞋'),
    ('tote', 'Bags', '包袋'),
    ('earbuds', 'Audio', '数码音频'),
)


def _mode():
    mode = (getattr(settings, 'CATALOG_MODE', 'auto') or 'auto').strip().lower()
    return mode if mode in ('auto', 'live', 'mock') else 'auto'


def _live_sources():
    names = getattr(settings, 'LIVE_SOURCES', ('ali1688',)) or ()
    return [name for name in names if name]


def _collect(kind, query, limit):
    """
    按模式收集数据源结果。

    @param {str} kind - 'image' 或 'keyword'
    @param {object} query - image: detected dict；keyword: 关键词字符串
    """
    mode = _mode()
    rows = []
    errors = []

    if mode in ('auto', 'live'):
        for name in _live_sources():
            try:
                source = get_source(name)
                if kind == 'keyword':
                    part = source.search_by_keyword(query, limit=limit)
                else:
                    part = source.search_by_image(query, limit=limit)
                rows.extend(part or [])
            except (SourceError, Exception) as exc:  # 单个源失败不影响其它源
                errors.append('%s: %s' % (name, exc))
                logger.warning('数据源不可用 source=%s err=%s', name, exc)

    need_mock = mode == 'mock' or (mode == 'auto' and not rows)
    if need_mock:
        mock = MockSource()
        if kind == 'keyword':
            rows.extend(mock.search_by_keyword(query, limit=limit) or [])
        else:
            rows.extend(mock.search_by_image(query, limit=limit) or [])

    if errors:
        logger.info('数据源降级明细 mode=%s errors=%s', mode, '; '.join(errors)[:300])
    return rows


def _finalize(rows, limit):
    """去重 → 排序 → 标记 cheapest"""
    seen = set()
    unique = []
    for row in rows:
        key = row.get('id')
        title_key = (row.get('title_en') or row.get('title_zh') or '').strip().lower()
        if key in seen:
            continue
        if title_key and ('title:%s' % title_key) in seen:
            continue
        seen.add(key)
        if title_key:
            seen.add('title:%s' % title_key)
        unique.append(row)

    unique.sort(key=lambda item: item.get('total_usd') or 0)
    for rank, row in enumerate(unique):
        row['rank'] = rank + 1
        row['cheapest'] = rank == 0
    return unique[:limit]


def _keep_same_subcategory(rows, sub):
    """识别出子品类时，只保留同类商品（头戴耳机不会混入入耳式）"""
    if not sub:
        return rows
    same = []
    for row in rows:
        row_sub = row.get('subcategory') or subcategory_for(row)
        row['subcategory'] = row_sub
        if row_sub == sub:
            same.append(row)
    return same or rows


def search(detected, limit=20):
    """识图结果 → 商品列表（聚合层统一入口，前端不用改）"""
    detected = detected or {}
    rows = _collect('image', detected, limit)
    sub = detected.get('subcategory') or subcategory_for(detected)
    rows = _keep_same_subcategory(rows, sub)
    return _finalize(rows, limit)


def search_keyword(keyword, limit=20):
    """关键词搜索（首页搜索框用）"""
    keyword = (keyword or '').strip()
    rows = _collect('keyword', keyword, limit)
    rows = _keep_same_subcategory(rows, subcategory_for(keyword))
    return _finalize(rows, limit)


def catalog_status():
    """给 /api/health 或后台看的当前数据源状态"""
    return {
        'mode': _mode(),
        'live_sources': _live_sources(),
        'timeout': getattr(settings, 'SOURCE_TIMEOUT', 3),
    }


# ============================================================
# 首页橱窗
# ============================================================
def _overseas_price(row):
    digest = hashlib.sha1(('overseas-%s' % row['id']).encode('utf-8')).digest()
    factor = OVERSEAS_FACTORS[digest[0] % len(OVERSEAS_FACTORS)]
    raw = row['total_usd'] * factor
    return round(int(raw) + 0.99, 2)


_FEED_CACHE = {'ts': 0.0, 'data': None, 'per_row': 0}
_FEED_TTL = 120


def marketplace_feed(per_row=8, use_cache=True):
    """首页三排橱窗：固定用 mock 数据；带短缓存，避免每次访问都重新生成"""
    now = time.time()
    if (use_cache and _FEED_CACHE['data'] is not None
            and _FEED_CACHE['per_row'] == per_row
            and now - _FEED_CACHE['ts'] < _FEED_TTL):
        return _FEED_CACHE['data']
    mock = MockSource()
    rows = []
    for key, title_en, title_zh in HOME_ROWS:
        items = _finalize(mock.search_by_image({'scenario': key}, limit=per_row), per_row)
        for item in items:
            overseas = _overseas_price(item)
            item['overseas_usd'] = overseas
            item['save_usd'] = round(overseas - item['total_usd'], 2)
            item['save_pct'] = int(round((1 - item['total_usd'] / overseas) * 100))
        rows.append({'key': key, 'title_en': title_en, 'title_zh': title_zh, 'products': items})
    _FEED_CACHE.update({'ts': now, 'data': rows, 'per_row': per_row})
    return rows


def find_product(product_id):
    """按 id 在首页橱窗里找商品（首页不再写库后，详情页用它兜底）"""
    if not product_id:
        return None
    for row in marketplace_feed():
        for item in row['products']:
            if item['id'] == product_id:
                return item
    return None
