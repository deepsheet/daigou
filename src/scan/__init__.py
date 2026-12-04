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

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, session, url_for

from config import settings
from src.logger import logger
from src.common import db
from src.common.auth import admin_required, login_required
from src.common.utils import spawn_background
from src.services import (addresses, alerts, catalog, fx, i18n, library, notifications, orders,
                           product_detail, reviews, translate, vision)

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
            'currency': fx.display_currency(),
            'fx_rate': fx.rate(fx.display_currency()),
            'fetched_at': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
            'subcategory': catalog.subcategory_for(detected),
            'subcategory_label': catalog.subcategory_label(catalog.subcategory_for(detected),
                                                           'zh' if session.get('lang') == 'zh' else 'en'),
            'image_kb': image_kb,
            'catalog': (catalog.catalog_status() or {}).get('mode', 'mock'),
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
    products = catalog.search(detected, limit=48)
    orders.remember(products)
    logger.info('关键词搜索 q=%s scenario=%s products=%d', query, detected['scenario'], len(products))

    filtered = _filter_products(products, request.args)
    per_page = 12
    total = len(filtered)
    pages = max(1, (total + per_page - 1) // per_page)
    try:
        page = int(request.args.get('page') or 1)
    except (TypeError, ValueError):
        page = 1
    page = min(max(1, page), pages)
    items = filtered[(page - 1) * per_page: page * per_page]

    filters = {
        'platform': (request.args.get('platform') or '').strip().lower(),
        'pmin': request.args.get('pmin') or '',
        'pmax': request.args.get('pmax') or '',
        'msold': request.args.get('msold') or '',
        'sort': request.args.get('sort') or '',
    }

    def page_url(n):
        params = {'q': query, 'page': n}
        params.update({k: v for k, v in filters.items() if v})
        return url_for('scan.search', **params)

    return _render(
        lang, 'scan/search.html',
        query=query, products=items, total=total, page=page, pages=pages,
        filters=filters, page_url=page_url,
    )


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
    library.save_scan(scan_id, (g.get('user') or {}).get('id'), mode, detected, products,
                      products[0]['image'] if products else '')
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
    form = {field: '' for field in orders.ADDRESS_FIELDS}
    if request.method == 'POST':
        for field in orders.ADDRESS_FIELDS:
            form[field] = (request.form.get(field) or '').strip()
    form['country'] = form['country'] or 'US'
    address = None

    # 登录用户的地址簿：GET 时用默认地址预填，POST 时可直接选已保存地址
    saved_addresses = addresses.list_for_user(user['id']) if user else []
    default_addr = addresses.default_for(user['id']) if user else None
    if request.method == 'GET' and default_addr:
        for field in orders.ADDRESS_FIELDS:
            form[field] = default_addr.get(field) or ''
        form['country'] = form['country'] or 'US'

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
            address_id = (request.form.get('address_id') or '').strip()
            saved_row = None
            if address_id and user:
                try:
                    saved_row = addresses.get(int(address_id), user['id'])
                except (TypeError, ValueError):
                    saved_row = None

            if saved_row:
                address = addresses.to_dict(saved_row)
                addr_error = None
            else:
                address, addr_error = orders.normalize_address(request.form)

            if addr_error:
                error = i18n.t(lang, 'addr_phone_bad' if addr_error == 'phone' else 'addr_required')
            else:
                if not saved_row and user and request.form.get('save_address') and address:
                    addresses.create(user['id'], address)
                order_no = orders.create_order(
                    product, email, user_id=(user or {}).get('id'), size_label=size_label,
                    price_usd=price_usd, ship_usd=ship_usd, total_usd=total_usd, address=address,
                    currency=fx.display_currency(), fx_rate=fx.rate(fx.display_currency()),
                )
                access = session.get('order_access') or []
                access.append(order_no)
                session['order_access'] = access[-20:]
                spawn_background(notifications.order_created, order_no)
                return redirect(url_for('scan.order', order_no=order_no))

    return _render(
        lang, 'scan/checkout.html',
        product=product, email=email, error=error,
        title=translate.localize(product, lang),
        platform=(product.get('platform_name_zh') if lang == 'zh' else product.get('platform_name')) or '',
        sizes=size_variants, selected_size=selected_size, size_label=size_label,
        price_usd=price_usd, ship_usd=ship_usd, total_usd=total_usd,
        form=form, address=address, countries=orders.COUNTRIES,
        saved_addresses=saved_addresses, default_addr=default_addr,
    )


@scan_bp.route('/order/<order_no>')
def order(order_no):
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang
    row, address, events = orders.get_order_with_extras(order_no)
    if not row:
        abort(404)

    user = g.get('user')
    verified = order_no in (session.get('order_access') or [])
    is_admin = bool(user and user.get('role') == 'admin')
    if not (verified or orders.order_owner(row, user) or is_admin):
        # 单号不像密码：没验证过就先去查订单
        return redirect(url_for('scan.order_lookup', next=order_no))

    next_actions = []
    if is_admin:
        next_actions = [
            {'status': status, 'label': i18n.t(lang, 'order_admin_btn',
                                               status=i18n.t(lang, 'status_' + status))}
            for status in orders.next_statuses(row['status'])
        ]

    return _render(
        lang, 'scan/order.html',
        order=row,
        address=address,
        address_lines=orders.address_lines(address),
        events=events,
        masked_email=orders.mask_email(row['email']),
        next_actions=next_actions,
        is_admin=is_admin,
    )


@scan_bp.route('/order/lookup', methods=['GET', 'POST'])
def order_lookup():
    """订单号 + 邮箱查询，避免拿到单号就能看别人订单"""
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang
    error = ''
    order_no = (request.values.get('order_no') or '').strip().upper()[:32]
    email = (request.values.get('email') or '').strip()

    if request.method == 'POST' and order_no and email:
        row = orders.get_order(order_no)
        if row and (row.get('email') or '').lower() == email.lower():
            access = session.get('order_access') or []
            if order_no not in access:
                access.append(order_no)
            session['order_access'] = access[-20:]
            return redirect(url_for('scan.order', order_no=order_no))
        error = i18n.t(lang, 'order_lookup_error')

    return _render(lang, 'scan/order_lookup.html', error=error, order_no=order_no, email=email)


@scan_bp.route('/order/<order_no>/status', methods=['POST'])
@admin_required
def order_status(order_no):
    """管理员推进订单状态：paid → sourcing → shipped → delivered"""
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    target = (request.form.get('status') or '').strip().lower()
    ok, err = orders.set_status(order_no, target)
    if ok:
        spawn_background(notifications.order_status_changed, order_no, target)
    if not ok:
        logger.warning('订单状态变更失败 order_no=%s target=%s err=%s', order_no, target, err)
    return redirect(url_for('scan.order', order_no=order_no, lang=lang))


@scan_bp.route('/favorite/<product_id>', methods=['POST'])
@login_required
def favorite(product_id):
    """收藏 / 取消收藏（详情页按钮 + 结果页心跳）"""
    product = orders.lookup(product_id)
    if not product:
        # 首页不再批量写库，这里从橱窗数据里兜底找到并记住
        product = catalog.find_product(product_id)
        if product:
            orders.remember([product])
    if not product:
        abort(404)
    added = library.toggle_favorite(g.user['id'], product_id, product)
    wants_json = (request.headers.get('X-Requested-With') == 'fetch'
                  or request.accept_mimetypes.best == 'application/json')
    if wants_json:
        return jsonify(ok=True, favorite=added)
    flash(i18n.t(session.get('lang'), 'favorite_add') if added
          else i18n.t(session.get('lang'), 'favorite_remove'), 'success')
    return redirect(request.referrer or url_for('home.index'))


# ============================================================
# 商品详情：简介 + 功能 + 价格历史
# ============================================================
@scan_bp.route('/product/<product_id>')
def product_detail_page(product_id):
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang

    product = orders.lookup(product_id)
    if not product:
        # 首页不再批量写库：从橱窗数据里兜底找到并记住
        product = catalog.find_product(product_id)
        if product:
            orders.remember([product])
    if not product:
        logger.info('详情页找不到商品 product_id=%s（session 过期？）', product_id)
        return redirect(url_for('home.index'))

    title = translate.localize(product, lang)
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
        size_guide=product_detail.size_guide(product),
        review_list=reviews.list_for_product(product_id),
        review_summary=reviews.summary(product_id),
        my_review=reviews.mine((g.get('user') or {}).get('id'), product_id),
        is_favorite=library.is_favorite((g.get('user') or {}).get('id'), product_id),
        price_usd=price_usd, ship_usd=ship_usd, total_usd=total_usd,
        desc_p1=i18n.t(lang, 'detail_desc_p1', title=title, platform=platform),
        desc_p2=i18n.t(lang, 'detail_desc_p2'),
        saved=i18n.t(lang, 'detail_saved',
                    amount=fx.format_amount(max(0, stats['high'] - stats['current']))),
        months=len(history),
    )


