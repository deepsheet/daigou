# -*- coding: utf-8 -*-

"""
1688（阿里巴巴）数据源 —— 开放平台对接

取数方式（DG_ALI1688_MODE，或 config/settings.py 的 ALI1688_MODE）：

    auto     默认。fixture（DG_1688_FIXTURE）→ 开放平台 API（配了 appkey 才走）
    api      只走开放平台 API
    catalog  只读本地同步表 dg_1688_catalog（由 scripts/sync_1688.py 写入）
    fixture  只用录制的 fixture（联调用，不需要 Key）

生产推荐链路：

    scripts/sync_1688.py 定时同步 → dg_1688_catalog（只留已授权货源 + 价格锁定 + 图片转存）
    DG_ALI1688_MODE=catalog      → 前台只读本地表，不依赖 1688 实时可用性

为什么生产不在请求里直连 1688：
    1688 接口有 QPS 限制、平均响应几百毫秒，用户识图时等不起；
    而且供应商随时改价，前台价格会跳。同步 + 价格锁可以同时解决这两个问题。

签名（TOP 风格 param2）：
    sign = MD5(secret + k1v1k2v2…（key 按 ASCII 升序）+ secret).upper()
    网关：{host}/openapi/param2/1/{namespace}/{api}/{app_key}

⚠️ 接口名（namespace / search_api / detail_api）以你在开放平台
   「控制中心 → 应用详情 → 接口权限」里看到的为准，不同解决方案不一样，
   所以这里做成配置项，不写死在代码里。
"""

import hashlib
import importlib
import json
import os
import time

import requests

from config import settings
from src.logger import logger
from src.services import pricing
from src.services.sources.base import CatalogSource, SourceError

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_PATH = os.path.join(PROJECT_ROOT, 'config', 'ali1688config.py')

DEFAULT_SHIP_CNY = 25.0
DEFAULT_TIMEOUT = 8

# 授权标记：商品带上这些标记才允许上架
AUTH_TAG_VALUES = ('跨境专供', '跨境', '分销', '代销', 'crossborder', 'cross-border', 'distribution')
AUTH_LIST_KEYS = ('tags', 'tagList', 'labels', 'labelList', 'crossBorderTags')
AUTH_BOOL_KEYS = ('crossBorder', 'isCrossBorder', 'crossBorderSupply', 'distribution', 'isDistribution')

_config_cache = {'mtime': None, 'data': {}}


# ============================================================
# 配置
# ============================================================
def _load_config():
    """读取 config/ali1688config.py；文件改了自动重载（改 Key 不用重启）"""
    try:
        mtime = os.path.getmtime(CONFIG_PATH)
    except OSError:
        return {}
    if _config_cache['mtime'] != mtime:
        try:
            module = importlib.reload(importlib.import_module('config.ali1688config'))
            _config_cache['data'] = dict(getattr(module, 'ALI1688', None) or {})
            _config_cache['mtime'] = mtime
        except Exception as exc:
            logger.warning('读取 config/ali1688config.py 失败: %s', exc)
            return {}
    return dict(_config_cache['data'])


def load_config():
    """
    汇总最终生效的 1688 配置（环境变量 > config/ali1688config.py）。

    @returns {dict} app_key / app_secret / access_token / api_host / namespace /
                    search_api / detail_api / timeout / configured
    """
    conf = _load_config()

    def pick(env, key, default=''):
        return (os.environ.get(env) or conf.get(key) or default or '').strip()

    app_key = pick('DG_1688_APP_KEY', 'app_key')
    app_secret = pick('DG_1688_APP_SECRET', 'app_secret')
    try:
        timeout = int(os.environ.get('DG_1688_TIMEOUT') or conf.get('timeout') or DEFAULT_TIMEOUT)
    except (TypeError, ValueError):
        timeout = DEFAULT_TIMEOUT

    return {
        'app_key': app_key,
        'app_secret': app_secret,
        'access_token': pick('DG_1688_ACCESS_TOKEN', 'access_token'),
        'api_host': pick('DG_1688_API_HOST', 'api_host', 'https://gw.open.1688.com').rstrip('/'),
        'namespace': pick('DG_1688_NAMESPACE', 'namespace', 'com.alibaba.product'),
        'search_api': pick('DG_1688_SEARCH_API', 'search_api', 'alibaba.product.search'),
        'detail_api': pick('DG_1688_DETAIL_API', 'detail_api', 'alibaba.product.get'),
        'timeout': max(1, timeout),
        'configured': bool(app_key and app_secret),
    }


