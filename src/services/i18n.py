# -*- coding: utf-8 -*-

"""
界面文案（第一期先覆盖拍照识货流程）。

站点主用户在美国，所以默认语言是英文（en），中文（zh）保留给国内调试。
后续要做多语言，把 STRINGS 拆成 locales/*.py 或接 gettext 即可，调用方不用改。
"""

import re

from src.services.locales import LANGUAGES, STRINGS_DE, STRINGS_ES, STRINGS_FR

DEFAULT_LANG = 'en'
SUPPORTED_LANGS = ('en', 'zh', 'es', 'fr', 'de')

STRINGS = {
    'en': {
        # ---- 首页（商城风）----
        'home_eyebrow': 'US shelves vs China factory prices',
        'home_h1': 'Same product.<br>Half the price.',
        'home_sub': 'We match what you see in US stores with the identical item on Taobao and Pinduoduo, '
                    'then show the landed cost in USD - shipping included.',
        'home_search_ph': 'Search a product - sneakers, tote bag, earbuds...',
        'home_search_btn': 'Search',
        'home_scan_cta': 'Or just scan a photo',
        'home_stat_1_v': '3', 'home_stat_1_l': 'marketplaces matched',
        'home_stat_2_v': '62%', 'home_stat_2_l': 'average saving',
        'home_stat_3_v': '7-14d', 'home_stat_3_l': 'China to US shipping',
        'home_rows_title': 'Live price gaps',
        'home_rows_sub': 'China landed price vs what you pay in a US store',
        'home_us_retail': 'US retail',
        'home_cn_landed': 'China landed',
        'home_save': 'Save {pct}%',
        'home_view': 'View deal',
        'home_why_title': 'Why is it cheaper?',
        'home_why_1_t': 'Factory direct',
        'home_why_1_d': 'Most of these listings ship straight from the factory that makes the branded version.',
        'home_why_2_t': 'No middleman markup',
        'home_why_2_d': 'You skip the importer, the distributor and the shelf space rent in a US mall.',
        'home_why_3_t': 'Landed price, not sticker price',
        'home_why_3_d': 'We add international shipping and convert to USD, so the number you see is the number you pay.',
        'home_cta_title': 'Snap it. Find it. Buy it.',
        'home_cta_sub': 'Take a photo of anything you want. We identify it in seconds and show the cheapest landed match.',
        'home_cta_btn': 'Start with a photo',
        'home_mock_note': 'Demo data for now - live marketplace feeds land next.',
        'err_403_msg': 'You do not have permission to view this page.',
        'err_404_msg': 'This page does not exist - it may have been moved or deleted.',
        'err_500_msg': 'Something went wrong on our side. It has been logged, please try again shortly.',
        'err_home': 'Back home',
        'flash_login_bad': 'Incorrect login name or password.',
        'flash_account_disabled': 'This account is disabled. Please contact support.',
        'flash_username': 'Login name must be 3-32 letters, digits or underscores.',
        'flash_nickname': 'Nickname must be 2-16 letters, digits, CJK, underscores or hyphens, no spaces.',
        'flash_pw_short': 'Password must be at least {n} characters.',
        'flash_pw_mismatch': 'The two passwords do not match.',
        'flash_username_taken': 'That login name is already taken.',
        'flash_nickname_taken': 'That nickname is already taken.',
        'flash_welcome_back': 'Welcome back, {name}!',
        'flash_welcome_join': 'Welcome to {site}, {name}!',
        'flash_logged_out': 'You have been logged out.',
        'flash_google_not_configured': 'Google sign-in is not configured yet.',
        'flash_google_cancelled': 'Google sign-in was cancelled.',
        'flash_google_state': 'Your sign-in session expired. Please click Google again.',
        'flash_google_expired': 'That sign-in link expired. Please click Google again.',
        'flash_google_no_code': 'Google did not return an authorization code. Please retry.',
        'flash_google_failed': 'Google sign-in failed. Please try again later.',
        'nav_scan': 'Scan to shop',
        'brand_sub': 'Scan & Shop China',
        'footer_line': 'SnapGlobal \u00b7 Scan it, buy it for less',
        'nav_home': 'Home',
        'nav_login': 'Log in',
        'nav_register': 'Sign up',
        'nav_logout': 'Log out',
        'nav_toggle': 'Toggle navigation',
        'theme_toggle': 'Switch light / dark theme',
        'login_title': 'Log in',
        'login_sub': 'Welcome back.',
        'login_username': 'Login name',
        'login_password': 'Password',
        'login_submit': 'Log in',
        'login_no_account': 'No account yet? Sign up',
        'register_title': 'Sign up',
        'register_sub': 'Create an account to keep your scan history and favorites.',
        'register_username_hint': '3-32 letters, digits or underscores. Used to log in.',
        'register_nickname': 'Nickname',
        'register_nickname_hint': '2-16 letters, CJK, digits, underscores or hyphens. No spaces.',
        'register_password_hint': 'At least {min} characters.',
        'register_password2': 'Confirm password',
        'register_submit': 'Create account',
        'register_has_account': 'Already have an account? Log in',
        'google_signin': 'Continue with Google',
        'google_or': 'or use your account',

        'page_title': 'Scan a product, find the cheapest match',
        'hero_title': 'Snap it. Find it for less.',
        'hero_sub': 'Take a photo of anything you want to buy. We identify it, '
                    "search China's biggest marketplaces, and show you the lowest prices "
                    'with an estimated landed cost in USD.',
        'hero_note': 'Demo data for now \u2014 prices and sellers are samples. '
                     'Live marketplace search is coming next.',

        'drop_title': 'Drop a photo here, or use your camera',
        'drop_hint': 'JPG / PNG / WEBP, up to {max_mb} MB. Photos are used once for recognition and not published.',
        'btn_camera': 'Take a photo',
        'btn_choose': 'Choose an image',
        'btn_retry': 'Try another photo',
        'btn_speak': '',

        'status_uploading': 'Uploading photo\u2026',
        'status_analyzing': 'Asking Qwen to identify the product\u2026',
        'status_searching': 'Comparing prices on Taobao and Pinduoduo\u2026',
        'status_done': 'Done',

        'detected': 'We think this is',
        'keywords': 'Search keywords',
        'results_title': 'Cheapest matches',
        'results_sub': 'Sorted by estimated landed cost (item + shipping).',
        'results_count': '{count} matches',

        'badge_cheapest': 'Cheapest',
        'label_item': 'Item',
        'label_shipping': 'Shipping',
        'label_total': 'Est. total',
        'label_rating': 'rating',
        'label_sold': 'sold',
        'btn_view': 'View on {platform}',
        'badge_mock_product': 'Demo data',

        'note_fx': 'Exchange rate {rate} CNY per USD (fixed for demo).',
        'note_duty': 'Duties and taxes are not included; US import charges may apply at delivery.',
        'note_mock_vision': 'Recognition ran in demo mode because no vision API key is configured.',
        'note_vision_fallback': 'The recognition service is unavailable right now \u2014 showing demo results instead.',

        'error_title': 'Something went wrong',
        'error_generic': 'We could not process that photo. Please try another one.',
        'error_type': 'Please upload a JPG, PNG or WEBP image.',
        'error_size': 'That image is too large (max {max_mb} MB).',
        'error_rate': 'Too many scans in a short time. Please wait a few minutes.',
        'error_network': 'Network error. Check your connection and try again.',

        'lang_switch': '\u4e2d\u6587',
        'lang_switch_href_note': '',
    },
    'zh': {
        # ---- 首页（商城风）----
        'home_eyebrow': '美国货架 vs 中国出厂价',
        'home_h1': '一样的东西，<br>一半的价钱。',
        'home_sub': '我们把美国商场里看到的商品，对应到淘宝和拼多多上的同款，'
                    '换算成含运费的美元到手价给你看。',
        'home_search_ph': '搜索商品：小白鞋、托特包、蓝牙耳机……',
        'home_search_btn': '搜索',
        'home_scan_cta': '或者直接拍张照',
        'home_stat_1_v': '3', 'home_stat_1_l': '个平台比价',
        'home_stat_2_v': '62%', 'home_stat_2_l': '平均省下',
        'home_stat_3_v': '7-14天', 'home_stat_3_l': '中国直邮美国',
        'home_rows_title': '实时价差',
        'home_rows_sub': '中国到手价 vs 美国商场价',
        'home_us_retail': '美国零售价',
        'home_cn_landed': '中国到手价',
        'home_save': '省 {pct}%',
        'home_view': '查看货源',
        'home_why_title': '为什么能便宜？',
        'home_why_1_t': '工厂直发',
        'home_why_1_d': '这些商品大多来自给大牌代工的同一批工厂，只是没有那层品牌溢价。',
        'home_why_2_t': '没有中间商加价',
        'home_why_2_d': '跳过进口商、分销商，以及美国商场的货架租金。',
        'home_why_3_t': '到手价，不是标价',
        'home_why_3_d': '运费已经算进去、汇率已经换好，你看到的数字就是你要付的钱。',
        'home_cta_title': '拍下来，找到它，买回去。',
        'home_cta_sub': '对着想买的东西拍一张，几秒钟识别出商品，给你最便宜的到手价。',
        'home_cta_btn': '从一张照片开始',
        'home_mock_note': '当前为演示数据，真实平台接口下一步接入。',
        'err_403_msg': '你没有权限访问这个页面。',
        'err_404_msg': '这个页面不存在，可能已经被移动或删除。',
        'err_500_msg': '服务器出了点问题，已经记进日志了，稍后再试。',
        'err_home': '回首页',
        'flash_login_bad': '登录名或密码不正确',
        'flash_account_disabled': '该账号已被禁用，请联系管理员',
        'flash_username': '登录名需为 3-32 位字母、数字或下划线',
        'flash_nickname': '昵称需为 2-16 位中英文、数字、下划线或连字符，不能含空格',
        'flash_pw_short': '密码至少 {n} 位',
        'flash_pw_mismatch': '两次输入的密码不一致',
        'flash_username_taken': '登录名已被占用',
        'flash_nickname_taken': '昵称已被占用',
        'flash_welcome_back': '欢迎回来，{name}',
        'flash_welcome_join': '欢迎加入 {site}，{name}！',
        'flash_logged_out': '已退出登录',
        'flash_google_not_configured': 'Google 登录还没有配置',
        'flash_google_cancelled': '已取消 Google 登录',
        'flash_google_state': '登录状态已过期，请重新点击 Google 登录',
        'flash_google_expired': '登录链接已过期，请重新点击 Google 登录',
        'flash_google_no_code': 'Google 没有返回授权码，请重试',
        'flash_google_failed': 'Google 登录失败，请稍后再试',
        'nav_scan': '拍照识货',
        'brand_sub': '拍照跨境代购',
        'footer_line': 'SnapGlobal 拍照跨境代购 · 拍一张照片，找到中国的同款好价',
        'nav_home': '首页',
        'nav_login': '登录',
        'nav_register': '注册',
        'nav_logout': '退出',
        'nav_toggle': '展开导航',
        'theme_toggle': '切换亮色 / 暗色主题',
        'login_title': '登录',
        'login_sub': '欢迎回来。',
        'login_username': '登录名',
        'login_password': '密码',
        'login_submit': '登录',
        'login_no_account': '还没有账号？去注册',
        'register_title': '注册',
        'register_sub': '注册后可以保存识图记录与收藏的商品。',
        'register_username_hint': '3-32 位字母、数字或下划线，登录时使用。',
        'register_nickname': '昵称',
        'register_nickname_hint': '2-16 位中英文、数字、下划线或连字符，不能含空格。',
        'register_password_hint': '至少 {min} 位。',
        'register_password2': '确认密码',
        'register_submit': '注册',
        'register_has_account': '已有账号？去登录',
        'google_signin': '使用 Google 登录',
        'google_or': '或用账号登录',

        'page_title': '拍一张照片，找到最便宜的同款',
        'hero_title': '拍下来，买得更便宜',
        'hero_sub': '对着想买的东西拍一张照片，我们识别它、在淘宝和拼多多上找同款，'
                    '按「商品价 + 运费」给你排好美元到手价。',
        'hero_note': '当前为演示数据（商品与价格是样例），真实平台检索下一步接入。',

        'drop_title': '把照片拖进来，或者直接拍照',
        'drop_hint': '支持 JPG / PNG / WEBP，单张不超过 {max_mb} MB。图片只用于识别，不会公开。',
        'btn_camera': '拍照',
        'btn_choose': '选择图片',
        'btn_retry': '换一张',
        'btn_speak': '',

        'status_uploading': '正在上传照片…',
        'status_analyzing': '正在让千问识别商品…',
        'status_searching': '正在对比淘宝和拼多多的价格…',
        'status_done': '完成',

        'detected': '识别结果',
        'keywords': '搜索关键词',
        'results_title': '最便宜的同款',
        'results_sub': '按预估到手价（商品价 + 运费）从低到高排序。',
        'results_count': '共 {count} 个结果',

        'badge_cheapest': '最便宜',
        'label_item': '商品',
        'label_shipping': '运费',
        'label_total': '预估到手',
        'label_rating': '评分',
        'label_sold': '已售',
        'btn_view': '去{platform}看看',
        'badge_mock_product': '演示数据',

        'note_fx': '汇率按 1 美元 = {rate} 人民币（演示用固定值）。',
        'note_duty': '不含关税与税费，美国进口可能另有费用。',
        'note_mock_vision': '当前未配置视觉模型 API Key，识图走的是演示模式。',
        'note_vision_fallback': '识图服务暂时不可用，先展示演示结果。',

        'error_title': '出了点问题',
        'error_generic': '这张图暂时处理不了，换一张试试。',
        'error_type': '请上传 JPG、PNG 或 WEBP 图片。',
        'error_size': '图片太大了（最多 {max_mb} MB）。',
        'error_rate': '短时间内扫得太频繁，请过几分钟再试。',
        'error_network': '网络异常，检查网络后重试。',

        'lang_switch': '语言',
        'lang_switch_href_note': '',
    },
}

