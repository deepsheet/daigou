# -*- coding: utf-8 -*-

"""
数据源适配层单测（不需要任何真实 Key）

跑法：
    python -m unittest tests.test_sources -v
"""

import json
import os
import unittest

from config import settings
from src.services import catalog
from src.services.sources import SourceError, get_source
from src.services.sources.ali1688 import Ali1688Source
from src.services.sources.base import CatalogSource
from src.services.sources.mock import MockSource

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', '1688_search.json')

UNIFIED_FIELDS = ('id', 'platform', 'platform_name', 'platform_name_zh', 'title_zh', 'title_en',
                  'emoji', 'image', 'price_cny', 'ship_cny', 'price_usd', 'ship_usd',
                  'total_usd', 'seller_zh', 'seller_en', 'rating', 'sold')


class BaseSourceContract(unittest.TestCase):
    """所有数据源都必须满足的契约"""

    def assert_unified(self, rows):
        self.assertTrue(rows, '数据源应返回至少一条商品')
        for row in rows:
            for field in UNIFIED_FIELDS:
                self.assertIn(field, row, '缺少字段 %s' % field)
            self.assertAlmostEqual(row['total_usd'], round(row['price_usd'] + row['ship_usd'], 2), places=2)
            self.assertGreater(row['total_usd'], 0)


class MockSourceTest(BaseSourceContract):
    def test_image_search(self):
        rows = MockSource().search_by_image({'scenario': 'sneakers'})
        self.assert_unified(rows)
        self.assertEqual(len(rows), 8)

    def test_keyword_search(self):
        rows = MockSource().search_by_keyword('托特包')
        self.assert_unified(rows)
        self.assertTrue(all(r['platform'] in ('taobao', 'pdd') for r in rows))


class Ali1688SourceTest(BaseSourceContract):
    def test_fixture_mapping(self):
        source = Ali1688Source(fixture_path=FIXTURE)
        rows = source.search_by_keyword('小白鞋')
        self.assert_unified(rows)
        self.assertEqual(len(rows), 3)
        first = rows[0]
        self.assertEqual(first['platform'], '1688')
        self.assertEqual(first['title_zh'], '厂家直销 厚底小白鞋 女款 学生百搭帆布鞋')
        self.assertAlmostEqual(first['price_cny'], 29.90, places=2)
        self.assertEqual(first['seller_zh'], '莆田共赢鞋厂')
        self.assertAlmostEqual(first['rating'], 4.7, places=2)
        self.assertEqual(first['sold'], 12000)

    def test_unconfigured_raises(self):
        source = Ali1688Source(fixture_path='')
        os.environ.pop('DG_1688_FIXTURE', None)
        os.environ.pop('DG_1688_APP_KEY', None)
        with self.assertRaises(SourceError):
            source.search_by_keyword('鞋')


class CatalogModeTest(unittest.TestCase):
    def setUp(self):
        self._mode = settings.CATALOG_MODE
        self._sources = settings.LIVE_SOURCES
        self._fixture = os.environ.get('DG_1688_FIXTURE')

    def tearDown(self):
        settings.CATALOG_MODE = self._mode
        settings.LIVE_SOURCES = self._sources
        if self._fixture is None:
            os.environ.pop('DG_1688_FIXTURE', None)
        else:
            os.environ['DG_1688_FIXTURE'] = self._fixture

    def test_mock_mode_never_hits_live(self):
        settings.CATALOG_MODE = 'mock'
        settings.LIVE_SOURCES = ('ali1688',)
        os.environ['DG_1688_FIXTURE'] = FIXTURE
        rows = catalog.search({'scenario': 'tote'})
        self.assertTrue(rows)
        self.assertTrue(all(r['platform'] in ('taobao', 'pdd') for r in rows))

    def test_live_mode_uses_fixture(self):
        settings.CATALOG_MODE = 'live'
        settings.LIVE_SOURCES = ('ali1688',)
        os.environ['DG_1688_FIXTURE'] = FIXTURE
        rows = catalog.search({'keywords_zh': ['小白鞋'], 'keywords_en': ['sneakers']})
        self.assertTrue(rows)
        self.assertTrue(all(r['platform'] == '1688' for r in rows))

    def test_auto_falls_back_to_mock_when_source_unavailable(self):
        settings.CATALOG_MODE = 'auto'
        settings.LIVE_SOURCES = ('ali1688',)
        os.environ.pop('DG_1688_FIXTURE', None)
        os.environ.pop('DG_1688_APP_KEY', None)
        rows = catalog.search({'scenario': 'earbuds'})
        self.assertTrue(rows)
        self.assertTrue(all(r['platform'] != '1688' for r in rows))

    def test_live_mode_returns_empty_when_unavailable(self):
        settings.CATALOG_MODE = 'live'
        settings.LIVE_SOURCES = ('ali1688',)
        os.environ.pop('DG_1688_FIXTURE', None)
        os.environ.pop('DG_1688_APP_KEY', None)
        rows = catalog.search({'scenario': 'earbuds'})
        self.assertEqual(rows, [])


class CatalogAggregateTest(unittest.TestCase):
    def test_sort_and_cheapest(self):
        rows = catalog.search_keyword('sneakers', limit=5)
        self.assertTrue(rows)
        totals = [r['total_usd'] for r in rows]
        self.assertEqual(totals, sorted(totals))
        self.assertTrue(rows[0]['cheapest'])
        self.assertEqual(rows[0]['rank'], 1)
        self.assertTrue(all(not r['cheapest'] for r in rows[1:]))

    def test_dedupe_by_id(self):
        rows = catalog._finalize([
            {'id': 'x', 'title_en': 'A', 'total_usd': 5},
            {'id': 'x', 'title_en': 'A', 'total_usd': 5},
            {'id': 'y', 'title_en': 'B', 'total_usd': 3},
        ], 10)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['id'], 'y')

    def test_registry(self):
        self.assertIsInstance(get_source('mock'), CatalogSource)
        self.assertIsInstance(get_source('ali1688'), CatalogSource)
        with self.assertRaises(SourceError):
            get_source('not-exist')


if __name__ == '__main__':
    unittest.main()