# ============================================================
# 签名与客户端
# ============================================================
def sign_params(app_secret, params):
    """
    param2 签名：secret + 按 key 升序拼接的 kv + secret，取 MD5 大写。

    @param {str} app_secret - 应用密钥
    @param {dict} params - 参与签名的参数（不含 sign）
    @returns {str} 32 位大写签名
    """
    keys = sorted(k for k in params if k != 'sign' and params[k] is not None and str(params[k]) != '')
    raw = str(app_secret or '') + ''.join('%s%s' % (k, params[k]) for k in keys) + str(app_secret or '')
    return hashlib.md5(raw.encode('utf-8')).hexdigest().upper()


class Ali1688Client(object):
    """开放平台 HTTP 客户端：只负责「拼 URL + 签名 + 解析错误」"""

    def __init__(self, app_key, app_secret, access_token='', api_host='https://gw.open.1688.com',
                 namespace='com.alibaba.product', search_api='alibaba.product.search',
                 detail_api='alibaba.product.get', timeout=DEFAULT_TIMEOUT, session=None):
        self.app_key = app_key
        self.app_secret = app_secret
        self.access_token = access_token or ''
        self.api_host = (api_host or '').rstrip('/')
        self.namespace = namespace
        self.search_api = search_api
        self.detail_api = detail_api
        self.timeout = timeout or DEFAULT_TIMEOUT
        self.session = session or requests

    @classmethod
    def from_config(cls, conf=None, session=None):
        conf = conf or load_config()
        if not conf.get('configured'):
            raise SourceError('1688 未配置 appkey/appsecret')
        return cls(
            app_key=conf['app_key'], app_secret=conf['app_secret'],
            access_token=conf.get('access_token') or '',
            api_host=conf.get('api_host') or 'https://gw.open.1688.com',
            namespace=conf.get('namespace') or 'com.alibaba.product',
            search_api=conf.get('search_api') or 'alibaba.product.search',
            detail_api=conf.get('detail_api') or 'alibaba.product.get',
            timeout=conf.get('timeout') or DEFAULT_TIMEOUT,
            session=session,
        )

    def url(self, api):
        return '%s/openapi/param2/1/%s/%s/%s' % (self.api_host, self.namespace, api, self.app_key)

    def sign(self, params):
        return sign_params(self.app_secret, params)

    @staticmethod
    def _extract_result(data):
        """拆掉 1688 的响应外壳，统一成业务数据"""
        if not isinstance(data, dict):
            raise SourceError('1688 返回不是 JSON 对象')
        err = data.get('error_response') or data.get('errorResponse')
        if err:
            code = err.get('code') or err.get('errorCode') or ''
            msg = err.get('msg') or err.get('message') or err.get('errorMessage') or ''
            raise SourceError('1688 接口错误 %s: %s' % (code, msg))
        if data.get('errorCode'):
            raise SourceError('1688 接口错误 %s: %s' % (data.get('errorCode'), data.get('errorMessage') or ''))
        if data.get('success') is False:
            raise SourceError('1688 接口返回失败: %s' % (data.get('message') or ''))
        return data.get('result') if 'result' in data else data

    @staticmethod
    def extract_items(result):
        """从 result 里取出商品列表（不同接口字段名不一样，这里做兼容）"""
        if result is None:
            return []
        if isinstance(result, list):
            return result
        if not isinstance(result, dict):
            return []
        for key in ('data', 'result', 'offerList', 'offers', 'productList', 'records', 'items'):
            value = result.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                for inner in ('data', 'result', 'offerList', 'offers', 'productList', 'records'):
                    if isinstance(value.get(inner), list):
                        return value[inner]
        return []

    def call(self, api, params):
        """
        调用一个接口。

        @param {str} api - 接口名，如 alibaba.product.search
        @param {dict} params - 业务参数
        @returns {dict} result 部分
        """
        query = dict(params or {})
        if self.access_token:
            query['access_token'] = self.access_token
        query['sign'] = self.sign(query)

        try:
            resp = self.session.get(self.url(api), params=query, timeout=self.timeout)
        except requests.RequestException as exc:
            raise SourceError('1688 请求失败: %s' % exc)

        if resp.status_code != 200:
            raise SourceError('1688 HTTP %s' % resp.status_code)
        try:
            data = resp.json()
        except ValueError:
            raise SourceError('1688 返回不是合法 JSON: %s' % (resp.text or '')[:160])

        return self._extract_result(data)

    def search(self, keyword, page=1, page_size=20):
        """
        关键词搜索商品。

        ⚠️ 参数名（keywords / beginPage / pageSize）随解决方案不同而异，
           报参数错误时按控制台文档在 extra 里改。
        """
        params = {
            'keywords': keyword,
            'beginPage': int(page),
            'pageSize': int(page_size),
        }
        return self.call(self.search_api, params)

    def detail(self, offer_id):
        params = {'offerId': str(offer_id)}
        return self.call(self.detail_api, params)


