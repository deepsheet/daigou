# -*- coding: utf-8 -*-

"""P2 单测：CSRF、尺码库存/尺码表、评价、SEO/压缩/缓存"""

import os
import sys
import unittest
import uuid

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.common import db  # noqa: E402
from src.services import product_detail, reviews  # noqa: E402
from src.web_server import app  # noqa: E402


class CsrfTest(unittest.TestCase):
    def test_post_without_token_is_rejected(self):
        client = app.test_client()
        resp = client.post('/account/login', data={'username': 'x', 'password': 'y'})
        self.assertEqual(resp.status_code, 400)

    def test_post_with_token_passes_csrf(self):
        client = app.test_client()
        client.get('/account/login')
        with client.session_transaction() as sess:
            token = sess.get('_csrf_token')
        self.assertTrue(token)
        resp = client.post('/account/login', data={'username': 'nobody', 'password': 'x', '_csrf': token})
        self.assertEqual(resp.status_code, 200)


class SizeStockTest(unittest.TestCase):
    PRODUCT = {'id': 'sizetest1', 'title_en': 'Sneakers', 'price_usd': 4.2,
               'ship_usd': 3.9, 'total_usd': 8.1}

    def test_stock_flags(self):
        variants = product_detail.size_variants(self.PRODUCT)
        self.assertEqual(len(variants), 12)
        for v in variants:
            self.assertIn('in_stock', v)
            self.assertEqual(v['in_stock'], v['stock'] > 0)

    def test_guide(self):
        guide = product_detail.size_guide(self.PRODUCT)
        self.assertEqual(guide['kind'], 'shoe')
        self.assertEqual(len(guide['headers']), 3)
        cloth = {'id': 'c1', 'title_en': 'Cotton T-Shirt'}
        self.assertEqual(product_detail.size_guide(cloth)['kind'], 'clothing')
        self.assertIsNone(product_detail.size_guide({'id': 'b1', 'title_en': 'Tote Bag'}))


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.product = 'revtest-' + uuid.uuid4().hex[:6]
        self.user_id = 1

    def tearDown(self):
        db.execute('DELETE FROM dg_reviews WHERE product_id=%s', (self.product,))

    def test_upsert_and_summary(self):
        reviews.upsert(self.user_id, self.product, 5, 'nice')
        reviews.upsert(self.user_id, self.product, 4, 'good value')
        rows = reviews.list_for_product(self.product)
        self.assertEqual(len(rows), 1)  # 同一用户覆盖
        self.assertEqual(rows[0]['rating'], 4)
        summary = reviews.summary(self.product)
        self.assertEqual(summary['count'], 1)
        self.assertAlmostEqual(summary['avg'], 4.0, places=1)
        self.assertIsNotNone(reviews.mine(self.user_id, self.product))


class SeoAndPerfTest(unittest.TestCase):
    def test_robots_and_sitemap(self):
        client = app.test_client()
        self.assertEqual(client.get('/robots.txt').status_code, 200)
        self.assertEqual(client.get('/sitemap.xml').status_code, 200)

    def test_gzip_and_static_cache(self):
        client = app.test_client()
        resp = client.get('/', headers={'Accept-Encoding': 'gzip'})
        self.assertEqual(resp.headers.get('Content-Encoding'), 'gzip')
        css = client.get('/static/css/app.css')
        self.assertIn('max-age', css.headers.get('Cache-Control', ''))

    def test_detail_has_jsonld(self):
        client = app.test_client()
        feed = client.get('/').get_data(as_text=True)
        import re
        from src.services import catalog
        item = catalog.marketplace_feed()[0]['products'][0]
        resp = client.get('/product/' + item['id'])
        if resp.status_code == 200:
            self.assertIn('application/ld+json', resp.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
