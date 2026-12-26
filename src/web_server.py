#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
SnapGlobal Web 服务器入口

只负责应用初始化与通用中间件；业务模块一律按 blueprint 开发，
在「注册业务模块」处逐个挂载，不要在入口里写业务逻辑。
"""

import os
from datetime import datetime, timezone
import secrets
import sys

# 添加项目根目录到系统路径（gunicorn 拉 src.web_server:app 时依赖它）
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import redis
from flask import Flask, jsonify, redirect, render_template, request, session, url_for

from src.common import auth, csrf, db
from src.common.utils import fmt_date, fmt_time
from src.logger import logger
from src.services import google_oauth, i18n, vision
from config import settings

# ============================================================
# Flask 应用
# ============================================================
app = Flask(__name__, static_folder='static', template_folder='templates')

# 🔴 必须设置 SECRET_KEY：不设时生成随机值，多 worker 之间不共享，重启即失效
_secret_key = os.environ.get('SECRET_KEY')
if not _secret_key:
    _secret_key = secrets.token_hex(32)
    logger.warning("⚠️ 未设置 SECRET_KEY 环境变量，已生成临时随机密钥（重启失效，多 worker 不共享）")
app.secret_key = _secret_key

# ============================================================
# Session：默认落文件（本地零依赖）；线上多 worker 用 SESSION_TYPE=redis
# ============================================================
from flask_session import Session  # noqa: E402

app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 86400 * 7  # 7 天过期
app.config['SESSION_KEY_PREFIX'] = 'snapglobal-session:'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY'] = True

if os.environ.get('SESSION_TYPE', 'filesystem').lower() == 'redis':
    app.config['SESSION_TYPE'] = 'redis'
    app.config['SESSION_REDIS'] = redis.Redis(
        host=os.environ.get('REDIS_HOST', '127.0.0.1'),
        port=int(os.environ.get('REDIS_PORT', '6379')),
        password=os.environ.get('REDIS_PASSWORD') or None,
        socket_timeout=2,
        socket_connect_timeout=2,
    )
    logger.info("Redis Session 已初始化")
else:
    session_dir = os.environ.get(
        'SESSION_FILE_DIR',
        os.path.join(os.path.dirname(__file__), '..', 'userdata', 'sessions')
    )
    os.makedirs(session_dir, exist_ok=True)
    app.config['SESSION_TYPE'] = 'filesystem'
    app.config['SESSION_FILE_DIR'] = session_dir
    logger.info("File Session 已初始化（本地模式）")
Session(app)

# 开发模式：模板和静态文件不缓存
if os.environ.get('FLASK_ENV') == 'development':
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

# 允许 /api/* 跨域（后续拍照识图接口会被移动端 / 小程序调用）
from flask_cors import CORS  # noqa: E402

CORS(app, resources={r"/api/*": {"origins": "*", "allow_headers": "*"}})

# ============================================================
# 模板全局：配置与格式化助手
# ============================================================
app.jinja_env.globals['settings'] = settings
app.jinja_env.filters['fmt_time'] = fmt_time
app.jinja_env.filters['fmt_date'] = fmt_date


@app.context_processor
def inject_ui_lang():
    """模板里统一用 t('key') 取文案，语言按 ?lang= → session → 默认（英文）"""
    requested = request.args.get('lang')
    if requested:
        session['lang'] = i18n.normalize(requested)
    lang = i18n.detect_lang(session.get('lang'), request.cookies.get('lang'))

    from src.services import fx

    def lang_url(code):
        """当前页面切到另一种语言：路径参数（如 product_id）+ 查询参数都要保留"""
        args = dict(request.view_args or {})
        args.update(request.args.to_dict())
        args['lang'] = code
        return url_for(request.endpoint or 'home.index', **args)

    def currency_url(code):
        args = dict(request.view_args or {})
        args.update(request.args.to_dict())
        args['currency'] = code
        return url_for(request.endpoint or 'home.index', **args)

    return {
        'ui_lang': lang,
        't': lambda key, **kwargs: i18n.t(lang, key, **kwargs),
        'languages': i18n.LANGUAGES,
        'lang_url': lang_url,
        'other_lang': 'zh' if lang == 'en' else 'en',
        'google_enabled': google_oauth.is_configured(),
        'currency': fx.display_currency(),
        'currency_symbol': fx.symbol(fx.display_currency()),
        'currency_rate': fx.rate(fx.display_currency()),
        'currency_decimals': fx.decimals(fx.display_currency()),
        'money_in': fx.money,
        'currencies': [(code, info['symbol'], info['name']) for code, info in fx.SUPPORTED.items()],
        'currency_url': currency_url,
        'money': fx.format_amount,
        'csrf_token': csrf.token,
        'csrf_field': lambda: __import__('markupsafe').Markup(
            '<input type="hidden" name="_csrf" value="%s">' % csrf.token()),
    }

# ============================================================
# 请求钩子
# ============================================================
@app.before_request
def _load_user():
    auth.load_current_user()


@app.before_request
def _csrf_protect():
    return csrf.check()


@app.teardown_request
def _close_db(exc):
    db.close_request_conn(exc)


# ============================================================
# 注册业务模块
# ============================================================
from src.home import home_bp  # noqa: E402
from src.account import account_bp  # noqa: E402
from src.scan import scan_bp  # noqa: E402
from src.legal import legal_bp  # noqa: E402
from src.admin import admin_bp  # noqa: E402
from src.account.google import google_bp  # noqa: E402

app.register_blueprint(home_bp)
app.register_blueprint(account_bp, url_prefix='/account')
@app.template_filter('utc_iso')
def utc_iso(value):
    """把数据库里的 UTC 时间渲染成 ISO8601，供前端按浏览器时区显示"""
    if not value:
        return ''
    if getattr(value, 'tzinfo', None) is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


app.register_blueprint(scan_bp)
app.register_blueprint(legal_bp)
app.register_blueprint(admin_bp, url_prefix='/admin')
app.register_blueprint(google_bp, url_prefix='/account')
logger.info('业务模块注册完成')

# ============================================================
# 基础路由
# ============================================================
@app.route('/api/health')
def health():
    """健康检查：restart.sh、deploy.sh 靠它判断服务是否真的起来了"""
    db_ok = True
    try:
        db.query_one('SELECT 1 AS ok')
    except Exception as exc:  # 数据库未初始化时也要能回答「服务在跑」
        db_ok = False
        logger.debug('health db check failed: %s', exc)
    conf = vision.load_settings()
    vision_mode = conf['provider'] if conf['api_key'] else 'mock'
    try:
        from src.services.sources import ali1688 as ali1688_source
        # 只暴露「接没接上」，不暴露接口名等内部配置
        ali1688_status = {'configured': ali1688_source.status()['configured']}
    except Exception:  # 配置读不出来也不能影响健康检查
        ali1688_status = {'configured': False}
    return jsonify(status='ok', service=settings.SITE_NAME_EN, db=db_ok, vision=vision_mode,
                   ali1688=ali1688_status)


@app.route('/currency/<code>')
def switch_currency(code):
    from src.services import fx
    fx.set_display_currency(code)
    target = request.args.get('next') or request.referrer or url_for('home.index')
    if not str(target).startswith('/') and not str(target).startswith(request.host_url):
        target = url_for('home.index')
    return redirect(target)


@app.after_request
def persist_lang(response):
    """HTML 不缓存（避免切语言后看到旧页面），并把语言写进 cookie 兜底"""
    if response.mimetype == 'text/html':
        response.headers['Cache-Control'] = 'no-store, max-age=0'
    lang = session.get('lang')
    if lang and request.cookies.get('lang') != lang:
        response.set_cookie('lang', lang, max_age=60 * 60 * 24 * 180, samesite='Lax')
    currency = session.get('currency')
    if currency and request.cookies.get('currency') != currency:
        response.set_cookie('currency', currency, max_age=60 * 60 * 24 * 180, samesite='Lax')
    return response


@app.after_request
def add_security_headers(response):
    """通用安全响应头"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Referrer-Policy'] = 'no-referrer-when-downgrade'
    if request.path.startswith('/static/') and response.status_code == 200:
        # 图片长缓存，css/js 短缓存（改样式后无需强刷太久）
        max_age = '604800' if request.path.startswith('/static/img/') else '600'
        response.headers['Cache-Control'] = 'public, max-age=' + max_age
    response.headers['Permissions-Policy'] = 'camera=(self), microphone=(), geolocation=()'
    if request.is_secure:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response


