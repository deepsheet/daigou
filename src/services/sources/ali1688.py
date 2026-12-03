# -*- coding: utf-8 -*-

"""
1688（阿里巴巴）数据源

P0 阶段只做「字段适配 + fixture 联调」，不真正调用 1688 开放平台：
- 有 DG_1688_FIXTURE 环境变量（指向一份录制的 JSON）时，按真实响应结构解析；
- 没有 fixture、也没有 DG_1688_APP_KEY 时抛 SourceError，让 catalog 回落 mock。

接真实接口时只需替换 _call_api()，其它代码（映射、测试）不用动。
字段约定见 docs/数据源字段约定.md。
"""

import hashlib
import json
import os

from src.services import fx
from src.services.sources.base import CatalogSource, SourceError

DEFAULT_SHIP_CNY = 25.0


class Ali1688Source(CatalogSource):
    name = 'ali1688'
    label = 'Alibaba 1688'

    def __init__(self, fixture_path=None):
        self.fixture_path = fixture_path or os.environ.get('DG_1688_FIXTURE') or ''

    # ---------- 对外接口 ----------
    def search_by_keyword(self, keyword, limit=20):
        payload = self._load_payload(keyword)
        return self._map(payload, limit)

    def search_by_image(self, detected, image_path=None, limit=20):
        # 1688 没有公开的图搜接口，这里用识图得到的关键词兜底
        detected = detected or {}
        keyword = (detected.get('keywords_zh') or [detected.get('category') or ''])[0]
        payload = self._load_payload(keyword)
        return self._map(payload, limit)

    # ---------- 内部 ----------
    def _load_payload(self, keyword):
        if self.fixture_path:
            if not os.path.exists(self.fixture_path):
                raise SourceError('1688 fixture 不存在: %s' % self.fixture_path)
            with open(self.fixture_path, 'r', encoding='utf-8') as fp:
                return json.load(fp)

        if os.environ.get('DG_1688_APP_KEY'):
            return self._call_api(keyword)

        raise SourceError('1688 数据源未配置（DG_1688_FIXTURE 或 DG_1688_APP_KEY）')

    def _call_api(self, keyword):
        """真实调用占位：接 1688 开放平台时在这里实现（需企业资质）。"""
        raise SourceError('1688 客户端尚未实现（需要 app_key + 开放平台权限）')

    def _map(self, payload, limit):
        items = (((payload or {}).get('result') or {}).get('data')) or []
        rows = []
        for item in items[:limit]:
            rows.append(self._to_product(item))
        return rows

    def _to_product(self, item):
        offer_id = str(item.get('offerId') or '')
        title = self._clean(item.get('subject'), 200)
        price_cny = _to_float(item.get('price'), 0.0)
        ship_cny = _to_float(item.get('shippingFee'), DEFAULT_SHIP_CNY)
        sale = item.get('saleInfo') or {}
        evaluation = item.get('evaluation') or {}

        price_usd = fx.to_usd(price_cny)
        ship_usd = fx.to_usd(ship_cny)
        return {
            'id': hashlib.sha1(('1688-%s' % offer_id).encode('utf-8')).hexdigest()[:12],
            'platform': '1688',
            'platform_name': '1688',
            'platform_name_zh': '1688',
            'title_zh': title,
            # 真实标题是中文，英文标题需要额外翻译；先原样回填，前端按语言兜底
            'title_en': title,
            'emoji': '📦',
            # 真实图片需要下载到本地再展示（避免热链 + 防盗链），这里先保留原图地址
            'image': self._clean(item.get('imageUrl'), 255),
            'price_cny': round(price_cny, 2),
            'ship_cny': round(ship_cny, 2),
            'price_usd': price_usd,
            'ship_usd': ship_usd,
            'total_usd': round(price_usd + ship_usd, 2),
            'seller_zh': self._clean(item.get('sellerNick'), 60),
            'seller_en': self._clean(item.get('sellerNick'), 60),
            'rating': _to_float(evaluation.get('starLevel'), 4.5),
            'sold': int(_to_float(sale.get('saleQuantity'), 0)),
        }


def _to_float(value, default):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