# 新增语种直接合并进来，调用方仍然只用 i18n.t(lang, key)
STRINGS.update({'es': STRINGS_ES, 'fr': STRINGS_FR, 'de': STRINGS_DE})

ZH_PREFIXES = ('zh',)


def normalize(value):
    """把 zh-CN / en-US / ES / fr-CA 之类的值收敛成支持的语言代码"""
    code = re.sub(r'[^a-zA-Z-]', '', (value or '')).lower()
    if not code:
        return DEFAULT_LANG
    base = code.split('-')[0]
    return base if base in SUPPORTED_LANGS else DEFAULT_LANG


def language_label(code):
    """语言切换菜单里显示的名字（母语名）"""
    for key, label in LANGUAGES:
        if key == code:
            return label
    return (code or DEFAULT_LANG).upper()


def detect_lang(*hints):
    """按传入的候选值（Accept-Language、请求参数、session）依次判断"""
    for hint in hints:
        if hint:
            return normalize(hint)
    return DEFAULT_LANG


def t(lang, key, **kwargs):
    """取文案：当前语言缺失时回退英文，再回退 key 本身"""
    lang = normalize(lang or DEFAULT_LANG)
    value = STRINGS.get(lang, {}).get(key)
    if value is None:
        value = STRINGS[DEFAULT_LANG].get(key, key)
    if kwargs:
        try:
            return value.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return value
    return value


