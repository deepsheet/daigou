# -*- coding: utf-8 -*-

"""
合规静态页：Privacy / Terms / Shipping & Returns / Cookies

英文优先（Google OAuth 审核、Stripe/PayPal 审核都看这几页）。
内容按「演示站」的真实情况写：不收集支付信息、上传图片仅用于识别等。
"""

from flask import Blueprint, render_template

from config import settings

legal_bp = Blueprint('legal', __name__)

PAGES = {
    'privacy': ('Privacy Policy', 'legal/privacy.html'),
    'terms': ('Terms of Service', 'legal/terms.html'),
    'shipping-returns': ('Shipping & Returns', 'legal/shipping.html'),
    'cookies': ('Cookie Notice', 'legal/cookies.html'),
}


def _render(key):
    title, template = PAGES[key]
    return render_template(template, page_title=title, updated='2026-12-03',
                           site=settings.SITE_NAME_EN)


@legal_bp.route('/privacy')
def privacy():
    return _render('privacy')


@legal_bp.route('/terms')
def terms():
    return _render('terms')


@legal_bp.route('/shipping-returns')
def shipping_returns():
    return _render('shipping-returns')


@legal_bp.route('/cookies')
def cookies():
    return _render('cookies')
