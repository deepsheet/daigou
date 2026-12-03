# -*- coding: utf-8 -*-

"""mock 数据源：把原来 catalog.py 里的演示数据整体搬到这里，行为保持不变。"""

import hashlib

from src.services import fx
from src.services.sources.base import CatalogSource

# 商品图：来自 Wikimedia Commons 的自由授权实拍（见 src/static/img/products/CREDITS.md）
IMAGE_DIR = '/static/img/products'
IMAGE_POOL = ['sneakers-%d.jpg' % i for i in range(1, 9)] + \
             ['tote-%d.jpg' % i for i in range(1, 9)] + \
             ['earbuds-%d.jpg' % i for i in range(1, 9)]

PLATFORMS = {
    'taobao': {'name': 'Taobao', 'name_zh': '淘宝'},
    'pdd': {'name': 'Pinduoduo', 'name_zh': '拼多多'},
    '1688': {'name': '1688', 'name_zh': '1688'},
}

TITLE_IMAGES = {
    # 运动鞋
    '基础款小白鞋 男女同款': 'sneakers-6.jpg',
    '韩版百搭帆布鞋 低帮': 'sneakers-4.jpg',
    '厚底小白鞋 学生款': 'sneakers-5.jpg',
    '真皮板鞋 头层牛皮': 'sneakers-3.jpg',
    '透气帆布鞋 夏天款': 'sneakers-2.jpg',
    '复古德训鞋 小众设计': 'sneakers-1.jpg',
    '软底运动鞋 跑步': 'sneakers-8.jpg',
    '厚底增高板鞋': 'sneakers-7.jpg',
    # 包袋
    '帆布托特包 大容量': 'tote-2.jpg',
    '水洗帆布包 通勤': 'tote-6.jpg',
    '简约购物袋 单肩': 'tote-3.jpg',
    '加厚帆布托特 拉链': 'tote-1.jpg',
    '字母印花帆布包': 'tote-7.jpg',
    '小众设计托特包 皮革拼接': 'tote-4.jpg',
    '环保帆布袋 定制': 'tote-5.jpg',
    '日系帆布手提包': 'tote-8.jpg',
    # 音频
    '无线蓝牙耳机 半入耳': 'earbuds-1.jpg',
    'TWS蓝牙耳机 降噪': 'earbuds-4.jpg',
    '运动蓝牙耳机 挂耳': 'earbuds-5.jpg',
    '入耳式蓝牙耳机 重低音': 'earbuds-6.jpg',
    '单耳蓝牙耳机 商务': 'earbuds-7.jpg',
    '主动降噪耳机 长续航': 'earbuds-3.jpg',
    '骨传导耳机 不入耳': 'earbuds-8.jpg',
    '游戏低延迟蓝牙耳机': 'earbuds-2.jpg',
}

