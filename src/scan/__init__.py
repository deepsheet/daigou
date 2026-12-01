# -*- coding: utf-8 -*-

"""
拍照识货（第一期）

流程：上传照片 → 千问识图 → 关键词 → mock 商品检索 → 估算美元到手价 → 跳转购买。
本期不产生订单、不收款，只做「识别 + 比价 + 跳站外」。
"""

import json
import os
import threading
import time
import uuid
from datetime import datetime

from flask import Blueprint, abort, g, jsonify, redirect, render_template, request, session, url_for

from config import settings
from src.logger import logger
from src.services import catalog, fx, i18n, orders, product_detail, vision

scan_bp = Blueprint('scan', __name__)

# 上传与记录目录（都在项目根的 userdata/ 下，已被 .gitignore 忽略）
# __file__ = <root>/src/scan/__init__.py → 上溯三层才是项目根
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USERDATA_DIR = os.path.join(ROOT_DIR, 'userdata')
UPLOAD_DIR = os.path.join(USERDATA_DIR, 'uploads')
RECORD_DIR = os.path.join(USERDATA_DIR, 'scans')

ALLOWED_EXTS = tuple(settings.IMAGE_ALLOWED_EXTS)
MAX_MB = settings.IMAGE_MAX_MB

# 简单限流：同一 IP 每小时最多 N 次（本地演示够用，生产换 Redis）
RATE_LIMIT_PER_HOUR = 30
_rate_lock = threading.Lock()
_rate_hits = {}


def _client_ip():
    forwarded = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
    return forwarded or request.remote_addr or 'unknown'


def _check_rate(ip):
    """返回 True 表示允许，False 表示超限"""
    now = time.time()
    window_start = now - 3600
    with _rate_lock:
        hits = [ts for ts in _rate_hits.get(ip, []) if ts >= window_start]
        if len(hits) >= RATE_LIMIT_PER_HOUR:
            _rate_hits[ip] = hits
            return False
        hits.append(now)
        _rate_hits[ip] = hits
        # 顺手清理过期 IP，避免字典无限增长
        if len(_rate_hits) > 500:
            for key in [k for k, v in _rate_hits.items() if not any(ts >= window_start for ts in v)]:
                _rate_hits.pop(key, None)
    return True


def _sniff_image(head):
    """按文件头判断真实图片类型，避免只信扩展名"""
    if head.startswith(b'\xff\xd8\xff'):
        return 'jpg'
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'webp'
    return ''


def _save_upload(file_storage, ext):
    """保存到 userdata/uploads/YYYYMMDD/<uuid>.<ext>，返回绝对路径"""
    day = datetime.now().strftime('%Y%m%d')
    folder = os.path.join(UPLOAD_DIR, day)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, '%s.%s' % (uuid.uuid4().hex, ext))
    file_storage.save(path)
    return path


def _save_record(scan_id, payload):
    """把一次识图结果落盘，方便排查（userdata/scans/YYYYMMDD/<id>.json）"""
    try:
        day = datetime.now().strftime('%Y%m%d')
        folder = os.path.join(RECORD_DIR, day)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, '%s.json' % scan_id), 'w', encoding='utf-8') as fp:
            json.dump(payload, fp, ensure_ascii=False, indent=2)
    except Exception as exc:  # 记录失败不影响主流程
        logger.warning('写入识图记录失败: %s', exc)


def _fail(code, status, **extra):
    body = {'ok': False, 'error': code}
    body.update(extra)
    return jsonify(body), status


def _payload(scan_id, mode, detected, products, elapsed=0.0, image_kb=0.0):
    """统一的结果结构：接口返回、首页关键词搜索、页面首屏预渲染共用"""
    return {
        'ok': True,
        'scan_id': scan_id,
        'mode': mode,
        'detected': detected,
        'products': products,
        'count': len(products),
        'meta': {
            'elapsed': elapsed,
            'usd_cny': fx.usd_cny(),
            'currency': 'USD',
            'image_kb': image_kb,
            'catalog': 'mock',
        },
    }