# ============================================================
# SEO：robots / sitemap
# ============================================================
@app.route('/robots.txt')
def robots_txt():
    from flask import Response
    body = ('User-agent: *\nAllow: /\n'
            'Disallow: /account/\nDisallow: /order/\nDisallow: /checkout/\n'
            'Sitemap: %s/sitemap.xml\n' % settings.BASE_URL.rstrip('/'))
    return Response(body, mimetype='text/plain')


@app.route('/sitemap.xml')
def sitemap_xml():
    from flask import Response
    base = settings.BASE_URL.rstrip('/')
    urls = [base + '/', base + '/scan', base + '/privacy', base + '/terms',
            base + '/shipping-returns', base + '/cookies']
    try:
        rows = db.query_all('SELECT id, updated_at FROM dg_products ORDER BY updated_at DESC LIMIT 500')
        for row in rows:
            urls.append('%s/product/%s' % (base, row['id']))
    except Exception:
        pass
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url in urls:
        parts.append('<url><loc>%s</loc></url>' % url)
    parts.append('</urlset>')
    return Response('\n'.join(parts), mimetype='application/xml')


# ============================================================
# 错误页
# ============================================================
@app.errorhandler(403)
def error_403(_e):
    return render_template('errors/403.html'), 403


@app.errorhandler(404)
def error_404(_e):
    return render_template('errors/404.html'), 404