# ============================================================
# 数据源
# ============================================================
class Ali1688Source(CatalogSource):
    name = 'ali1688'
    label = 'Alibaba 1688'

    def __init__(self, fixture_path=None, client=None, mode=None):
        self.fixture_path = fixture_path or os.environ.get('DG_1688_FIXTURE') or ''
        self._client = client
        self._mode = (mode or os.environ.get('DG_ALI1688_MODE')
                      or getattr(settings, 'ALI1688_MODE', 'auto') or 'auto').strip().lower()

    # ---------- 对外接口 ----------
    def search_by_keyword(self, keyword, limit=20):
        payload = self._load_payload(keyword, limit)
        return self._map(payload, limit)

    def search_by_image(self, detected, image_path=None, limit=20):
        detected = detected or {}
        keywords = detected.get('keywords_zh') or [detected.get('category') or '']
        keyword = next((k for k in keywords if (k or '').strip()), '')
        return self.search_by_keyword(keyword, limit=limit)

    # ---------- 取数 ----------
    def _load_payload(self, keyword, limit):
        if self.fixture_path:
            if not os.path.exists(self.fixture_path):
                raise SourceError('1688 fixture 不存在: %s' % self.fixture_path)
            with open(self.fixture_path, 'r', encoding='utf-8') as fp:
                return json.load(fp)

        if self._mode == 'catalog':
            return self._from_catalog(keyword, limit)

        if self._mode == 'fixture':
            raise SourceError('1688 模式为 fixture，但没有配置 DG_1688_FIXTURE')

        client = self._client or self._build_client()
        if client is None:
            if self._mode == 'api':
                raise SourceError('1688 模式为 api，但没有配置 appkey/appsecret')
            raise SourceError('1688 数据源未配置（fixture / appkey / catalog）')

        started = time.time()
        try:
            result = client.search(keyword, page=1, page_size=limit)
        except SourceError:
            raise
        except Exception as exc:  # 网络/解析异常统一收敛
            raise SourceError('1688 搜索失败: %s' % exc)
        logger.info('1688 搜索完成 keyword=%s 耗时=%.0fms', keyword, (time.time() - started) * 1000)
        return {'result': {'data': Ali1688Client.extract_items(result)}}

    def _build_client(self):
        conf = load_config()
        if not conf.get('configured'):
            return None
        return Ali1688Client.from_config(conf)

    @staticmethod
    def _from_catalog(keyword, limit):
        from src.services import ali1688_sync  # 延迟导入，避免循环依赖
        rows = ali1688_sync.catalog_rows(keyword, limit=limit)
        # _mapped=True 表示这些已经是统一字段的快照，不用再映射一遍（否则价格锁会失效）
        return {'result': {'data': rows}, '_mapped': True}

    # ---------- 映射 ----------
    def _map(self, payload, limit):
        payload = payload or {}
        items = (payload.get('result') or {}).get('data') or []
        if payload.get('_mapped'):
            return items[:limit]
        rows = []
        for item in items[:limit]:
            rows.append(self._to_product(item))
        return rows

    def _to_product(self, item):
        offer_id = str(item.get('offerId') or item.get('offer_id') or item.get('id') or '')
        title = self._clean(item.get('subject') or item.get('title'), 200)

        cost_cny = _to_float(item.get('price'), 0.0)
        ship_cny = _to_float(item.get('shippingFee'), DEFAULT_SHIP_CNY)
        quote = pricing.quote(
            cost_cny, ship_cny,
            markup=getattr(settings, 'ALI1688_PRICE_MARKUP', None),
            handling_usd=getattr(settings, 'ALI1688_HANDLING_USD', None),
            min_margin_usd=getattr(settings, 'ALI1688_MIN_MARGIN_USD', None),
            charm=getattr(settings, 'ALI1688_CHARM_PRICING', True),
        )

        authorized, auth_source = _authorization(item)
        sale = item.get('saleInfo') or {}
        evaluation = item.get('evaluation') or {}
        image_remote = self._clean(item.get('imageUrl'), 255)

        return {
            'id': hashlib.sha1(('1688-%s' % offer_id).encode('utf-8')).hexdigest()[:12],
            'platform': '1688',
            'platform_name': '1688',
            'platform_name_zh': '1688',
            'title_zh': title,
            # 真实标题是中文，英文标题需要额外翻译；先原样回填，前端按语言兜底
            'title_en': title,
            'emoji': '📦',
            # 同步后 image 会被换成转存到本站的地址；直连模式先给源地址（仅限开发/联调）
            'image': image_remote,
            'image_remote': image_remote,
            # 成本与前台价分离：price_usd 是锁定的零售价，cost_cny 是采购价
            'price_cny': quote['cost_cny'],
            'cost_cny': quote['cost_cny'],
            'cost_usd': quote['cost_usd'],
            'ship_cny': quote['ship_cny'],
            'price_usd': quote['retail_usd'],
            'retail_usd': quote['retail_usd'],
            'ship_usd': quote['ship_usd'],
            'total_usd': round(quote['retail_usd'] + quote['ship_usd'], 2),
            'margin_usd': quote['margin_usd'],
            'seller_zh': self._clean(item.get('sellerNick'), 60),
            'seller_en': self._clean(item.get('sellerNick'), 60),
            'rating': _to_float(evaluation.get('starLevel'), 4.5),
            'sold': int(_to_float(sale.get('saleQuantity'), 0)),
            # 合规信息：只有 authorized 为 True 的货源才允许上架
            'authorized': authorized,
            'auth_source': auth_source,
            'supplier_offer_id': offer_id,
            'price_locked_at': '',
            'source_platform': '1688',
        }


