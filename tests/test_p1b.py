# -*- coding: utf-8 -*-

"""P1 第二批单测：汇率多币种、首页缓存、结果筛选、翻译回退、后台鉴权"""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.services import catalog, fx, translate  # noqa: E402
from src.web_server import app  # noqa: E402


class FxTest(unittest.TestCase):
    def test_supported_currencies(self):
        self.assertEqual(sorted(fx.SUPPORTED), ['CAD', 'EUR', 'GBP', 'USD'])

    def test_format_amount(self):
        self.assertEqual(fx.format_amount(10.0, 'USD'), '$10.00')
        self.assertTrue(fx.format_amount(10.0, 'EUR').startswith('€'))
        self.assertTrue(fx.format_amount(10.0, 'GBP').startswith('£'))
        self.assertTrue(fx.format_amount(10.0, 'CAD').startswith('CA$'))

    def test_rate_fallback(self):
        self.assertEqual(fx.rate('USD'), 1.0)
        self.assertGreater(fx.rate('EUR'), 0)


class CatalogTest(unittest.TestCase):
    def test_find_product_from_feed(self):
        feed = catalog.marketplace_feed()
        item = feed[0]['products'][0]
        found = catalog.find_product(item['id'])
        self.assertIsNotNone(found)
        self.assertEqual(found['id'], item['id'])

    def test_feed_cache_identity(self):
        first = catalog.marketplace_feed()
        second = catalog.marketplace_feed()
        self.assertIs(first, second)

    def test_filter_products(self):
        from src.scan import _filter_products
        rows = [
            {'id': 'a', 'platform': 'pdd', 'total_usd': 5, 'sold': 10, 'rating': 4.0},
            {'id': 'b', 'platform': 'taobao', 'total_usd': 9, 'sold': 500, 'rating': 4.8},
            {'id': 'c', 'platform': 'pdd', 'total_usd': 7, 'sold': 100, 'rating': 4.5},
        ]
        self.assertEqual([r['id'] for r in _filter_products(rows, {'platform': 'pdd'})], ['a', 'c'])
        self.assertEqual([r['id'] for r in _filter_products(rows, {'pmin': '6', 'pmax': '8'})], ['c'])
        self.assertEqual([r['id'] for r in _filter_products(rows, {'sort': 'price_desc'})], ['b', 'c', 'a'])
        self.assertEqual([r['id'] for r in _filter_products(rows, {'sort': 'sold_desc'})], ['b', 'c', 'a'])
        self.assertEqual(_filter_products(rows, {'msold': '1000'}), [])


class TranslateTest(unittest.TestCase):
    def test_localize_fallback(self):
        product = {'title_en': 'White Sneakers', 'title_zh': '小白鞋'}
        self.assertEqual(translate.localize(product, 'zh'), '小白鞋')
        self.assertEqual(translate.localize(product, 'es'), 'White Sneakers')
        product['title_i18n'] = {'es': 'Zapatillas blancas'}
        self.assertEqual(translate.localize(product, 'es'), 'Zapatillas blancas')

    def test_missing_text(self):
        self.assertEqual(translate.translate_text('', 'es'), '')


class AdminAccessTest(unittest.TestCase):
    def test_admin_requires_login(self):
        client = app.test_client()
        resp = client.get('/admin/', follow_redirects=False)
        self.assertIn(resp.status_code, (301, 302))
        self.assertIn('/account/login', resp.headers.get('Location', ''))


if __name__ == '__main__':
    unittest.main()


class SubcategoryTest(unittest.TestCase):
    def test_detection(self):
        from src.services.sources import mock as m
        self.assertEqual(m.subcategory_for({'title_zh': '头戴式无线耳机'}), 'headset')
        self.assertEqual(m.subcategory_for({'title_zh': '入耳式蓝牙耳机'}), 'earbuds')
        self.assertEqual(m.subcategory_for({'title_zh': '机械键盘 87键'}), 'keyboard')
        self.assertEqual(m.subcategory_for({'title_zh': '无线鼠标'}), 'mouse')
        self.assertEqual(m.subcategory_for({'title_en': 'Gaming Headset'}), 'headset')

    def test_only_same_category(self):
        from src.services.sources import mock as m
        rows = m.MockSource().search_by_image({'title_zh': '机械键盘'})
        self.assertTrue(rows)
        self.assertTrue(all(r['subcategory'] == 'keyboard' for r in rows))
        self.assertTrue(all('keyboard-' in r['image'] for r in rows))

        headsets = m.MockSource().search_by_image({'title_zh': '头戴式耳机'})
        self.assertTrue(all(r['subcategory'] == 'headset' for r in headsets))
        self.assertTrue(all('headset-' in r['image'] for r in headsets))
        self.assertFalse(any('earbuds-' in r['image'] for r in headsets))

    def test_catalog_filters(self):
        from src.services import catalog
        rows = catalog.search({'title_zh': '机械键盘'})
        self.assertTrue(rows)
        self.assertTrue(all(r.get('subcategory') == 'keyboard' for r in rows))
