# -*- coding: utf-8 -*-

"""
P1 单测：邮件、订单自动推进/提醒、价格提醒

跑法：
    python -m unittest tests.test_p1 -v
"""

import glob
import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault('DG_MAIL_BACKEND', 'console')

from config import settings  # noqa: E402
from src.common import db  # noqa: E402
from src.services import alerts, mailer, notifications, orders  # noqa: E402
from scripts import order_worker  # noqa: E402

PRODUCT = {
    'id': 'testp1product1',
    'title_en': 'Test Product', 'title_zh': '测试商品',
    'platform': 'pdd', 'platform_name': 'Pinduoduo', 'platform_name_zh': '拼多多',
    'image': '/static/img/products/tote-1.jpg', 'emoji': '👜',
    'price_usd': 5.0, 'ship_usd': 2.0, 'total_usd': 7.0,
    'seller_en': 'Tester', 'seller_zh': '测试卖家', 'rating': 4.5, 'sold': 100,
}


def _today_dir():
    return os.path.join(mailer.MAIL_DIR, datetime.now().strftime('%Y%m%d'))


class MailerTest(unittest.TestCase):
    def test_console_backend_writes_eml(self):
        to = 'mail-test-%s@example.com' % uuid.uuid4().hex[:6]
        result = mailer.send(to, 'Hello', 'plain body', '<b>html</b>')
        self.assertTrue(result['ok'])
        self.assertEqual(result['backend'], 'console')
        files = glob.glob(os.path.join(_today_dir(), '*.eml'))
        self.assertTrue(files, 'console 后端应该写出 .eml 文件')
        newest = max(files, key=os.path.getmtime)
        with open(newest, 'rb') as fp:
            raw = fp.read().decode('utf-8', 'ignore')
        self.assertIn(to, raw)

    def test_invalid_recipient(self):
        self.assertFalse(mailer.send('not-an-email', 'x', 'y')['ok'])


class OrderNotifyTest(unittest.TestCase):
    def setUp(self):
        self.order_no = None
        self.email = 'p1-order-%s@example.com' % uuid.uuid4().hex[:6]

    def tearDown(self):
        if self.order_no:
            db.execute('DELETE FROM dg_order_events WHERE order_no=%s', (self.order_no,))
            db.execute('DELETE FROM dg_orders WHERE order_no=%s', (self.order_no,))

    def test_order_created_sends_email(self):
        before = set(glob.glob(os.path.join(_today_dir(), '*.eml')))
        self.order_no = orders.create_order(
            PRODUCT, self.email, size_label='US 9',
            address={'recipient': 'Tester', 'phone': '+1 415 555 0100', 'country': 'US',
                     'state': 'CA', 'city': 'SF', 'postal': '94105', 'line1': '1 Market', 'line2': ''},
        )
        result = notifications.order_created(self.order_no)
        self.assertTrue(result and result['ok'])
        after = set(glob.glob(os.path.join(_today_dir(), '*.eml'))) - before
        self.assertTrue(after, '下单后应生成一封确认邮件')
        raw = open(max(after, key=os.path.getmtime), 'rb').read().decode('utf-8', 'ignore')
        self.assertIn(self.order_no, raw)
        self.assertIn(self.email, raw)


class OrderWorkerTest(unittest.TestCase):
    def _order(self, status, hours_ago):
        return {'status': status,
                'created_at': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=hours_ago),
                'status_updated_at': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=hours_ago)}

    def test_decide_transitions(self):
        self.assertEqual(order_worker.decide(self._order('paid', settings.AUTO_SOURCING_HOURS + 1)), 'sourcing')
        self.assertIsNone(order_worker.decide(self._order('paid', settings.AUTO_SOURCING_HOURS - 1)))
        self.assertEqual(order_worker.decide(self._order('sourcing', settings.AUTO_SHIP_HOURS + 1)), 'shipped')
        self.assertEqual(order_worker.decide(self._order('shipped', settings.AUTO_DELIVER_HOURS + 1)), 'delivered')
        self.assertIsNone(order_worker.decide(self._order('delivered', 999)))

    def test_needs_reminder(self):
        fresh = {'status': 'paid', 'created_at': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1),
                 'status_updated_at': None, 'order_no': 'SGFAKE000001'}
        old = {'status': 'paid',
               'created_at': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=settings.PAID_REMINDER_HOURS + 1),
               'status_updated_at': None, 'order_no': 'SGFAKE000001'}
        self.assertFalse(order_worker.needs_reminder(fresh))
        self.assertTrue(order_worker.needs_reminder(old))


class PriceAlertTest(unittest.TestCase):
    def setUp(self):
        self.email = 'p1-alert-%s@example.com' % uuid.uuid4().hex[:6]

    def tearDown(self):
        db.execute('DELETE FROM dg_price_alerts WHERE email=%s', (self.email,))

    def test_create_list_cancel(self):
        alert_id, created = alerts.create_or_update(self.email, PRODUCT['id'], 6.0, snapshot=PRODUCT)
        self.assertTrue(created)
        again_id, created2 = alerts.create_or_update(self.email, PRODUCT['id'], 5.5, snapshot=PRODUCT)
        self.assertEqual(alert_id, again_id)
        self.assertFalse(created2)

        rows = alerts.list_for_email(self.email)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['snapshot_title'], 'Test Product')
        self.assertAlmostEqual(float(rows[0]['target_usd']), 5.5, places=2)

        self.assertFalse(alerts.cancel(alert_id, 'other@example.com'))
        self.assertTrue(alerts.cancel(alert_id, self.email))
        self.assertEqual(alerts.list_for_email(self.email)[0]['status'], 'cancelled')

    def test_current_price(self):
        self.assertAlmostEqual(alerts.current_price(PRODUCT), 7.0, places=2)
        self.assertEqual(alerts.current_price({}), 0.0)


if __name__ == '__main__':
    unittest.main()
