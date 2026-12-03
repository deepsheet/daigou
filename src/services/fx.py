# -*- coding: utf-8 -*-

"""
汇率与多币种（P1-6）

- 内部价格一律 USD；展示时按当前币种换算。
- 汇率每天缓存一次到 userdata/cache/fx.json，失败回落内置默认值。
- 数据源：frankfurter.app（免费、无需 Key，ECB 汇率）。
- 结算币种存在购物会话里（session['currency']），订单会记录下单时的币种与汇率。

可用环境变量：
    DG_FX_PROVIDER   frankfurter（默认）/ none
    DG_USD_CNY       CNY→USD 的内部固定汇率（默认 7.12，用于 mock 商品定价）
"""

import json
import os
import time

from flask import session

from src.logger import logger

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE_DIR = os.path.join(PROJECT_ROOT, 'userdata', 'cache')
CACHE_FILE = os.path.join(CACHE_DIR, 'fx.json')
CACHE_TTL = 24 * 3600

DEFAULT_USD_CNY = 7.12

# 展示币种（基准 USD）
SUPPORTED = {
    'USD': {'symbol': '$', 'decimals': 2, 'name': 'US Dollar'},
    'EUR': {'symbol': '€', 'decimals': 2, 'name': 'Euro'},
    'GBP': {'symbol': '£', 'decimals': 2, 'name': 'British Pound'},
    'CAD': {'symbol': 'CA$', 'decimals': 2, 'name': 'Canadian Dollar'},
}

# 兜底汇率（1 USD = N）：接口不可用时使用，页面不显示具体汇率来源
FALLBACK = {'USD': 1.0, 'EUR': 0.92, 'GBP': 0.79, 'CAD': 1.36, 'CNY': 7.12}

PROVIDER = os.environ.get('DG_FX_PROVIDER', 'frankfurter').strip().lower() or 'frankfurter'


def usd_cny():
    """内部定价用：人民币 → 美元"""
    try:
        rate = float(os.environ.get('DG_USD_CNY') or DEFAULT_USD_CNY)
    except (TypeError, ValueError):
        return DEFAULT_USD_CNY
    return rate if rate > 0 else DEFAULT_USD_CNY


def to_usd(cny):
    try:
        return round(float(cny) / usd_cny(), 2)
    except (TypeError, ValueError):
        return 0.0


# ============================================================
# 汇率缓存
# ============================================================
def _read_cache():
    try:
        with open(CACHE_FILE, 'r', encoding='utf-8') as fp:
            data = json.load(fp)
        if data.get('rates') and isinstance(data['rates'], dict):
            return data
    except Exception:
        pass
    return None


def _write_cache(rates, source='frankfurter'):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(CACHE_FILE, 'w', encoding='utf-8') as fp:
            json.dump({'rates': rates, 'fetched_at': int(time.time()), 'source': source}, fp)
    except Exception as exc:
        logger.warning('汇率缓存写入失败: %s', exc)


def _fetch_provider():
    """从 frankfurter.app 拉最新汇率（1 USD = N）"""
    import requests
    resp = requests.get(
        'https://api.frankfurter.app/latest',
        params={'from': 'USD', 'to': 'EUR,GBP,CAD,CNY'},
        timeout=4,
    )
    resp.raise_for_status()
    payload = resp.json() or {}
    rates = payload.get('rates') or {}
    result = {'USD': 1.0}
    for code in ('EUR', 'GBP', 'CAD', 'CNY'):
        value = rates.get(code)
        if value:
            result[code] = float(value)
    if len(result) < 3:
        raise ValueError('汇率返回不完整: %s' % rates)
    return result


def rates():
    """当前汇率表（1 USD = N），带 24 小时缓存"""
    cached = _read_cache()
    if cached and time.time() - int(cached.get('fetched_at') or 0) < CACHE_TTL:
        return cached['rates']

    if PROVIDER != 'none':
        try:
            fresh = _fetch_provider()
            _write_cache(fresh)
            return fresh
        except Exception as exc:
            logger.warning('汇率接口失败，用缓存/兜底: %s', exc)

    if cached:
        return cached['rates']
    return dict(FALLBACK)


def rate(currency):
    currency = (currency or 'USD').upper()
    if currency == 'USD':
        return 1.0
    return float(rates().get(currency) or FALLBACK.get(currency) or 1.0)


def convert(usd_amount, currency):
    """USD 金额 → 目标币种"""
    try:
        return round(float(usd_amount) * rate(currency), 2)
    except (TypeError, ValueError):
        return 0.0


def symbol(currency):
    return SUPPORTED.get((currency or 'USD').upper(), SUPPORTED['USD'])['symbol']


def decimals(currency):
    return SUPPORTED.get((currency or 'USD').upper(), SUPPORTED['USD'])['decimals']


def format_amount(usd_amount, currency=None):
    """把 USD 金额按币种格式化：$12.90 / €11.87 / £9.50 / CA$16.99"""
    if not currency:
        try:
            currency = display_currency()
        except Exception:
            currency = 'USD'
    currency = (currency or 'USD').upper()
    if currency not in SUPPORTED:
        currency = 'USD'
    amount = convert(usd_amount, currency)
    return '%s%.*f' % (symbol(currency), decimals(currency), amount)


def money(amount, currency='USD'):
    """格式化已在该币种下的金额"""
    currency = (currency or 'USD').upper()
    if currency == 'CNY':
        return '¥%.0f' % amount if float(amount).is_integer() else '¥%.2f' % amount
    return '%s%.*f' % (symbol(currency), decimals(currency), amount)


# ============================================================
# 展示币种（会话）
# ============================================================
def normalize(currency):
    code = (currency or '').strip().upper()
    return code if code in SUPPORTED else ''


def display_currency():
    """当前展示币种：session > cookie > USD"""
    from flask import request
    current = normalize(session.get('currency'))
    if current:
        return current
    from_cookie = normalize(request.cookies.get('currency') if request else '')
    return from_cookie or 'USD'


def set_display_currency(currency):
    code = normalize(currency)
    if not code:
        return False
    session['currency'] = code
    return True