# ============================================================
# 站内结账 / 订单（第一期：演示支付，不跳淘宝拼多多）
# ============================================================
CHECKOUT_STRINGS = {
    'en': {
        'pay_now': 'Pay now',
        'checkout_title': 'Checkout',
        'checkout_sub': 'Review your order and pay in one step. We source it for you.',
        'checkout_source': 'Sourced from',
        'checkout_email': 'Email for the receipt',
        'checkout_email_hint': 'Only used to record this order.',
        'checkout_item': 'Item',
        'checkout_shipping': 'Shipping',
        'checkout_total': 'Total',
        'checkout_btn': 'Pay {total}',
        'checkout_demo_note': 'Demo checkout: no real payment is taken and no external store page opens.',
        'checkout_bad_email': 'Please enter a valid email address.',
        'checkout_back': 'Back to deals',
        'order_title': 'Payment complete',
        'order_sub': 'Order recorded for {email}.',
        'order_no': 'Order number',
        'order_amount': 'Amount paid',
        'order_status': 'Status',
        'order_paid': 'Paid (demo)',
        'order_back': 'Back home',
    },
    'zh': {
        'pay_now': '点击付款',
        'checkout_title': '确认付款',
        'checkout_sub': '核对订单并付款，剩下的交给我们。',
        'checkout_source': '货源',
        'checkout_email': '接收凭证的邮箱',
        'checkout_email_hint': '仅用于记录这笔订单。',
        'checkout_item': '商品',
        'checkout_shipping': '运费',
        'checkout_total': '合计',
        'checkout_btn': '支付 {total}',
        'checkout_demo_note': '演示环境：不会发生真实扣款，也不会跳转到外部商城页面。',
        'checkout_bad_email': '请输入有效的邮箱地址。',
        'checkout_back': '返回商品',
        'order_title': '付款成功',
        'order_sub': '订单已记录，凭证关联邮箱 {email}。',
        'order_no': '订单号',
        'order_amount': '支付金额',
        'order_status': '状态',
        'order_paid': '已支付（演示）',
        'order_back': '回到首页',
    },
    'es': {
        'pay_now': 'Pagar ahora',
        'checkout_title': 'Pago',
        'checkout_sub': 'Revisa tu pedido y paga en un paso. Nosotros lo gestionamos.',
        'checkout_source': 'Procedencia',
        'checkout_email': 'Email para el recibo',
        'checkout_email_hint': 'Solo se usa para registrar este pedido.',
        'checkout_item': 'Artículo',
        'checkout_shipping': 'Envío',
        'checkout_total': 'Total',
        'checkout_btn': 'Pagar {total}',
        'checkout_demo_note': 'Pago de demostración: no se cobra de verdad ni se abre ninguna tienda externa.',
        'checkout_bad_email': 'Introduce un email válido.',
        'checkout_back': 'Volver a las ofertas',
        'order_title': 'Pago completado',
        'order_sub': 'Pedido registrado para {email}.',
        'order_no': 'Número de pedido',
        'order_amount': 'Importe pagado',
        'order_status': 'Estado',
        'order_paid': 'Pagado (demo)',
        'order_back': 'Volver al inicio',
    },
    'fr': {
        'pay_now': 'Payer maintenant',
        'checkout_title': 'Paiement',
        'checkout_sub': 'Vérifiez la commande et payez en une étape. Nous nous occupons du reste.',
        'checkout_source': 'Provenance',
        'checkout_email': 'E-mail pour le reçu',
        'checkout_email_hint': 'Utilisé uniquement pour enregistrer cette commande.',
        'checkout_item': 'Article',
        'checkout_shipping': 'Livraison',
        'checkout_total': 'Total',
        'checkout_btn': 'Payer {total}',
        'checkout_demo_note': 'Paiement de démonstration : aucun débit réel, aucune boutique externe ne s’ouvre.',
        'checkout_bad_email': 'Veuillez saisir une adresse e-mail valide.',
        'checkout_back': 'Retour aux offres',
        'order_title': 'Paiement effectué',
        'order_sub': 'Commande enregistrée pour {email}.',
        'order_no': 'Numéro de commande',
        'order_amount': 'Montant payé',
        'order_status': 'Statut',
        'order_paid': 'Payé (démo)',
        'order_back': 'Retour à l’accueil',
    },
    'de': {
        'pay_now': 'Jetzt bezahlen',
        'checkout_title': 'Kasse',
        'checkout_sub': 'Bestellung prüfen und in einem Schritt bezahlen. Wir kümmern uns um den Rest.',
        'checkout_source': 'Herkunft',
        'checkout_email': 'E-Mail für die Bestätigung',
        'checkout_email_hint': 'Wird nur für diese Bestellung verwendet.',
        'checkout_item': 'Artikel',
        'checkout_shipping': 'Versand',
        'checkout_total': 'Gesamt',
        'checkout_btn': '{total} bezahlen',
        'checkout_demo_note': 'Demo-Kasse: keine echte Zahlung, keine externe Shop-Seite wird geöffnet.',
        'checkout_bad_email': 'Bitte eine gültige E-Mail-Adresse eingeben.',
        'checkout_back': 'Zurück zu den Angeboten',
        'order_title': 'Zahlung abgeschlossen',
        'order_sub': 'Bestellung für {email} erfasst.',
        'order_no': 'Bestellnummer',
        'order_amount': 'Bezahlter Betrag',
        'order_status': 'Status',
        'order_paid': 'Bezahlt (Demo)',
        'order_back': 'Zur Startseite',
    },
}

