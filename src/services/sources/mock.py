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



# ============================================================
# 子品类（P1 修复：识别出键盘就只出键盘，头戴耳机只出头戴耳机）
# ============================================================
SUB_KEYWORDS = {
    'headset': ('头戴', '耳罩', '头戴式', 'over-ear', 'over ear', 'headphone', 'headphones', 'headset', '大耳'),
    'earbuds': ('入耳', '耳塞', 'earbud', 'earbuds', 'tws', 'airpods', '真无线', '半入耳', 'earphone'),
    'keyboard': ('键盘', 'keyboard', 'keycap', '机械键'),
    'mouse': ('鼠标', 'mouse', 'mice'),
    'sneakers': ('鞋', 'sneaker', 'shoe', 'trainer', '靴', 'boot'),
    'backpack': ('双肩包', '背包', 'backpack', 'rucksack'),
    'tote': ('托特', '帆布包', '手提包', 'tote', 'handbag', 'bag', '包'),
    'tshirt': ('t恤', 't-shirt', 'tshirt', '短袖', 'shirt', '上衣', '卫衣', 'hoodie'),
    'watch': ('手表', '手环', 'watch', 'smartwatch', 'band'),
}

SUB_LABELS = {
    'headset': {'en': 'Over-ear headphones', 'zh': '头戴式耳机'},
    'earbuds': {'en': 'Wireless earbuds', 'zh': '入耳式耳机'},
    'keyboard': {'en': 'Keyboards', 'zh': '键盘'},
    'mouse': {'en': 'Mice', 'zh': '鼠标'},
    'sneakers': {'en': 'Sneakers', 'zh': '运动鞋'},
    'tote': {'en': 'Tote bags', 'zh': '托特包'},
    'tshirt': {'en': 'T-shirts', 'zh': 'T恤'},
    'watch': {'en': 'Watches', 'zh': '手表'},
    'backpack': {'en': 'Backpacks', 'zh': '双肩包'},
}

