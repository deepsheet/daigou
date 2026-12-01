# -*- coding: utf-8 -*-

"""
商品详情页的数据：简介、功能点、历史价格折线图。

全部由商品快照（id / 标题 / 平台 / 价格）确定性推导：
同一个商品每次打开看到的文案、功能点、价格曲线都一样，不会“随机跳”。
接真实数据后，把 price_history() 换成真实历史价、features() 换成商品属性即可。
"""

import hashlib
import random
from datetime import date


def _seed(product):
    raw = '%s|%s' % (product.get('id', ''), product.get('platform', ''))
    return int(hashlib.sha1(raw.encode('utf-8')).hexdigest()[:8], 16)


def _month_label(year, month):
    return '%d-%02d' % (year, month)


def price_history(product, months=12):
    """
    生成最近 N 个月的历史到手价（美元）。

    用商品 id 做种子做一次带趋势的随机游走，最后一个月等于当前价，
    所以详情页上的「当前价」和列表里一致。

    @param {dict} product - 商品快照
    @param {int} months - 月份数
    @returns {list} [{label, price}]
    """
    current = float(product.get('total_usd') or 0)
    if current <= 0:
        return []

    rng = random.Random(_seed(product))
    today = date.today()

    # 从最早一个月推进到最后一个月；价格在 0.85~1.35 倍之间波动
    values = []
    level = 1.0
    for _ in range(months):
        level += rng.uniform(-0.09, 0.10)
        level = min(1.35, max(0.85, level))
        values.append(level)

    # 把最后一个月钳到当前价，其余按比例缩放
    factor = current / (values[-1] * current) if values[-1] else 1.0
    points = []
    for index, level in enumerate(values):
        year = today.year
        month = today.month - (months - 1 - index)
        while month <= 0:
            month += 12
            year -= 1
        price = round(current * level * factor, 2)
        points.append({'label': _month_label(year, month), 'price': price})

    points[-1]['price'] = round(current, 2)
    return points


def price_stats(points):
    prices = [p['price'] for p in points]
    if not prices:
        return {'low': 0, 'high': 0, 'avg': 0, 'current': 0, 'change': 0}
    current = prices[-1]
    first = prices[0]
    change = round((current - first) / first * 100, 1) if first else 0
    return {
        'low': round(min(prices), 2),
        'high': round(max(prices), 2),
        'avg': round(sum(prices) / len(prices), 2),
        'current': round(current, 2),
        'change': change,
    }


def chart_geometry(points, width=640, height=200, pad_x=44, pad_y=26):
    """
    把价格序列算成 SVG 坐标：折线 path、面积 path、每个点、刻度。

    @returns {dict} line / area / points / x_labels / low / high / current
    """
    if not points:
        return {'line': '', 'area': '', 'points': [], 'x_labels': [], 'low': 0, 'high': 0, 'current': 0}

    prices = [p['price'] for p in points]
    low, high = min(prices), max(prices)
    span = (high - low) or 1
    count = len(points)
    inner_w = width - pad_x * 2
    inner_h = height - pad_y * 2

    coords = []
    for index, point in enumerate(points):
        ratio = index / (count - 1) if count > 1 else 0
        x = pad_x + inner_w * ratio
        y = pad_y + inner_h * (1 - (point['price'] - low) / span)
        coords.append({
            'x': round(x, 1),
            'y': round(y, 1),
            'price': point['price'],
            'label': point['label'],
        })

    line = 'M ' + ' L '.join('%s,%s' % (c['x'], c['y']) for c in coords)
    area = line + ' L %s,%s L %s,%s Z' % (coords[-1]['x'], height - pad_y, coords[0]['x'], height - pad_y)

    # x 轴只标 4 个刻度，避免挤在一起
    step = max(1, count // 4)
    x_labels = [{'x': c['x'], 'label': c['label']} for c in coords[::step]]
    if x_labels and x_labels[-1]['label'] != coords[-1]['label']:
        x_labels[-1] = {'x': coords[-1]['x'], 'label': coords[-1]['label']}

    return {
        'line': line,
        'area': area,
        'points': coords,
        'x_labels': x_labels,
        'low': low,
        'high': high,
        'current': coords[-1]['price'],
        'pad_x': pad_x,
        'pad_y': pad_y,
        'width': width,
        'height': height,
        'base_y': height - pad_y,
    }


def features(product):
    """
    功能点（结构化，文案在模板里用 i18n 拼）。

    @returns {list} [{key, icon, params}]
    """
    rng = random.Random(_seed(product) ^ 0x5F3759DF)
    return [
        {'key': 'detail_feat_ship', 'icon': '🚚', 'params': {'days': rng.choice([7, 8, 9, 10, 12, 14])}},
        {'key': 'detail_feat_seller', 'icon': '🏷️', 'params': {
            'seller': product.get('seller_en') or product.get('seller_zh') or 'factory seller',
            'rating': product.get('rating') or '4.5',
        }},
        {'key': 'detail_feat_sold', 'icon': '📦', 'params': {'sold': '{:,}'.format(int(product.get('sold') or 1000))}},
        {'key': 'detail_feat_guarantee', 'icon': '✅', 'params': {}},
    ]
