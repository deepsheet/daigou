# -*- coding: utf-8 -*-

"""
1688 对接层单测（不联网、不连库）

覆盖：
- param2 签名（固定向量，防止排序/拼接被改坏）
- 客户端 URL、公共参数、错误响应
- fixture → 统一字段（成本价 / 零售价 / 价格锁 / 授权标记）
- 授权判定（跨境专供 / 布尔标记 / 未知）
- 同步的严格过滤与价格锁复用
- 图片转存的安全约束

跑法：
    python -m unittest tests.test_ali1688 -v
"""

import os
import shutil
import unittest
from datetime import datetime, timezone

from src.services import ali1688_sync, media, pricing
from src.services.sources import SourceError
from src.services.sources.ali1688 import (Ali1688Client, Ali1688Source, _authorization,
                                          sign_params)

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', '1688_search.json')

# 临时目录放在项目内（Windows 沙箱下系统 temp 可能不可写）
TMP_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_tmp')


def _now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')


class SignTest(unittest.TestCase):
    def test_known_vector(self):
        params = {'keywords': 'sneakers', 'beginPage': '1', 'pageSize': '2'}
        self.assertEqual(sign_params('s3cret', params), '5D3B7797B57FA3532B65C6A0EBA4CE89')

    def test_key_order_is_ascii(self):
        # 大写 Z 排在小写 a 前面（ASCII 升序，不是字典序）
        self.assertEqual(sign_params('x', {'a': 1, 'Z': 2}), sign_params('x', {'Z': 2, 'a': 1}))

    def test_empty_values_skipped(self):
        self.assertEqual(sign_params('x', {'a': '', 'b': None}), sign_params('x', {}))


class FakeResponse(object):
    def __init__(self, payload=None, status=200, headers=None, content=None, text=''):
        self._payload = payload
        self.status_code = status
        self.headers = headers or {}
        self.content = content if content is not None else b''
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError('no json')
        return self._payload


class FakeSession(object):
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append({'url': url, 'params': params, 'timeout': timeout})
        return self.response


class ClientTest(unittest.TestCase):
    def build(self, response, **kwargs):
        session = FakeSession(response)
        client = Ali1688Client('appkey123', 'secret456', access_token='tok', session=session, **kwargs)
        return client, session

    def test_url_and_params(self):
        client, session = self.build(FakeResponse({'result': {'data': []}}))
        client.call('alibaba.product.search', {'keywords': 'x'})
        call = session.calls[0]
        self.assertEqual(call['url'],
                         'https://gw.open.1688.com/openapi/param2/1/com.alibaba.product/alibaba.product.search/appkey123')
        self.assertEqual(call['params']['access_token'], 'tok')
        self.assertEqual(call['params']['sign'], sign_params('secret456', {
            'keywords': 'x', 'access_token': 'tok'}))

    def test_error_response_raises(self):
        client, _ = self.build(FakeResponse({
            'error_response': {'code': '400', 'msg': 'Invalid appkey'}}))
        with self.assertRaises(SourceError) as ctx:
            client.call('alibaba.product.search', {})
        self.assertIn('400', str(ctx.exception))
        self.assertIn('Invalid appkey', str(ctx.exception))

    def test_http_error_raises(self):
        client, _ = self.build(FakeResponse(payload={}, status=500))
        with self.assertRaises(SourceError):
            client.call('alibaba.product.search', {})

    def test_non_json_raises(self):
        client, _ = self.build(FakeResponse(payload=None, text='<html>'))
        with self.assertRaises(SourceError):
            client.call('alibaba.product.search', {})

    def test_extract_items_variants(self):
        self.assertEqual(len(Ali1688Client.extract_items({'data': [1, 2]})), 2)
        self.assertEqual(len(Ali1688Client.extract_items({'result': {'offerList': [1]}})), 1)
        self.assertEqual(Ali1688Client.extract_items({'foo': 'bar'}), [])


class AuthorizationTest(unittest.TestCase):
    def test_tag_marker(self):
        self.assertEqual(_authorization({'tags': ['跨境专供']})[0], True)
        self.assertEqual(_authorization({'labels': '跨境,新品'})[0], True)

    def test_bool_marker(self):
        self.assertEqual(_authorization({'crossBorder': True})[0], True)
        self.assertEqual(_authorization({'crossBorder': False})[0], False)

    def test_unknown(self):
        self.assertEqual(_authorization({'subject': '普通商品'})[0], None)
        self.assertEqual(_authorization({}), (None, ''))

    def test_plain_tag_is_unknown_not_denied(self):
        # 有标签但没授权标记 → 未知（不能当成供应商明确拒绝）
        self.assertEqual(_authorization({'tags': ['清仓']})[0], None)