SCENARIO_PRODUCTS = {
    'sneakers': [
        ('pdd', '基础款小白鞋 男女同款', 'Basic White Sneakers, Unisex', '👟', 39.0, 22.0,
         '步步鞋厂', 'Bubu Shoes Factory', 4.6, 32000),
        ('taobao', '韩版百搭帆布鞋 低帮', 'Korean Low-Top Canvas Shoes', '👟', 59.0, 25.0,
         '橘子运动专营店', 'Orange Sports Store', 4.7, 8600),
        ('pdd', '厚底小白鞋 学生款', 'Chunky-Sole White Sneakers', '👟', 29.9, 28.0,
         '校园优选', 'Campus Picks', 4.4, 120000),
        ('taobao', '真皮板鞋 头层牛皮', 'Genuine Leather Skate Shoes', '👟', 89.0, 20.0,
         '质感鞋铺', 'Texture Footwear', 4.8, 2100),
        ('pdd', '透气帆布鞋 夏天款', 'Breathable Canvas Shoes', '👟', 45.0, 18.0,
         '清凉鞋业', 'Cool Breeze Shoes', 4.5, 45000),
        ('taobao', '复古德训鞋 小众设计', 'Retro German Army Trainers', '👟', 129.0, 30.0,
         '小众鞋物', 'Niche Sneaker Lab', 4.9, 900),
        ('pdd', '软底运动鞋 跑步', 'Soft-Sole Running Shoes', '👟', 35.5, 25.0,
         '轻跑工厂店', 'Lightrun Factory', 4.3, 78000),
        ('taobao', '厚底增高板鞋', 'Platform Skate Shoes', '👟', 69.0, 22.0,
         '潮流鞋库', 'Trendy Kicks', 4.6, 5400),
    ],
    'tote': [
        ('pdd', '帆布托特包 大容量', 'Large Canvas Tote Bag', '👜', 25.0, 20.0,
         '布艺人', 'Fabric Artisan', 4.5, 56000),
        ('taobao', '水洗帆布包 通勤', 'Washed Canvas Commuter Bag', '👜', 39.0, 18.0,
         '慢生活包袋', 'Slow Life Bags', 4.7, 12000),
        ('pdd', '简约购物袋 单肩', 'Minimalist Shoulder Shopper', '👜', 19.9, 22.0,
         '日常杂货铺', 'Daily Grocery Store', 4.2, 210000),
        ('taobao', '加厚帆布托特 拉链', 'Heavy-Duty Tote with Zipper', '👜', 69.0, 20.0,
         '匠心布袋', 'Craft Canvas', 4.8, 4300),
        ('pdd', '字母印花帆布包', 'Letter-Print Canvas Bag', '👜', 32.0, 19.0,
         '印花工坊', 'Print Workshop', 4.4, 33000),
        ('taobao', '小众设计托特包 皮革拼接', 'Designer Tote, Leather Trim', '👜', 89.0, 25.0,
         '独立设计集合', 'Indie Design Collective', 4.7, 1800),
        ('pdd', '环保帆布袋 定制', 'Eco Canvas Bag (Customizable)', '👜', 28.5, 21.0,
         '环保布包厂', 'Eco Bag Factory', 4.3, 98000),
        ('taobao', '日系帆布手提包', 'Japanese-Style Canvas Handbag', '👜', 55.0, 20.0,
         '和风杂货', 'Japan-Style Goods', 4.6, 6800),
    ],
    'earbuds': [
        ('pdd', '无线蓝牙耳机 半入耳', 'Semi-In-Ear Wireless Earbuds', '🎧', 19.9, 12.0,
         '声动数码', 'Soundmotion Digital', 4.1, 450000),
        ('taobao', 'TWS蓝牙耳机 降噪', 'TWS Earbuds with Noise Reduction', '🎧', 39.0, 15.0,
         '听音专营店', 'Listen Audio Store', 4.4, 32000),
        ('pdd', '运动蓝牙耳机 挂耳', 'Sports Hook Earbuds', '🎧', 29.9, 12.0,
         '运动声学', 'Sports Acoustics', 4.2, 180000),
        ('taobao', '入耳式蓝牙耳机 重低音', 'In-Ear Earbuds with Deep Bass', '🎧', 69.0, 15.0,
         '低频实验室', 'Deep Bass Lab', 4.6, 12000),
        ('pdd', '单耳蓝牙耳机 商务', 'Single-Ear Bluetooth Headset', '🎧', 15.9, 12.0,
         '商务数码', 'Business Digital', 3.9, 260000),
        ('taobao', '主动降噪耳机 长续航', 'ANC Earbuds, Long Battery Life', '🎧', 129.0, 18.0,
         '静界声学', 'Silent World Audio', 4.7, 5600),
        ('pdd', '骨传导耳机 不入耳', 'Bone-Conduction Open-Ear Phones', '🎧', 45.0, 12.0,
         '骨传导工厂', 'Bone-Conduction Factory', 4.3, 76000),
        ('taobao', '游戏低延迟蓝牙耳机', 'Low-Latency Gaming Earbuds', '🎧', 99.0, 15.0,
         '电竞外设铺', 'Esports Gear Shop', 4.5, 3400),
    ],
}

GENERIC_SUFFIXES = [
    ('基础款', 'Basic', 0.55, 24.0),
    ('热销款', 'Bestseller', 0.85, 26.0),
    ('升级款', 'Upgraded', 1.20, 20.0),
    ('高端款', 'Premium', 1.85, 19.0),
    ('轻便款', 'Lightweight', 0.75, 22.0),
    ('耐用款', 'Durable', 1.05, 21.0),
    ('学生款', 'Student Pick', 0.45, 25.0),
    ('设计师款', 'Designer Pick', 2.30, 18.0),
]

SCENARIO_KEYWORDS = {
    'sneakers': ('sneaker', 'shoe', 'trainer', '鞋', '板鞋', '帆布鞋', '运动鞋', '小白鞋'),
    'tote': ('bag', 'tote', 'handbag', '包', '托特', '帆布包', '手提'),
    'earbuds': ('earbud', 'headphone', 'earphone', 'audio', '耳机', '蓝牙', '音频'),
}


