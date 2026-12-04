# -*- coding: utf-8 -*-

"""
商品图库构建（本地可复现）

背景：本机网络访问不到淘宝/拼多多的图片 CDN，也不应抓取；Wikimedia 的搜索接口被限流，
但「已知文件名」的图片直链可以下载。因此这里做两件事：

1. 把已经下载到的真实商品照片裁剪成 420×420，生成多个取景变体（keyboard / headset）；
2. 对于没有实拍的品类（mouse / tshirt / watch / backpack / generic），
   用 Pillow 画同风格的扁平示意图，保证「图片和商品类型一致」。

输出：src/static/img/products/<sub>-<n>.jpg + catalog_images.json
接真实数据源后，这个脚本的产出会被平台图片替换，前端字段不变。

用法：
    python scripts/build_catalog_images.py
"""

import json
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRODUCT_DIR = os.path.join(ROOT, 'src', 'static', 'img', 'products')
PROBE_DIR = os.path.join(ROOT, 'userdata', 'tmp', 'probe')
TMP_DIR = os.path.join(ROOT, 'userdata', 'tmp')
SIZE = 420

BG = (15, 19, 25)
CARD = (22, 27, 35)
INK = (228, 232, 238)
MUTED = (120, 130, 145)
ACCENT = (249, 115, 22)


# ============================================================
# 真实照片：裁剪 + 取景变体
# ============================================================
def _cover(img, size=SIZE):
    img = img.convert('RGB')
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    return img.crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)


def photo_variants(src, prefix, count=6):
    """一张实拍 → 多个取景变体（不同缩放/偏移/亮度），避免重复感"""
    base = _cover(Image.open(src))
    variants = []
    for i in range(count):
        scale = 0.72 + (i % 3) * 0.12
        size = int(SIZE * scale)
        crop = base.resize((size, size), Image.LANCZOS)
        canvas = Image.new('RGB', (SIZE, SIZE), BG)
        # 位置在中心附近轻微偏移
        ox = (SIZE - size) // 2 + ((i % 3) - 1) * 14
        oy = (SIZE - size) // 2 + ((i // 3) - 0) * 12
        canvas.paste(crop, (ox, oy))
        # 轻微亮度/对比变化
        factor = 1.0 + ((i % 5) - 2) * 0.04
        canvas = canvas.point(lambda v: max(0, min(255, int(v * factor))))
        out = os.path.join(PRODUCT_DIR, '%s-%d.jpg' % (prefix, i + 1))
        canvas.save(out, 'JPEG', quality=86)
        variants.append(os.path.basename(out))
    return variants