class FixtureMappingTest(unittest.TestCase):
    def setUp(self):
        self.rows = Ali1688Source(fixture_path=FIXTURE).search_by_keyword('小白鞋', limit=3)

    def test_prices_are_split(self):
        row = self.rows[0]
        self.assertAlmostEqual(row['cost_cny'], 29.90, places=2)
        self.assertGreater(row['retail_usd'], row['cost_usd'])
        self.assertAlmostEqual(row['price_usd'], row['retail_usd'], places=2)
        self.assertAlmostEqual(row['total_usd'],
                               round(row['price_usd'] + row['ship_usd'], 2), places=2)

    def test_margin_non_negative(self):
        for row in self.rows:
            self.assertGreaterEqual(row['margin_usd'], 0)

    def test_authorization_flag_present(self):
        # fixture 没带授权字段 → 未知（None），同步时会被严格过滤挡掉
        self.assertIsNone(self.rows[0]['authorized'])

    def test_offer_id_kept(self):
        self.assertEqual(self.rows[0]['supplier_offer_id'], '612345678901')


class FakeStore(object):
    def __init__(self, previous=None):
        self.previous = previous or {}
        self.saved = {}
        self.stale_days = None

    def load(self, offer_id):
        return self.previous.get(offer_id)

    def upsert(self, offer_id, product):
        self.saved[offer_id] = product

    def mark_stale(self, days):
        self.stale_days = days
        return 1


class FakeSource(object):
    def __init__(self, rows):
        self.rows = rows

    def search_by_keyword(self, keyword, limit=20):
        return list(self.rows)


def make_row(offer_id='1001', authorized=True, cost_cny=29.9, retail_usd=6.99, locked_at=''):
    return {
        'id': 'id-' + offer_id,
        'platform': '1688',
        'title_zh': '测试商品',
        'title_en': 'test',
        'cost_cny': cost_cny,
        'cost_usd': 4.20,
        'ship_cny': 25.0,
        'ship_usd': 3.51,
        'retail_usd': retail_usd,
        'price_usd': retail_usd,
        'total_usd': round(retail_usd + 3.51, 2),
        'margin_usd': round(retail_usd - 4.20, 2),
        'image': 'https://cbu01.alicdn.com/x.jpg',
        'image_remote': 'https://cbu01.alicdn.com/x.jpg',
        'authorized': authorized,
        'supplier_offer_id': offer_id,
        'price_locked_at': locked_at,
    }


class SyncTest(unittest.TestCase):
    def test_dry_run_writes_nothing(self):
        store = FakeStore()
        stats = ali1688_sync.sync(keywords=['x'], source=FakeSource([make_row()]),
                                  store=store, dry_run=True, mirror_images=False)
        self.assertEqual(stats['kept'], 1)
        self.assertEqual(store.saved, {})

    def test_unknown_auth_dropped_by_default(self):
        store = FakeStore()
        rows = [make_row('1', authorized=None), make_row('2', authorized=False),
                make_row('3', authorized=True)]
        stats = ali1688_sync.sync(keywords=['x'], source=FakeSource(rows), store=store,
                                  mirror_images=False)
        self.assertEqual(stats['kept'], 1)
        self.assertEqual(stats['skipped_unknown_auth'], 1)
        self.assertEqual(stats['skipped_unauthorized'], 1)
        self.assertIn('3', store.saved)

    def test_allow_unknown_marks_unauthorized(self):
        store = FakeStore()
        stats = ali1688_sync.sync(keywords=['x'], source=FakeSource([make_row(authorized=None)]),
                                  store=store, allow_unknown=True, mirror_images=False)
        self.assertEqual(stats['kept'], 1)
        self.assertIs(store.saved['1001']['authorized'], False)

    def test_fresh_lock_reused(self):
        store = FakeStore({'1001': {'retail_usd': 12.99, 'price_locked_at': _now_iso()}})
        ali1688_sync.sync(keywords=['x'], source=FakeSource([make_row(retail_usd=6.99)]),
                          store=store, mirror_images=False)
        saved = store.saved['1001']
        self.assertAlmostEqual(saved['retail_usd'], 12.99, places=2)
        self.assertAlmostEqual(saved['price_usd'], 12.99, places=2)
        self.assertAlmostEqual(saved['margin_usd'], 12.99 - 4.20, places=2)

    def test_lock_below_cost_recomputed(self):
        # 锁价 3.00 < 成本 4.20，必须重算，不能亏本卖
        store = FakeStore({'1001': {'retail_usd': 3.00, 'price_locked_at': _now_iso()}})
        ali1688_sync.sync(keywords=['x'], source=FakeSource([make_row()]),
                          store=store, mirror_images=False)
        self.assertGreater(store.saved['1001']['retail_usd'], 4.20)

    def test_expired_lock_recomputed(self):
        store = FakeStore({'1001': {'retail_usd': 12.99, 'price_locked_at': '2020-01-01T00:00:00'}})
        ali1688_sync.sync(keywords=['x'], source=FakeSource([make_row(retail_usd=6.99)]),
                          store=store, mirror_images=False)
        self.assertAlmostEqual(store.saved['1001']['retail_usd'], 6.99, places=2)