# 每个子品类 6 个商品（真实接入后换成平台数据）
SUBCATEGORY_PRODUCTS = {
    'keyboard': [
        ('机械键盘 87键 热插拔', '87-Key Hot-Swap Mechanical Keyboard', '⌨️', 169, 22,
         '键盘工坊', 'Key Workshop', 4.7, 8600),
        ('无线键盘 三模 静音', 'Tri-Mode Wireless Keyboard, Silent', '⌨️', 129, 20,
         '静音外设厂', 'Silent Gear Factory', 4.5, 23000),
        ('104键 办公键盘 有线', '104-Key Wired Office Keyboard', '⌨️', 69, 18,
         '办公优选', 'Office Picks', 4.4, 54000),
        ('客制化键盘 全键热插拔', 'Custom Mechanical Keyboard, Hot-Swap', '⌨️', 399, 25,
         '客制化实验室', 'Custom Lab', 4.8, 1200),
        ('矮轴机械键盘 便携', 'Low-Profile Mechanical Keyboard', '⌨️', 239, 22,
         '便携键盘店', 'Slim Keys Store', 4.6, 4300),
        ('静音薄膜键盘 防水', 'Quiet Membrane Keyboard, Waterproof', '⌨️', 49, 16,
         '平价外设', 'Budget Peripherals', 4.2, 78000),
    ],
    'mouse': [
        ('无线鼠标 静音 办公', 'Silent Wireless Mouse, Office', '🖱️', 59, 16,
         '外设小铺', 'Peripheral Shop', 4.5, 41000),
        ('游戏鼠标 可编程 宏', 'Programmable Gaming Mouse', '🖱️', 129, 18,
         '电竞装备库', 'Esports Gear', 4.6, 9200),
        ('轻量化游戏鼠标 洞洞', 'Lightweight Honeycomb Gaming Mouse', '🖱️', 99, 18,
         '轻量外设', 'Featherweight Gear', 4.4, 15000),
        ('蓝牙双模鼠标 便携', 'Dual-Mode Bluetooth Mouse', '🖱️', 79, 17,
         '移动办公铺', 'Mobile Office Store', 4.3, 26000),
        ('人体工学鼠标 垂直', 'Ergonomic Vertical Mouse', '🖱️', 149, 19,
         '健康办公', 'Healthy Office', 4.7, 6800),
        ('有线电竞鼠标 高精度', 'Wired Esports Mouse, High DPI', '🖱️', 89, 18,
         '精准电竞', 'Precision Esports', 4.5, 12000),
    ],
    'headset': [
        ('头戴式无线耳机 降噪', 'Wireless Over-Ear Headphones, ANC', '🎧', 299, 25,
         '声学实验室', 'Acoustics Lab', 4.7, 7600),
        ('头戴式游戏耳机 7.1', 'Over-Ear Gaming Headset, 7.1 Surround', '🎧', 199, 24,
         '电竞声场', 'Esports Audio', 4.5, 13000),
        ('头戴式蓝牙耳机 长续航', 'Over-Ear Bluetooth Headphones, Long Battery', '🎧', 159, 22,
         '长续航声学', 'Longplay Audio', 4.4, 21000),
        ('头戴式有线耳机 监听', 'Over-Ear Wired Studio Headphones', '🎧', 239, 20,
         '监听工坊', 'Studio Workshop', 4.8, 3200),
        ('头戴式耳机 学生 折叠', 'Foldable Over-Ear Headphones for Students', '🎧', 89, 20,
         '学生声学', 'Student Audio', 4.2, 48000),
        ('头戴式降噪耳机 旗舰', 'Flagship Over-Ear ANC Headphones', '🎧', 499, 28,
         '旗舰声学', 'Flagship Acoustics', 4.9, 1800),
    ],
    'tshirt': [
        ('纯棉短袖T恤 基础款', 'Basic Cotton T-Shirt', '👕', 39, 18,
         '基础衣橱', 'Basic Wardrobe', 4.4, 62000),
        ('oversize T恤 宽松', 'Oversized Cotton T-Shirt', '👕', 59, 18,
         '宽松工坊', 'Oversize Studio', 4.5, 24000),
        ('印花短袖T恤 情侣', 'Printed T-Shirt, Unisex', '👕', 49, 18,
         '印花小铺', 'Print Shop', 4.3, 33000),
        ('重磅纯棉T恤 厚实', 'Heavyweight Cotton T-Shirt', '👕', 69, 20,
         '重磅衣厂', 'Heavy Cotton Co', 4.6, 9800),
        ('速干运动T恤 透气', 'Quick-Dry Sports T-Shirt', '👕', 45, 18,
         '运动衣橱', 'Sports Wardrobe', 4.4, 41000),
        ('长袖打底衫 基础', 'Basic Long-Sleeve Tee', '👕', 55, 18,
         '打底专营', 'Basics Store', 4.2, 18000),
    ],
    'watch': [
        ('智能手表 运动 心率', 'Smart Watch with Heart Rate', '⌚', 199, 22,
         '智能穿戴', 'Smart Wearables', 4.6, 12000),
        ('智能手环 睡眠监测', 'Fitness Band, Sleep Tracking', '⌚', 129, 18,
         '健康手环', 'Health Band Co', 4.4, 35000),
        ('蓝牙通话手表', 'Bluetooth Calling Watch', '⌚', 259, 24,
         '通话手表厂', 'Call Watch Factory', 4.5, 8600),
        ('复古石英手表 简约', 'Minimal Quartz Watch', '⌚', 89, 18,
         '复古表行', 'Retro Timepieces', 4.3, 15000),
        ('运动手表 GPS', 'GPS Sports Watch', '⌚', 399, 25,
         '户外运动表', 'Outdoor Sports Watch', 4.7, 4200),
        ('儿童电话手表', 'Kids Smart Watch with Calling', '⌚', 159, 20,
         '儿童手表', 'Kids Watch Store', 4.2, 26000),
    ],
    'backpack': [
        ('双肩包 大容量 通勤', 'Large Commuter Backpack', '🎒', 99, 24,
         '通勤包袋', 'Commuter Bags', 4.5, 21000),
        ('电脑双肩包 15.6寸', '15.6-inch Laptop Backpack', '🎒', 129, 24,
         '电脑包厂', 'Laptop Bag Factory', 4.6, 13000),
        ('轻便双肩包 户外', 'Lightweight Outdoor Backpack', '🎒', 79, 22,
         '户外轻装', 'Light Outdoor', 4.4, 28000),
        ('帆布双肩包 学生', 'Canvas Student Backpack', '🎒', 69, 21,
         '学生帆布包', 'Student Canvas', 4.3, 45000),
        ('防水双肩包 骑行', 'Waterproof Cycling Backpack', '🎒', 119, 23,
         '骑行装备', 'Cycling Gear', 4.5, 8600),
        ('小众设计双肩包', 'Designer Daypack', '🎒', 189, 25,
         '独立设计包', 'Indie Design Bags', 4.7, 2600),
    ],
}