for _code, _extra in CHECKOUT_STRINGS.items():
    STRINGS.setdefault(_code, {}).update(_extra)


# ============================================================
# 商品详情页
# ============================================================
DETAIL_STRINGS = {
    'en': {
        'detail_back': 'Back',
        'detail_about': 'About this item',
        'detail_features': 'What you get',
        'detail_history': 'Price history',
        'detail_history_sub': 'Last {months} months · USD, shipping included',
        'detail_current': 'Now',
        'detail_low': 'Lowest',
        'detail_high': 'Highest',
        'detail_avg': 'Average',
        'detail_saved': 'You are paying {amount} less than the peak price',
        'detail_source': 'Source',
        'detail_desc_p1': '{title} — sourced from {platform} and matched against US retail listings.',
        'detail_desc_p2': 'The price shown already includes international shipping, so you can compare it fairly with what you would pay at home. Duties and local taxes are not included.',
        'detail_feat_ship': 'Ships in about {days} days from China',
        'detail_feat_seller': 'Sold by {seller} · {rating}★',
        'detail_feat_sold': '{sold} units sold',
        'detail_feat_guarantee': 'Landed price shown up front, no surprise shipping fees',
    },
    'zh': {
        'detail_back': '返回',
        'detail_about': '商品简介',
        'detail_features': '功能介绍',
        'detail_history': '价格历史',
        'detail_history_sub': '最近 {months} 个月 · 美元，含运费',
        'detail_current': '当前',
        'detail_low': '最低',
        'detail_high': '最高',
        'detail_avg': '均价',
        'detail_saved': '比最高价少付 {amount}',
        'detail_source': '货源',
        'detail_desc_p1': '{title} —— 货源来自{platform}，并对标美国零售同款。',
        'detail_desc_p2': '页面上的价格已经包含国际运费，可以直接和美国本地售价比较；关税与当地税费不包含在内。',
        'detail_feat_ship': '中国发货，约 {days} 天送达',
        'detail_feat_seller': '卖家 {seller} · {rating}★',
        'detail_feat_sold': '已售 {sold} 件',
        'detail_feat_guarantee': '到手价一次说清，没有隐藏运费',
    },
    'es': {
        'detail_back': 'Volver',
        'detail_about': 'Sobre este artículo',
        'detail_features': 'Qué incluye',
        'detail_history': 'Historial de precios',
        'detail_history_sub': 'Últimos {months} meses · USD, envío incluido',
        'detail_current': 'Ahora',
        'detail_low': 'Mínimo',
        'detail_high': 'Máximo',
        'detail_avg': 'Media',
        'detail_saved': 'Pagas {amount} menos que el precio máximo',
        'detail_source': 'Procedencia',
        'detail_desc_p1': '{title}: procedente de {platform} y comparado con los precios de EE. UU.',
        'detail_desc_p2': 'El precio mostrado ya incluye el envío internacional, para que puedas compararlo con lo que pagarías en tu país. Aranceles e impuestos locales no incluidos.',
        'detail_feat_ship': 'Se envía en unos {days} días desde China',
        'detail_feat_seller': 'Vendido por {seller} · {rating}★',
        'detail_feat_sold': '{sold} unidades vendidas',
        'detail_feat_guarantee': 'Precio final claro, sin sorpresas de envío',
    },
    'fr': {
        'detail_back': 'Retour',
        'detail_about': 'À propos de cet article',
        'detail_features': 'Ce que vous obtenez',
        'detail_history': 'Historique des prix',
        'detail_history_sub': '{months} derniers mois · USD, livraison incluse',
        'detail_current': 'Maintenant',
        'detail_low': 'Plus bas',
        'detail_high': 'Plus haut',
        'detail_avg': 'Moyenne',
        'detail_saved': 'Vous payez {amount} de moins que le prix le plus haut',
        'detail_source': 'Provenance',
        'detail_desc_p1': '{title} — sourcé sur {platform} et comparé aux prix pratiqués aux États-Unis.',
        'detail_desc_p2': 'Le prix affiché inclut déjà la livraison internationale, pour une comparaison honnête avec ce que vous payeriez chez vous. Droits et taxes locales non inclus.',
        'detail_feat_ship': 'Expédié sous {days} jours environ depuis la Chine',
        'detail_feat_seller': 'Vendu par {seller} · {rating}★',
        'detail_feat_sold': '{sold} exemplaires vendus',
        'detail_feat_guarantee': 'Prix final annoncé clairement, sans frais de livraison cachés',
    },
    'de': {
        'detail_back': 'Zurück',
        'detail_about': 'Über diesen Artikel',
        'detail_features': 'Das bekommst du',
        'detail_history': 'Preisverlauf',
        'detail_history_sub': 'Letzte {months} Monate · USD, inkl. Versand',
        'detail_current': 'Jetzt',
        'detail_low': 'Tiefst',
        'detail_high': 'Höchst',
        'detail_avg': 'Durchschnitt',
        'detail_saved': 'Du zahlst {amount} weniger als zum Höchstpreis',
        'detail_source': 'Herkunft',
        'detail_desc_p1': '{title} — bezogen über {platform} und mit US-Preisen abgeglichen.',
        'detail_desc_p2': 'Der angezeigte Preis enthält bereits den internationalen Versand, damit du ihn fair mit dem Preis zu Hause vergleichen kannst. Zölle und lokale Steuern sind nicht enthalten.',
        'detail_feat_ship': 'Versand aus China in ca. {days} Tagen',
        'detail_feat_seller': 'Verkauft von {seller} · {rating}★',
        'detail_feat_sold': '{sold} Stück verkauft',
        'detail_feat_guarantee': 'Endpreis klar ausgewiesen, keine versteckten Versandkosten',
    },
}

for _code, _extra in DETAIL_STRINGS.items():
    STRINGS.setdefault(_code, {}).update(_extra)


HOME_HINT = {
    'en': {'home_detail': 'View details →'},
    'zh': {'home_detail': '查看详情 →'},
    'es': {'home_detail': 'Ver detalles →'},
    'fr': {'home_detail': 'Voir le détail →'},
    'de': {'home_detail': 'Details ansehen →'},
}
for _code, _extra in HOME_HINT.items():
    STRINGS.setdefault(_code, {}).update(_extra)


SIZE_STRINGS = {
    'en': {'detail_size': 'Size', 'detail_size_note': 'Price varies by size'},
    'zh': {'detail_size': '尺码', 'detail_size_note': '不同码数价格不同'},
    'es': {'detail_size': 'Talla', 'detail_size_note': 'El precio varía según la talla'},
    'fr': {'detail_size': 'Taille', 'detail_size_note': 'Le prix varie selon la taille'},
    'de': {'detail_size': 'Größe', 'detail_size_note': 'Preis je nach Größe unterschiedlich'},
}
for _code, _extra in SIZE_STRINGS.items():
    STRINGS.setdefault(_code, {}).update(_extra)