def _render_scan(lang, initial=None, query=''):
    return render_template(
        'scan/index.html',
        lang=lang,
        t=lambda key, **kw: i18n.t(lang, key, **kw),
        other_lang='zh' if lang == 'en' else 'en',
        max_mb=MAX_MB,
        usd_cny=fx.usd_cny(),
        initial=initial,
        query=query,
    )


# ============================================================
# 页面
# ============================================================
@scan_bp.route('/scan')
def index():
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang
    return _render_scan(lang)


@scan_bp.route('/search')
def search():
    """首页搜索框：关键词直接出一屏结果（第一期复用 mock 检索，不调模型）"""
    query = (request.args.get('q') or '').strip()[:60]
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang
    if not query:
        return redirect(url_for('scan.index'))

    detected = {
        'source': 'mock',
        'scenario': catalog.scenario_for(query),
        'category': query,
        'brand': '',
        'color': '',
        'material': '',
        'title_en': query,
        'title_zh': query,
        'keywords_zh': [query],
        'keywords_en': [query],
        'confidence': 0.0,
    }
    products = catalog.search(detected, limit=settings.MAX_RESULTS_PER_SEARCH)
    payload = _payload(uuid.uuid4().hex, 'mock', detected, products)
    logger.info('关键词搜索 q=%s scenario=%s products=%d', query, detected['scenario'], len(products))
    orders.remember(products)
    return _render_scan(lang, initial=payload, query=query)


# ============================================================
# 接口
# ============================================================
@scan_bp.route('/api/scan', methods=['POST'])
def api_scan():
    if not _check_rate(_client_ip()):
        return _fail('rate_limited', 429, message=i18n.t(session.get('lang'), 'error_rate'))

    upload = request.files.get('photo')
    if not upload or not upload.filename:
        return _fail('no_file', 400, message='no photo uploaded')

    ext = os.path.splitext(upload.filename)[1].lower().lstrip('.')
    if ext not in ALLOWED_EXTS:
        return _fail('bad_type', 400, message=i18n.t(session.get('lang'), 'error_type'))

    head = upload.stream.read(16)
    upload.stream.seek(0)
    sniffed = _sniff_image(head)
    if not sniffed:
        return _fail('bad_type', 400, message=i18n.t(session.get('lang'), 'error_type'))

    # 文件大小：Flask 的 MAX_CONTENT_LENGTH 没配，这里显式判断
    upload.stream.seek(0, os.SEEK_END)
    size = upload.stream.tell()
    upload.stream.seek(0)
    if size > MAX_MB * 1024 * 1024:
        return _fail('too_large', 413, message=i18n.t(session.get('lang'), 'error_size', max_mb=MAX_MB))
    if size == 0:
        return _fail('bad_type', 400, message=i18n.t(session.get('lang'), 'error_type'))

    scan_id = uuid.uuid4().hex
    started = time.time()
    try:
        path = _save_upload(upload, sniffed)
    except Exception as exc:
        logger.exception('保存上传图片失败 scan_id=%s', scan_id)
        return _fail('internal', 500, message=str(exc)[:300])

    engine = vision.get_vision()
    try:
        detected = engine.analyze(path)
    except Exception as exc:
        # 模型侧失败（没网 / Key 失效 / 超时）不把用户卡死：退回 mock，页面标注降级
        logger.exception('识图失败，回退 mock scan_id=%s', scan_id)
        detected = vision.MockVision(reason=str(exc)[:120]).analyze(path)
        detected['fallback'] = True

    try:
        products = catalog.search(detected, limit=settings.MAX_RESULTS_PER_SEARCH)
    except Exception as exc:
        logger.exception('商品检索失败 scan_id=%s', scan_id)
        return _fail('internal', 500, message=str(exc)[:300])

    elapsed = round(time.time() - started, 2)
    mode = 'mock-fallback' if detected.get('fallback') else detected.get('source', 'mock')
    orders.remember(products)
    payload = _payload(scan_id, mode, detected, products, elapsed, round(size / 1024, 1))
    _save_record(scan_id, payload)
    logger.info(
        '识图完成 scan_id=%s mode=%s category=%s products=%d elapsed=%ss',
        scan_id, payload['mode'], detected.get('category'), len(products), elapsed,
    )
    return jsonify(payload)


