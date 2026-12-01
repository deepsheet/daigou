# -*- coding: utf-8 -*-

"""
汇率服务：人民币 → 美元。

第一期用固定汇率（DG_USD_CNY 可覆盖），真实汇率接口后续接：
- 建议来源：exchangerate.host / open.er-api.com / 银行牌价
- 一天缓存一次即可，不要在每次请求里调外部接口
"""

import os

# 演示用固定汇率；真实汇率接入前，页面上会标注「预估」
DEFAULT_USD_CNY = 7.12


def usd_cny():
    """当前使用的 USD/CNY 汇率（1 美元 = N 人民币）"""
    try:
        rate = float(os.environ.get('DG_USD_CNY') or DEFAULT_USD_CNY)
    except (TypeError, ValueError):
        return DEFAULT_USD_CNY
    return rate if rate > 0 else DEFAULT_USD_CNY


def to_usd(cny):
    """人民币金额转美元，保留两位小数"""
    try:
        return round(float(cny) / usd_cny(), 2)
    except (TypeError, ValueError):
        return 0.0


def money(amount, currency='USD'):
    """格式化金额：$12.90 / ¥39"""
    if currency == 'CNY':
        return '¥%.0f' % amount if float(amount).is_integer() else '¥%.2f' % amount
    return '$%.2f' % amount