class PricingTest(unittest.TestCase):
    def test_min_margin_floor(self):
        # 成本 1 美元，加价 1.35 只有 0.35 毛利，必须抬到最低毛利 0.5
        price = pricing.retail_price(1.0, markup=1.35, min_margin_usd=0.5, charm=False)
        self.assertAlmostEqual(price, 1.5, places=2)

    def test_charm_rounding(self):
        self.assertEqual(pricing.charm_price(12.34), 12.99)
        self.assertEqual(pricing.charm_price(12.99), 12.99)
        self.assertEqual(pricing.charm_price(13.00), 13.99)
        self.assertEqual(pricing.charm_price(0.10), 0.99)

    def test_quote_consistency(self):
        q = pricing.quote(29.9, 25.0, rate=7.12, markup=1.35, charm=True)
        self.assertAlmostEqual(q['cost_usd'], 4.20, places=2)
        self.assertAlmostEqual(q['ship_usd'], 3.51, places=2)
        self.assertGreaterEqual(q['retail_usd'], q['cost_usd'] + 0.5 - 0.01)


class ImageTest(unittest.TestCase):
    def setUp(self):
        # 不用 mkdtemp：它建的目录权限是 0700，Windows 沙箱下子进程写不进去
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = os.path.join(TMP_ROOT, 'media_' + self._testMethodName)
        os.makedirs(self.tmp, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake(self, content=b'\xff\xd8\xff\xe0test', ctype='image/jpeg', status=200):
        return FakeResponse(payload=None, status=status,
                            headers={'Content-Type': ctype}, content=content)

    def test_rejects_non_alicdn_host(self):
        url = media.mirror('https://evil.example.com/a.jpg', '1', self.tmp, '/x')
        self.assertEqual(url, '')

    def test_rejects_http(self):
        url = media.mirror('http://cbu01.alicdn.com/a.jpg', '1', self.tmp, '/x')
        self.assertEqual(url, '')

    def test_writes_valid_jpeg(self):
        url = media.mirror('https://cbu01.alicdn.com/img/1.jpg', 'offer 1',
                           self.tmp, '/static/img/mirror/1688', session=FakeSession(self.fake()))
        self.assertEqual(url, '/static/img/mirror/1688/offer1.jpg')
        self.assertTrue(os.path.exists(os.path.join(self.tmp, 'offer1.jpg')))

    def test_rejects_non_image_content_type(self):
        url = media.mirror('https://cbu01.alicdn.com/1.jpg', '1', self.tmp, '/x',
                           session=FakeSession(self.fake(ctype='text/html')))
        self.assertEqual(url, '')

    def test_rejects_fake_image_bytes(self):
        url = media.mirror('https://cbu01.alicdn.com/1.jpg', '1', self.tmp, '/x',
                           session=FakeSession(self.fake(content=b'<script>')))
        self.assertEqual(url, '')

    def test_rejects_oversize(self):
        big = b'\xff\xd8\xff' + b'0' * 4096
        url = media.mirror('https://cbu01.alicdn.com/1.jpg', '1', self.tmp, '/x', max_kb=1,
                           session=FakeSession(self.fake(content=big)))
        self.assertEqual(url, '')


class CatalogModeTest(unittest.TestCase):
    def test_mapped_payload_not_remapped(self):
        row = make_row()
        source = Ali1688Source(mode='catalog')
        rows = source._map({'result': {'data': [row]}, '_mapped': True}, 10)
        self.assertEqual(rows[0]['id'], row['id'])
        self.assertEqual(rows[0]['price_usd'], row['price_usd'])


if __name__ == '__main__':
    unittest.main()
