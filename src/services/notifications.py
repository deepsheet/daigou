# -*- coding: utf-8 -*-

"""
业务邮件通知（P1）：下单确认、状态变更、价格提醒。

文案用英文（目标用户在美国），带 HTML 版本；所有链接都指向 settings.BASE_URL。
发送失败只记日志，绝不影响下单等主流程。
"""

import json
from urllib.parse import quote

from config import settings
from src.logger import logger
from src.services import mailer, orders

STATUS_TEXT = {
    'paid': ('Order confirmed', 'We received your payment and recorded your order.'),
    'sourcing': ('We are sourcing your item', 'Our team is obtaining your item from the supplier.'),
    'shipped': ('Your order has shipped', 'The parcel is on its way to you.'),
    'delivered': ('Your order was delivered', 'The parcel should be with you now.'),
    'cancelled': ('Your order was cancelled', 'This order has been cancelled.'),
    'refunded': ('Your order was refunded', 'A refund has been recorded for this order.'),
}


def _base():
    return (getattr(settings, 'BASE_URL', '') or '').rstrip('/')


def _order_link(order_no):
    return '%s/order/%s' % (_base(), order_no)


def _lookup_link(email=''):
    link = '%s/order/lookup' % _base()
    if email:
        link += '?email=' + quote(email)
    return link


def _layout(title, intro, rows, link, link_text):
    """统一的纯文本 + HTML 版式"""
    text = [title, '', intro, '']
    for label, value in rows:
        text.append('%s: %s' % (label, value))
    text += ['', '%s: %s' % (link_text, link), '', '— SnapGlobal']
    text_body = '\n'.join(text)

    trs = ''.join(
        '<tr><td style="padding:4px 12px 4px 0;color:#6f7787;font-size:13px">%s</td>'
        '<td style="padding:4px 0;font-size:13px;color:#1b1f27">%s</td></tr>' % (label, value)
        for label, value in rows
    )
    html = (
        '<div style="font-family:-apple-system,Segoe UI,Arial,sans-serif;max-width:520px;margin:0 auto">'
        '<h2 style="font-size:20px;margin:0 0 8px">%s</h2>'
        '<p style="color:#4a5261;margin:0 0 18px">%s</p>'
        '<table style="border-collapse:collapse">%s</table>'
        '<p style="margin:22px 0"><a href="%s" style="background:#f97316;color:#fff;'
        'padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:600">%s</a></p>'
        '<p style="color:#9aa1ad;font-size:12px;margin-top:24px">SnapGlobal · demo store</p>'
        '</div>' % (title, intro, trs, link, link_text)
    )
    return text_body, html


def _send(to, subject, text, html):
    result = mailer.send(to, subject, text, html)
    if not result.get('ok'):
        logger.warning('通知邮件未发送 to=%s subject=%s detail=%s', to, subject, result.get('detail'))
    return result


def order_created(order_no):
    """下单成功：确认邮件"""
    order = orders.get_order(order_no)
    if not order:
        return None
    try:
        address = orders.address_lines(
            json.loads(order['address']) if order.get('address') else None
        )
    except Exception:
        address = []
    rows = [
        ('Order number', order['order_no']),
        ('Item', order['title'] + ((' · size ' + order['size_label']) if order.get('size_label') else '')),
        ('Total', '$%.2f' % (order.get('total_usd') or 0)),
    ]
    if address:
        rows.append(('Shipping to', ', '.join(address)))
    text, html = _layout('Order confirmed',
                         'Thanks for your order. We will email you again when the status changes.',
                         rows, _order_link(order_no), 'View order')
    return _send(order['email'], 'Order %s confirmed' % order_no, text, html)


def order_status_changed(order_no, status):
    """状态变更：通知邮件"""
    order = orders.get_order(order_no)
    if not order:
        return None
    title, intro = STATUS_TEXT.get(status, ('Order update', 'Your order status changed.'))
    rows = [
        ('Order number', order['order_no']),
        ('Item', order['title']),
        ('New status', status),
        ('Total', '$%.2f' % (order.get('total_usd') or 0)),
    ]
    text, html = _layout(title, intro, rows, _order_link(order_no), 'View order')
    return _send(order['email'], '%s · %s' % (title, order_no), text, html)


def order_reminder(order_no, hours):
    """paid 超时未采购：提醒邮件"""
    order = orders.get_order(order_no)
    if not order:
        return None
    rows = [
        ('Order number', order['order_no']),
        ('Item', order['title']),
        ('Waiting', '%d hours' % hours),
    ]
    text, html = _layout('Still working on your order',
                         'Your order has been paid but sourcing is taking a little longer than usual. '
                         'You can check the latest status any time.',
                         rows, _order_link(order_no), 'View order')
    return _send(order['email'], 'Update on your order %s' % order_no, text, html)


def price_alert(alert, product, current_usd):
    """价格跌到目标价：提醒邮件"""
    rows = [
        ('Product', product.get('title_en') or product.get('title_zh') or ''),
        ('Your target', '$%.2f' % (alert.get('target_usd') or 0)),
        ('Current price', '$%.2f' % (current_usd or 0)),
    ]
    link = '%s/product/%s' % (_base(), alert.get('product_id'))
    text, html = _layout('Price drop on a saved item',
                         'Good news — the price is now at or below your target.',
                         rows, link, 'View product')
    return _send(alert['email'], 'Price alert: %s' % (product.get('title_en') or 'saved item'), text, html)