def subcategory_for(detected):
    """从识图结果/关键词判断子品类（headset 优先于 earbuds，backpack 优先于 tote）"""
    if isinstance(detected, str):
        text = detected.lower()
    else:
        detected = detected or {}
        text = ' '.join([
            str(detected.get('category') or ''),
            str(detected.get('title_zh') or ''),
            str(detected.get('title_en') or ''),
            ' '.join(detected.get('keywords_zh') or []),
            ' '.join(detected.get('keywords_en') or []),
        ]).lower()

    for sub in ('headset', 'earbuds', 'keyboard', 'mouse', 'backpack', 'tote',
                'tshirt', 'watch', 'sneakers'):
        if any(word in text for word in SUB_KEYWORDS[sub]):
            return sub
    return ''


def subcategory_label(sub, lang='en'):
    info = SUB_LABELS.get(sub)
    if not info:
        return ''
    return info.get(lang) or info['en']


IMAGE_COUNTS = {'sneakers': 8, 'tote': 8, 'earbuds': 8}


def _image_for_sub(sub, index):
    prefix = sub if sub in IMAGE_COUNTS or sub in SUBCATEGORY_PRODUCTS or sub in ('generic',) else 'generic'
    count = IMAGE_COUNTS.get(prefix, 6)
    return '%s/%s-%d.jpg' % (IMAGE_DIR, prefix, index % count + 1)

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
         seller_zh, seller_en, rating, sold, seed, index, image='', subcategory=''):
    if not image:
        image = TITLE_IMAGES.get(title_zh)
        if image:
            image = '%s/%s' % (IMAGE_DIR, image)
        else:
            image = _image_for_sub(subcategory, index)
    price_usd = fx.to_usd(price_cny)
    ship_usd = fx.to_usd(ship_cny)
    return {
        'id': _product_id(platform, index, seed),
        'platform': platform,
        'platform_name': PLATFORMS.get(platform, {}).get('name', platform),
        'platform_name_zh': PLATFORMS.get(platform, {}).get('name_zh', platform),
        'title_zh': title_zh,
        'title_en': title_en,
        'subcategory': subcategory,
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
            image=_image_for_sub('generic', index),
        ))
    return rows


class MockSource(CatalogSource):
    """演示数据源：先判子品类，再只返回该品类的商品"""

    name = 'mock'
    label = 'Demo'

    def search_by_image(self, detected, image_path=None, limit=20):
        detected = detected or {}
        sub = detected.get('subcategory') or subcategory_for(detected)
        if not sub:
            hint = ' '.join([detected.get('category') or ''] +
                            list(detected.get('keywords_zh') or []) +
                            list(detected.get('keywords_en') or []))
            scenario = scenario_for(hint)
            if scenario:
                sub = scenario

        seed = hashlib.sha1((sub or 'generic').encode('utf-8')).hexdigest()[:8]

        # 1) 三个老场景：用已有的实拍图
        if sub in SCENARIO_PRODUCTS:
            return [_row(*row, seed, index, subcategory=sub)
                    for index, row in enumerate(SCENARIO_PRODUCTS[sub])]

        # 2) 其他子品类：只返回该品类的商品
        if sub in SUBCATEGORY_PRODUCTS:
            rows = []
            for index, item in enumerate(SUBCATEGORY_PRODUCTS[sub]):
                platform = 'pdd' if index % 2 == 0 else 'taobao'
                rows.append(_row(platform, *item, seed, index, subcategory=sub))
            return rows

        # 3) 品类未知：通用商品 + 通用图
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