# ============================================================
# 示意图：扁平风格，深色背景 + 橙色点缀
# ============================================================
def _canvas():
    img = Image.new('RGB', (SIZE, SIZE), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((18, 18, SIZE - 18, SIZE - 18), radius=24, fill=CARD)
    d.rounded_rectangle((18, 18, SIZE - 18, SIZE - 18), radius=24, outline=(34, 40, 50), width=2)
    return img, d


def draw_keyboard(accent=ACCENT):
    img, d = _canvas()
    x0, y0, x1, y1 = 60, 140, 360, 285
    d.rounded_rectangle((x0, y0, x1, y1), radius=16, fill=(238, 241, 245))
    d.rounded_rectangle((x0 + 8, y0 + 8, x1 - 8, y1 - 8), radius=10, fill=(32, 38, 48))
    for row in range(4):
        for col in range(12):
            kx = x0 + 18 + col * 23
            ky = y0 + 16 + row * 22
            d.rounded_rectangle((kx, ky, kx + 18, ky + 16), radius=4,
                                fill=(58, 66, 78) if (row + col) % 7 else accent)
    d.rounded_rectangle((x0 + 80, y1 - 32, x1 - 80, y1 - 16), radius=6, fill=(58, 66, 78))
    return img


def draw_mouse(accent=ACCENT):
    img, d = _canvas()
    d.ellipse((140, 95, 280, 320), fill=(238, 241, 245))
    d.ellipse((150, 105, 270, 310), fill=(30, 36, 45))
    d.line((210, 115, 210, 205), fill=MUTED, width=3)
    d.ellipse((200, 130, 220, 175), fill=accent)
    d.arc((150, 95, 270, 175), start=200, end=340, fill=MUTED, width=3)
    return img


def draw_headset(accent=ACCENT):
    img, d = _canvas()
    d.arc((90, 80, 330, 320), start=200, end=340, fill=(238, 241, 245), width=22)
    d.line((105, 200, 105, 265), fill=(238, 241, 245), width=22)
    d.line((315, 200, 315, 265), fill=(238, 241, 245), width=22)
    d.rounded_rectangle((72, 240, 138, 330), radius=26, fill=(238, 241, 245))
    d.rounded_rectangle((282, 240, 348, 330), radius=26, fill=(238, 241, 245))
    d.rounded_rectangle((84, 252, 126, 318), radius=18, fill=(30, 36, 45))
    d.rounded_rectangle((294, 252, 336, 318), radius=18, fill=(30, 36, 45))
    d.ellipse((196, 240, 224, 268), fill=accent)
    return img


def draw_earbuds(accent=ACCENT):
    img, d = _canvas()
    d.rounded_rectangle((70, 120, 250, 300), radius=34, fill=(238, 241, 245))
    d.rounded_rectangle((84, 134, 236, 286), radius=26, fill=(30, 36, 45))
    d.ellipse((262, 150, 330, 218), fill=(238, 241, 245))
    d.ellipse((272, 160, 320, 208), fill=(30, 36, 45))
    d.ellipse((292, 236, 342, 286), fill=accent)
    d.rounded_rectangle((104, 160, 150, 260), radius=22, fill=(238, 241, 245))
    return img


def draw_tshirt(accent=ACCENT):
    img, d = _canvas()
    points = [(150, 110), (190, 90), (230, 90), (270, 110), (330, 170), (300, 210),
              (270, 190), (270, 330), (150, 330), (150, 190), (120, 210), (90, 170)]
    d.polygon(points, fill=(238, 241, 245))
    d.polygon([(190, 90), (230, 90), (210, 130)], fill=(30, 36, 45))
    d.rectangle((150, 300, 270, 330), fill=accent)
    return img


def draw_watch(accent=ACCENT):
    img, d = _canvas()
    d.rounded_rectangle((185, 60, 235, 360), radius=24, fill=(238, 241, 245))
    d.rounded_rectangle((130, 140, 290, 280), radius=32, fill=(238, 241, 245))
    d.rounded_rectangle((142, 152, 278, 268), radius=24, fill=(24, 29, 38))
    d.ellipse((190, 185, 230, 225), fill=accent)
    d.line((210, 195, 210, 240), fill=(238, 241, 245), width=4)
    return img


def draw_backpack(accent=ACCENT):
    img, d = _canvas()
    d.rounded_rectangle((120, 105, 300, 340), radius=40, fill=(238, 241, 245))
    d.rounded_rectangle((140, 160, 280, 230), radius=22, fill=(30, 36, 45))
    d.rounded_rectangle((150, 250, 270, 320), radius=16, fill=(30, 36, 45))
    d.line((120, 150, 90, 260), fill=(238, 241, 245), width=14)
    d.line((300, 150, 330, 260), fill=(238, 241, 245), width=14)
    d.rounded_rectangle((192, 250, 228, 262), radius=6, fill=accent)
    return img


def draw_generic(accent=ACCENT):
    img, d = _canvas()
    d.rounded_rectangle((110, 150, 310, 300), radius=18, fill=(238, 241, 245))
    d.line((110, 150, 210, 210), fill=(200, 205, 212), width=6)
    d.line((310, 150, 210, 210), fill=(200, 205, 212), width=6)
    d.rounded_rectangle((190, 190, 230, 230), radius=8, fill=accent)
    return img


ILLUSTRATORS = {
    'keyboard': draw_keyboard,
    'mouse': draw_mouse,
    'headset': draw_headset,
    'earbuds': draw_earbuds,
    'tshirt': draw_tshirt,
    'watch': draw_watch,
    'backpack': draw_backpack,
    'generic': draw_generic,
}


def draw_variants(prefix, count=6):
    """同一示意图做 6 个配色/缩放变体"""
    files = []
    accents = [ACCENT, (247, 147, 66), (255, 166, 92), (232, 100, 12), (255, 183, 128), (214, 86, 10)]
    for i in range(count):
        drawer = ILLUSTRATORS[prefix]
        img = drawer(accents[i % len(accents)])
        scale = 0.92 + (i % 3) * 0.04
        if scale != 1.0:
            size = int(SIZE * scale)
            img = img.resize((size, size), Image.LANCZOS)
            canvas = Image.new('RGB', (SIZE, SIZE), BG)
            canvas.paste(img, ((SIZE - size) // 2, (SIZE - size) // 2))
            img = canvas
        out = os.path.join(PRODUCT_DIR, '%s-%d.jpg' % (prefix, i + 1))
        img.save(out, 'JPEG', quality=88)
        files.append(os.path.basename(out))
    return files


def main():
    os.makedirs(PRODUCT_DIR, exist_ok=True)
    manifest = {}

    # 已有的实拍：sneakers / tote / earbuds 保持不变
    for prefix in ('sneakers', 'tote', 'earbuds'):
        manifest[prefix] = ['%s-%d.jpg' % (prefix, i) for i in range(1, 9)]

    # 实拍：键盘 / 头戴耳机
    photo_map = {
        'keyboard': [os.path.join(PROBE_DIR, 'keyboard__Dell_keyboard.jpg')],
        'headset': [os.path.join(TMP_DIR, 'probe_headphones.jpg')],
    }
    for prefix, sources in photo_map.items():
        files = []
        for src in sources:
            if os.path.exists(src):
                files.extend(photo_variants(src, prefix))
        if files:
            manifest[prefix] = files
        else:
            manifest[prefix] = draw_variants(prefix)

    # 没有实拍的品类：示意图
    for prefix in ('mouse', 'tshirt', 'watch', 'backpack', 'generic'):
        manifest[prefix] = draw_variants(prefix)

    with open(os.path.join(PRODUCT_DIR, 'catalog_images.json'), 'w', encoding='utf-8') as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)

    for prefix, files in manifest.items():
        print('%-10s %d %s' % (prefix, len(files), files[:2]))


if __name__ == '__main__':
    main()