@app.errorhandler(500)
def error_500(_e):
    logger.exception('服务器内部错误')
    return render_template('errors/500.html'), 500


class GzipMiddleware(object):
    """简单 gzip 中间件：文本响应 > 500 字节才压缩"""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        accept = (environ.get('HTTP_ACCEPT_ENCODING') or '').lower()
        if 'gzip' not in accept:
            return self.wsgi_app(environ, start_response)

        captured = {}

        def capture(status, headers, exc_info=None):
            captured['status'] = status
            captured['headers'] = headers
            return lambda chunk: None

        body = b''.join(self.wsgi_app(environ, capture))
        headers = list(captured.get('headers') or [])
        ctype = ''
        for key, value in headers:
            if key.lower() == 'content-type':
                ctype = value.lower()
        compressible = ctype.startswith('text/') or 'json' in ctype or 'xml' in ctype or 'javascript' in ctype
        if not compressible or len(body) < 500:
            start_response(captured['status'], headers)
            return [body]

        import gzip
        payload = gzip.compress(body, compresslevel=5)
        headers = [(k, v) for k, v in headers if k.lower() not in ('content-length', 'content-encoding')]
        headers.append(('Content-Encoding', 'gzip'))
        headers.append(('Content-Length', str(len(payload))))
        headers.append(('Vary', 'Accept-Encoding'))
        start_response(captured['status'], headers)
        return [payload]


app.wsgi_app = GzipMiddleware(app.wsgi_app)


def run_server(host='0.0.0.0', port=None):
    """
    启动 Web 服务器（本地开发用，生产走 gunicorn）

    @param {str} host - 主机地址
    @param {int} port - 端口号，默认取环境变量 PORT，再退回 8004
    """
    port = int(port or os.environ.get('PORT', '8004'))
    logger.info(f"启动 Web 服务器，监听 {host}:{port}")
    debug_mode = os.environ.get('FLASK_ENV') == 'development'
    app.run(host=host, port=port, debug=debug_mode, use_reloader=debug_mode)


if __name__ == "__main__":
    run_server()