# ============================================================
# 授权判定
# ============================================================
def _authorization(item):
    """
    判断一条 1688 商品是否带「可对外销售」的授权标记。

    @param {dict} item - 原始商品
    @returns {tuple} (True/False/None, 命中的字段名)；None 表示接口没给任何标记
    """
    if not isinstance(item, dict):
        return None, ''

    for key in AUTH_BOOL_KEYS:
        if key in item and isinstance(item[key], bool):
            return item[key], key

    tags = []
    for key in AUTH_LIST_KEYS:
        value = item.get(key)
        if isinstance(value, (list, tuple)):
            tags.extend(str(x) for x in value if x)
        elif isinstance(value, str) and value.strip():
            tags.append(value)

    text = ' '.join(tags).lower()
    if not text:
        return None, ''
    for marker in AUTH_TAG_VALUES:
        if marker.lower() in text:
            return True, marker
    # 有标签但都不是授权标记：只能算「未知」，不等于供应商明确拒绝
    return None, 'tags'


def _to_float(value, default):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def status():
    """给后台 / 健康检查用的对接状态"""
    conf = load_config()
    return {
        'configured': conf['configured'],
        'api_host': conf['api_host'],
        'namespace': conf['namespace'],
        'search_api': conf['search_api'],
        'detail_api': conf['detail_api'],
        'mode': (os.environ.get('DG_ALI1688_MODE')
                 or getattr(settings, 'ALI1688_MODE', 'auto') or 'auto'),
        'access_token': bool(conf['access_token']),
    }
