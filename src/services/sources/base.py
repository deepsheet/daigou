# -*- coding: utf-8 -*-

"""
商品数据源统一接口（P0-3）

每个平台一个文件，实现 CatalogSource 的两个方法即可接入：
    search_by_keyword(keyword, limit)              → 关键词搜索
    search_by_image(detected, image_path, limit)   → 识图结果搜索（没有图搜能力时可用关键词兜底）

返回的商品必须是统一字段（前端与 catalog 都按这个结构消费）：
    id / platform / platform_name / platform_name_zh /
    title_zh / title_en / emoji / image /
    price_cny / ship_cny / price_usd / ship_usd / total_usd /
    seller_zh / seller_en / rating / sold

约定：
- 数据源内部只管「取数 + 归一化」，不做排序/去重/降级（那是 catalog 的职责）。
- 不可用时抛 SourceError，catalog 会按 DG_CATALOG_MODE 决定是否回落 mock。
"""


class SourceError(Exception):
    """数据源不可用（未配置 / 超时 / 返回异常）"""


class CatalogSource(object):
    name = 'base'
    label = 'Source'

    def search_by_keyword(self, keyword, limit=20):
        raise NotImplementedError('search_by_keyword')

    def search_by_image(self, detected, image_path=None, limit=20):
        raise NotImplementedError('search_by_image')

    # ---- 给实现方用的小工具 ----
    @staticmethod
    def _clean(value, max_len=200):
        return (value or '').strip()[:max_len]