def scenario_for(keyword):
    """关键词 → 演示场景；命中不了返回空串（走通用 mock 商品）"""
    text = (keyword or '').lower()
    for scenario, words in SCENARIO_KEYWORDS.items():
        if any(word in text for word in words):
            return scenario
    return ''


def _image_for(scenario, index, seed=''):
    if scenario in ('sneakers', 'tote', 'earbuds'):
        return '%s/%s-%d.jpg' % (IMAGE_DIR, scenario, index % 8 + 1)
    digest = hashlib.sha1(('img-%s-%s' % (seed, index)).encode('utf-8')).digest()
    return '%s/%s' % (IMAGE_DIR, IMAGE_POOL[digest[0] % len(IMAGE_POOL)])


def _product_id(platform, index, seed):
    raw = '%s-%s-%s' % (platform, index, seed)
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]


def _row(platform, title_zh, title_en, emoji, price_cny, ship_cny,
         seller_zh, seller_en, rating, sold, seed, index, image=''):
    if not image:
        image = TITLE_IMAGES.get(title_zh)
        if image:
            image = '%s/%s' % (IMAGE_DIR, image)
    price_usd = fx.to_usd(price_cny)
    ship_usd = fx.to_usd(ship_cny)
    return {
        'id': _product_id(platform, index, seed),
        'platform': platform,
        'platform_name': PLATFORMS.get(platform, {}).get('name', platform),
        'platform_name_zh': PLATFORMS.get(platform, {}).get('name_zh', platform),
        'title_zh': title_zh,
        'title_en': title_en,
        'emoji': emoji,
        'image': image,
        'price_cny': round(price_cny, 2),
        'ship_cny': round(ship_cny, 2),
        'price_usd': price_usd,
        'ship_usd': ship_usd,
        'total_usd': round(price_usd + ship_usd, 2),
        'seller_zh': seller_zh,
        'seller_en': seller_en,
        'rating': rating,
        'sold': sold,
    }


def _generic_products(detected, limit):
    keywords_zh = detected.get('keywords_zh') or [detected.get('category') or '同款']
    keywords_en = detected.get('keywords_en') or [detected.get('category') or 'item']
    base_zh = keywords_zh[0]
    base_en = (detected.get('title_en') or keywords_en[0] or 'Matching Item').strip()
    seed = hashlib.sha1(('%s|%s' % (base_en, base_zh)).encode('utf-8')).hexdigest()[:8]

    rows = []
    for index, (suffix_zh, suffix_en, factor, ship) in enumerate(GENERIC_SUFFIXES[:limit]):
        platform = 'pdd' if index % 2 == 0 else 'taobao'
        rows.append(_row(
            platform,
            '%s %s' % (suffix_zh, base_zh),
            '%s %s' % (suffix_en, base_en),
            '📦',
            round(18.0 * factor * 10) / 10,
            ship,
            '源头工厂' if platform == 'pdd' else '品牌旗舰店',
            'Factory Direct' if platform == 'pdd' else 'Official Flagship Store',
            round(4.1 + (index % 5) * 0.2, 1),
            800 + (index * 3700) % 52000,
            seed,
            index,
            image=_image_for('', index, seed),
        ))
    return rows


class MockSource(CatalogSource):
    """演示数据源：不需要任何 Key，前端零改动即可跑通"""

    name = 'mock'
    label = 'Demo'

    def search_by_image(self, detected, image_path=None, limit=20):
        detected = detected or {}
        scenario = detected.get('scenario') or ''
        if not scenario:
            hint = ' '.join([detected.get('category') or ''] +
                            list(detected.get('keywords_zh') or []) +
                            list(detected.get('keywords_en') or []))
            scenario = scenario_for(hint)
        seed = hashlib.sha1(scenario.encode('utf-8')).hexdigest()[:8] if scenario else ''

        if scenario in SCENARIO_PRODUCTS:
            return [_row(*row, seed, index) for index, row in enumerate(SCENARIO_PRODUCTS[scenario])]
        return _generic_products(detected, limit)

    def search_by_keyword(self, keyword, limit=20):
        detected = {
            'source': 'mock',
            'scenario': scenario_for(keyword),
            'category': keyword,
            'title_en': keyword,
            'title_zh': keyword,
            'keywords_zh': [keyword],
            'keywords_en': [keyword],
        }
        return self.search_by_image(detected, limit=limit)
