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


# ============================================================
# 尺码 / 码数与价格
# ============================================================
SHOE_WORDS = ('sneaker', 'shoe', 'trainer', 'boot', 'sandal', 'slipper', 'canvas shoes',
              '鞋', '靴', '拖鞋', '板鞋', '帆布鞋', '运动鞋')
CLOTH_WORDS = ('shirt', 't-shirt', 'tee', 'dress', 'jacket', 'coat', 'hoodie', 'pants',
               'jeans', 'skirt', 'sweater', 'clothing', 'apparel',
               '衣', '裤', '裙', '外套', 't恤', 'T恤', '衬衫', '卫衣', '夹克', '羽绒')

SHOE_SIZES = ['US 6', 'US 6.5', 'US 7', 'US 7.5', 'US 8', 'US 8.5',
              'US 9', 'US 9.5', 'US 10', 'US 10.5', 'US 11', 'US 12']
CLOTH_SIZES = ['S', 'M', 'L', 'XL', 'XXL']

# 不同码数的价格系数（冷门码略贵，符合实际代购行情）
SHOE_FACTORS = [1.00, 1.00, 1.00, 1.01, 1.01, 1.02, 1.02, 1.03, 1.04, 1.05, 1.07, 1.10]
CLOTH_FACTORS = [0.96, 1.00, 1.04, 1.08, 1.12]

# 尺码表（US → EU → CM；服饰 → 胸围/衣长）
SHOE_GUIDE = [
    ('US 6', 'EU 38', '24 cm'), ('US 7', 'EU 40', '25 cm'), ('US 8', 'EU 41', '26 cm'),
    ('US 9', 'EU 42.5', '27 cm'), ('US 10', 'EU 44', '28 cm'), ('US 11', 'EU 45', '29 cm'),
    ('US 12', 'EU 46', '30 cm'),
]
CLOTH_GUIDE = [
    ('S', 'Chest 34-36 in', 'Length 27 in'), ('M', 'Chest 38-40 in', 'Length 28 in'),
    ('L', 'Chest 42-44 in', 'Length 29 in'), ('XL', 'Chest 46-48 in', 'Length 30 in'),
    ('XXL', 'Chest 50-52 in', 'Length 31 in'),
]


def category_kind(product):
    """判断是不是「衣物类」以及是哪一类：shoe / clothing / ''（不需要码数）"""
    text = ('%s %s' % (product.get('title_en') or '', product.get('title_zh') or '')).lower()
    if any(word.lower() in text for word in SHOE_WORDS):
        return 'shoe'
    if any(word.lower() in text for word in CLOTH_WORDS):
        return 'clothing'
    return ''


def size_variants(product):
    """
    码数列表 + 每个码数的价格。

    @returns {list} [{label, price_usd, total_usd, factor}]
    """
    kind = category_kind(product)
    if not kind:
        return []

    # 用「商品价」做基准，运费单独加，别把运费也乘进系数里
    base_item = float(product.get('price_usd') or 0)
    ship = float(product.get('ship_usd') or 0)
    base = base_item
    if kind == 'shoe':
        labels, factors = SHOE_SIZES, SHOE_FACTORS
    else:
        labels, factors = CLOTH_SIZES, CLOTH_FACTORS

    variants = []
    seed = hashlib.sha1(('%s-sizes' % (product.get('id') or '')).encode('utf-8')).digest()
    for index, (label, factor) in enumerate(zip(labels, factors)):
        item_price = round(base * factor, 2)
        # 约 1/6 的码数缺货（按商品 id + 码数确定性生成，刷新不会变）
        out = (seed[index % len(seed)] + index) % 6 == 0
        variants.append({
            'label': label,
            'price_usd': item_price,
            'total_usd': round(item_price + ship, 2),
            'factor': factor,
            'stock': 0 if out else 1 + (seed[(index + 1) % len(seed)] + index) % 30,
            'in_stock': not out,
        })
    return variants


def pick_variant(product, size_label=None):
    """
    选中某个码数；没传或传错时返回第一个。

    @returns {tuple} (variant, all_variants)
    """
    variants = size_variants(product)
    if not variants:
        return None, []
    if size_label:
        for variant in variants:
            if variant['label'].lower() == str(size_label).strip().lower():
                return variant, variants
    for variant in variants:
        if variant['in_stock']:
            return variant, variants
    return variants[0], variants


def size_guide(product):
    """码数对照表：鞋 US/EU/CM、服饰 S-XXL"""
    kind = category_kind(product)
    if kind == 'shoe':
        return {'kind': 'shoe', 'rows': SHOE_GUIDE, 'headers': ('US', 'EU', 'Foot length')}
    if kind == 'clothing':
        return {'kind': 'clothing', 'rows': CLOTH_GUIDE, 'headers': ('Size', 'Chest', 'Length')}
    return None