# ============================================================
# 站内结账（不跳淘宝/拼多多）
# ============================================================
def _render(lang, template, **context):
    context.setdefault('lang', lang)
    context.setdefault('t', lambda key, **kw: i18n.t(lang, key, **kw))
    context.setdefault('usd_cny', fx.usd_cny())
    return render_template(template, **context)


@scan_bp.route('/checkout/<product_id>', methods=['GET', 'POST'])
def checkout(product_id):
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang
    product = orders.lookup(product_id)
    if not product:
        logger.info('结账时找不到商品 product_id=%s（session 过期？）', product_id)
        return redirect(url_for('scan.index'))

    user = g.get('user')
    error = ''
    email = ((request.form.get('email') if request.method == 'POST' else (user or {}).get('email')) or '').strip()

    # 码数：详情页带过来的 size 参与定价，不在码数表里就按第一个码算
    size_label = (request.values.get('size') or '').strip()[:16]
    selected_size, size_variants = product_detail.pick_variant(product, size_label)
    if selected_size:
        size_label = selected_size['label']
    price_usd = selected_size['price_usd'] if selected_size else (product.get('price_usd') or 0)
    ship_usd = product.get('ship_usd') or 0
    total_usd = selected_size['total_usd'] if selected_size else (product.get('total_usd') or 0)

    if request.method == 'POST':
        if not orders.valid_email(email):
            error = i18n.t(lang, 'checkout_bad_email')
        else:
            order_no = orders.create_order(
                product, email, user_id=(user or {}).get('id'), size_label=size_label,
                price_usd=price_usd, ship_usd=ship_usd, total_usd=total_usd,
            )
            return redirect(url_for('scan.order', order_no=order_no))

    return _render(
        lang, 'scan/checkout.html',
        product=product, email=email, error=error,
        title=(product.get('title_zh') if lang == 'zh' else product.get('title_en')) or product.get('title_en') or '',
        platform=(product.get('platform_name_zh') if lang == 'zh' else product.get('platform_name')) or '',
        sizes=size_variants, selected_size=selected_size, size_label=size_label,
        price_usd=price_usd, ship_usd=ship_usd, total_usd=total_usd,
    )


@scan_bp.route('/order/<order_no>')
def order(order_no):
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    row = orders.get_order(order_no)
    if not row:
        abort(404)
    return _render(lang, 'scan/order.html', order=row)


# ============================================================
# 商品详情：简介 + 功能 + 价格历史
# ============================================================
@scan_bp.route('/product/<product_id>')
def product_detail_page(product_id):
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang

    product = orders.lookup(product_id)
    if not product:
        logger.info('详情页找不到商品 product_id=%s（session 过期？）', product_id)
        return redirect(url_for('home.index'))

    title = (product.get('title_zh') if lang == 'zh' else product.get('title_en')) or product.get('title_en') or ''
    platform = (product.get('platform_name_zh') if lang == 'zh' else product.get('platform_name')) or ''

    history = product_detail.price_history(product)
    stats = product_detail.price_stats(history)
    chart = product_detail.chart_geometry(history)

    # 衣物类：码数 + 每个码数的价格
    selected_size, size_variants = product_detail.pick_variant(product, request.args.get('size'))
    price_usd = selected_size['price_usd'] if selected_size else (product.get('price_usd') or 0)
    ship_usd = product.get('ship_usd') or 0
    total_usd = selected_size['total_usd'] if selected_size else (product.get('total_usd') or 0)
    size_kind = product_detail.category_kind(product)
    feature_list = [
        {'icon': f['icon'], 'text': i18n.t(lang, f['key'], **f['params'])}
        for f in product_detail.features(product)
    ]

    return _render(
        lang, 'scan/detail.html',
        product=product, title=title, platform=platform,
        history=history, stats=stats, chart=chart, features=feature_list,
        size_kind=size_kind, sizes=size_variants, selected_size=selected_size,
        price_usd=price_usd, ship_usd=ship_usd, total_usd=total_usd,
        desc_p1=i18n.t(lang, 'detail_desc_p1', title=title, platform=platform),
        desc_p2=i18n.t(lang, 'detail_desc_p2'),
        saved=i18n.t(lang, 'detail_saved', amount='$%.2f' % max(0, stats['high'] - stats['current'])),
        months=len(history),
    )