# ============================================================
# 价格提醒（P1）
# ============================================================
@scan_bp.route('/alerts', methods=['POST'])
def alert_create():
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    product_id = (request.form.get('product_id') or '').strip()
    email = (request.form.get('email') or '').strip()
    product = orders.lookup(product_id)
    if not product:
        abort(404)

    try:
        target = float(request.form.get('target_usd') or 0)
    except (TypeError, ValueError):
        target = 0

    if not orders.valid_email(email):
        flash(i18n.t(lang, 'alert_bad_email'), 'error')
        return redirect(url_for('scan.product_detail_page', product_id=product_id, lang=lang))
    if target <= 0:
        flash(i18n.t(lang, 'alert_bad_price'), 'error')
        return redirect(url_for('scan.product_detail_page', product_id=product_id, lang=lang))

    alert_id, created = alerts.create_or_update(
        email, product_id, target, snapshot=product,
        user_id=(g.get('user') or {}).get('id'),
    )
    ids = session.get('alert_ids') or []
    if alert_id not in ids:
        ids.append(alert_id)
    session['alert_ids'] = ids[-30:]

    flash(i18n.t(lang, 'alert_created'), 'success')
    return redirect(url_for('scan.product_detail_page', product_id=product_id, lang=lang))


@scan_bp.route('/alerts/<int:alert_id>/cancel', methods=['POST'])
def alert_cancel(alert_id):
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    email = (request.form.get('email') or '').strip()
    user = g.get('user')
    if not email and user:
        email = user.get('email') or ''

    ok = alerts.cancel(alert_id, email)
    if not ok and alert_id in (session.get('alert_ids') or []):
        # 匿名创建的人只有本机会话，允许按会话取消
        ok = alerts.cancel_by_id(alert_id)

    flash(i18n.t(lang, 'alert_cancelled') if ok else i18n.t(lang, 'alert_bad_email'),
          'success' if ok else 'error')
    return redirect(url_for('account.profile', tab='alerts', lang=lang))


# ============================================================
# 识图结果页（P1-8）：可分享、带筛选
# ============================================================
def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _filter_products(products, args):
    platform = (args.get('platform') or '').strip().lower()
    pmin, pmax = _num(args.get('pmin')), _num(args.get('pmax'))
    msold = _num(args.get('msold'))
    sort = (args.get('sort') or '').strip()

    rows = []
    for item in products:
        if platform and item.get('platform') != platform:
            continue
        total = float(item.get('total_usd') or 0)
        if pmin is not None and total < pmin:
            continue
        if pmax is not None and total > pmax:
            continue
        if msold is not None and float(item.get('sold') or 0) < msold:
            continue
        rows.append(item)

    if sort == 'price_asc':
        rows.sort(key=lambda x: float(x.get('total_usd') or 0))
    elif sort == 'price_desc':
        rows.sort(key=lambda x: float(x.get('total_usd') or 0), reverse=True)
    elif sort == 'sold_desc':
        rows.sort(key=lambda x: float(x.get('sold') or 0), reverse=True)
    elif sort == 'rating_desc':
        rows.sort(key=lambda x: float(x.get('rating') or 0), reverse=True)
    return rows


@scan_bp.route('/scan/<scan_id>')
def scan_result(scan_id):
    """只读结果页：任何人拿到链接都能看（不包含上传原图）"""
    lang = i18n.detect_lang(request.args.get('lang'), session.get('lang'), request.cookies.get('lang'))
    session['lang'] = lang
    record = library.get_scan(scan_id)
    if not record:
        abort(404)

    products = record['products'] or []
    orders.remember(products)
    filtered = _filter_products(products, request.args)

    return _render(
        lang, 'scan/result.html',
        record=record,
        detected=record['detected'],
        products=filtered,
        total_count=len(products),
        filters={
            'platform': (request.args.get('platform') or '').strip().lower(),
            'pmin': request.args.get('pmin') or '',
            'pmax': request.args.get('pmax') or '',
            'msold': request.args.get('msold') or '',
            'sort': request.args.get('sort') or '',
        },
        title=(record['detected'].get('title_zh') if lang == 'zh' else record['detected'].get('title_en'))
              or record['detected'].get('title_zh') or record['detected'].get('title_en') or 'Scan result',
        share_url=url_for('scan.scan_result', scan_id=scan_id, _external=True),
    )


@scan_bp.route('/feedback', methods=['POST'])
def feedback():
    """「不是同款」反馈，为以后同款聚类积累标注"""
    payload = request.get_json(silent=True) or request.form
    scan_id = (payload.get('scan_id') or '')[:32]
    product_id = (payload.get('product_id') or '')[:32]
    reason = (payload.get('reason') or 'not_same')[:32]
    user = g.get('user') or {}
    if not product_id:
        return jsonify(ok=False, error='missing_product'), 400
    try:
        db.insert(
            'INSERT INTO dg_feedback (scan_id, product_id, user_id, reason, created_at) '
            'VALUES (%s, %s, %s, %s, NOW())',
            (scan_id, product_id, user.get('id'), reason),
        )
    except Exception as exc:
        logger.warning('反馈写入失败: %s', exc)
        return jsonify(ok=False, error='db_error'), 500
    return jsonify(ok=True)


@scan_bp.route('/product/<product_id>/review', methods=['POST'])
@login_required
def product_review(product_id):
    """登录用户给商品打分（再次提交即修改）"""
    product = orders.lookup(product_id) or catalog.find_product(product_id)
    if not product:
        abort(404)
    try:
        rating = int(request.form.get('rating') or 5)
    except (TypeError, ValueError):
        rating = 5
    reviews.upsert(g.user['id'], product_id, rating, request.form.get('body') or '')
    flash(i18n.t(session.get('lang'), 'review_saved'), 'success')
    return redirect(url_for('scan.product_detail_page', product_id=product_id) + '#reviews')
