# -*- coding: utf-8 -*-

"""
视觉识图服务：把用户拍的照片变成「品类 + 属性 + 中英文关键词 + 标题」。

支持任何 OpenAI 兼容的视觉模型（通过 provider 预置 + base_url/model 覆盖）：
- dashscope：阿里云百炼 / 千问（qwen-vl-max、qwen-vl-plus、qwen3-vl-plus）
- zhipu    ：智谱 GLM-4V（glm-4v-flash 目前官方免费）
- openai   ：OpenAI GPT-4o 系列
- custom   ：任何自建 OpenAI 兼容服务（Ollama、vLLM、SiliconFlow 等）

没有 Key 时自动走 MockVision（页面标注 Demo），模型报错也会降级，不会把用户卡死。
配置改动无需重启服务：按文件修改时间自动重新加载 config/llmconfig.py。
"""

import base64
import hashlib
import importlib
import json
import os
import re

import requests

from src.logger import logger

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LLM_CONFIG_PATH = os.path.join(PROJECT_ROOT, 'config', 'llmconfig.py')

DEFAULT_TIMEOUT = 60

# 预置：只写 base_url / 默认模型，api_key 一律由使用者提供
PROVIDER_PRESETS = {
    'dashscope': {
        'label': 'Qwen VL',
        'base_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'model': 'qwen-vl-max',
    },
    'zhipu': {
        'label': 'GLM-4V',
        'base_url': 'https://open.bigmodel.cn/api/paas/v4',
        'model': 'glm-4v-flash',
    },
    'openai': {
        'label': 'OpenAI Vision',
        'base_url': 'https://api.openai.com/v1',
        'model': 'gpt-4o-mini',
    },
    'custom': {
        'label': 'Vision',
        'base_url': '',
        'model': '',
    },
}

PROMPT = """You are a product recognition engine for a cross-border shopping assistant.
Look at the photo and identify the single most prominent product the user wants to buy.

Return ONLY a JSON object, no markdown, no explanation:
{
  "category": "short English category, e.g. sneakers / tote bag / wireless earbuds",
  "brand": "brand if clearly readable, else empty string",
  "color": "main color in English, e.g. white",
  "material": "e.g. canvas / leather / plastic",
  "title_en": "a natural English product title, 4-10 words, no marketing fluff",
  "title_zh": "自然的简体中文商品标题，4-12 个字，像淘宝标题那样，不要营销词",
  "keywords_zh": ["3-6 Chinese search keywords, from generic to specific"],
  "keywords_en": ["3-6 English search keywords, from generic to specific"],
  "confidence": 0.0
}
confidence must be a number between 0 and 1 reflecting how sure you are about the category.
Chinese keywords must be real search terms a Chinese shopper would type on Taobao/Pinduoduo."""

# ============================================================
# 本地样例：没有 API Key 时按图片哈希挑一个，用于把端到端流程跑通
# ============================================================
MOCK_SCENARIOS = [
    {
        'scenario': 'sneakers',
        'category': 'sneakers',
        'brand': '',
        'color': 'white',
        'material': 'canvas',
        'title_en': 'White Low-Top Canvas Sneakers',
        'title_zh': '白色低帮帆布小白鞋',
        'keywords_zh': ['小白鞋', '帆布鞋', '低帮板鞋', '百搭运动鞋'],
        'keywords_en': ['white sneakers', 'canvas shoes', 'low-top sneakers'],
        'confidence': 0.86,
    },
    {
        'scenario': 'tote',
        'category': 'tote bag',
        'brand': '',
        'color': 'beige',
        'material': 'canvas',
        'title_en': 'Beige Canvas Tote Bag with Zip',
        'title_zh': '米色帆布拉链托特包',
        'keywords_zh': ['帆布包', '托特包', '大容量手提袋', '通勤包'],
        'keywords_en': ['canvas tote bag', 'shopper bag', 'large handbag'],
        'confidence': 0.81,
    },
    {
        'scenario': 'earbuds',
        'category': 'wireless earbuds',
        'brand': '',
        'color': 'white',
        'material': 'plastic',
        'title_en': 'White Wireless Earbuds with Charging Case',
        'title_zh': '白色无线蓝牙耳机带充电仓',
        'keywords_zh': ['蓝牙耳机', '无线耳机', '入耳式耳机', '半入耳耳机'],
        'keywords_en': ['wireless earbuds', 'bluetooth earphones', 'tws earbuds'],
        'confidence': 0.78,
    },
]

SCENARIO_MAP = {item['scenario']: item for item in MOCK_SCENARIOS}

# llmconfig.py 的读取缓存：文件改了自动重新加载，改 Key 不用重启服务
_config_cache = {'mtime': None, 'data': {}}


def _load_llm_config():
    """读取 config/llmconfig.py（不存在时返回空 dict，允许全新克隆直接跑）"""
    try:
        mtime = os.path.getmtime(LLM_CONFIG_PATH)
    except OSError:
        return {}
    if _config_cache['mtime'] != mtime:
        try:
            module = importlib.import_module('config.llmconfig')
            module = importlib.reload(module)
            models = getattr(module, 'LLM_MODELS', None) or {}
            current = getattr(module, 'CURRENT_MODEL', 'vision')
            _config_cache['data'] = models.get(current) or {}
            _config_cache['mtime'] = mtime
        except Exception as exc:
            logger.warning('读取 config/llmconfig.py 失败: %s', exc)
            return {}
    return dict(_config_cache['data'])


def load_settings():
    """
    汇总最终生效的视觉模型配置（环境变量 > config/llmconfig.py）。

    @returns {dict} provider / base_url / model / api_key / timeout / label
    """
    conf = _load_llm_config()
    provider = (os.environ.get('DG_VISION_PROVIDER') or conf.get('provider') or 'dashscope').strip().lower()
    if provider not in PROVIDER_PRESETS:
        provider = 'custom'
    preset = PROVIDER_PRESETS[provider]

    api_key = (os.environ.get('DG_VISION_API_KEY') or conf.get('api_key') or '').strip()
    if not api_key:
        # 兼容老配置名
        api_key = (os.environ.get('DASHSCOPE_API_KEY') or os.environ.get('ZHIPU_API_KEY') or '').strip()

    base_url = (os.environ.get('DG_VISION_BASE_URL') or conf.get('base_url') or preset['base_url'] or '').strip()
    model = (os.environ.get('DG_VISION_MODEL') or conf.get('model') or preset['model'] or '').strip()

    return {
        'provider': provider,
        'label': preset['label'],
        'api_key': api_key,
        'base_url': base_url,
        'model': model,
        'timeout': int(conf.get('timeout') or DEFAULT_TIMEOUT),
    }


def _normalize(data, source):
    """把模型输出/样例整理成固定结构，缺字段补空值，关键词去重截断"""
    def texts(value, limit=6):
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, (list, tuple)):
            return []
        out = []
        for item in value:
            item = (item or '').strip() if isinstance(item, str) else ''
            if item and item not in out:
                out.append(item)
        return out[:limit]

    try:
        confidence = float(data.get('confidence') or 0)
    except (TypeError, ValueError):
        confidence = 0.0

    return {
        'source': source,
        'scenario': data.get('scenario', ''),
        'category': (data.get('category') or '').strip()[:60],
        'brand': (data.get('brand') or '').strip()[:40],
        'color': (data.get('color') or '').strip()[:30],
        'material': (data.get('material') or '').strip()[:30],
        'title_en': (data.get('title_en') or '').strip()[:120],
        'title_zh': (data.get('title_zh') or '').strip()[:120],
        'keywords_zh': texts(data.get('keywords_zh')),
        'keywords_en': texts(data.get('keywords_en')),
        'confidence': max(0.0, min(1.0, confidence)),
    }


def _parse_json_text(text):
    """模型偶尔会包 ```json 或加解释，这里宽松地取出第一个 JSON 对象"""
    text = (text or '').strip()
    text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.S).strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    match = re.search(r'\{.*\}', text, flags=re.S)
    if match:
        try:
            return json.loads(match.group(0))
        except ValueError:
            pass
    raise ValueError('模型返回的不是合法 JSON: %s' % text[:200])


class MockVision:
    """本地兜底识图：同样的图得到同样的结果，方便演示与测试"""

    def __init__(self, reason=''):
        self.reason = reason

    def analyze(self, path):
        forced = (os.environ.get('DG_MOCK_SCENARIO') or '').strip().lower()
        if forced in SCENARIO_MAP:
            scenario = SCENARIO_MAP[forced]
        else:
            with open(path, 'rb') as fp:
                digest = hashlib.sha256(fp.read()).digest()
            scenario = MOCK_SCENARIOS[digest[0] % len(MOCK_SCENARIOS)]
        logger.info('识图使用 mock 结果 scenario=%s reason=%s', scenario['scenario'], self.reason)
        return _normalize(dict(scenario), source='mock')


class RemoteVision:
    """OpenAI 兼容的远程视觉模型（千问 / 智谱 / OpenAI / 自建均适用）"""

    def __init__(self, provider, api_key, base_url, model, timeout=DEFAULT_TIMEOUT):
        self.provider = provider
        self.api_key = api_key
        self.base_url = (base_url or '').rstrip('/')
        self.model = model
        self.timeout = timeout or DEFAULT_TIMEOUT

    @staticmethod
    def _data_url(path):
        ext = os.path.splitext(path)[1].lower()
        mime = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}
        with open(path, 'rb') as fp:
            payload = base64.b64encode(fp.read()).decode('ascii')
        return 'data:%s;base64,%s' % (mime.get(ext, 'image/jpeg'), payload)

    def _image_part(self, path):
        """智谱的 v4 接口要裸 base64，其余 OpenAI 兼容端点用 data URL"""
        url = self._data_url(path)
        if self.provider == 'zhipu' and url.startswith('data:'):
            url = url.split(',', 1)[-1]
        return {'type': 'image_url', 'image_url': {'url': url}}

    def analyze(self, path):
        body = {
            'model': self.model,
            'messages': [
                {
                    'role': 'user',
                    'content': [
                        self._image_part(path),
                        {'type': 'text', 'text': PROMPT},
                    ],
                }
            ],
            'temperature': 0.1,
        }
        resp = requests.post(
            self.base_url + '/chat/completions',
            headers={'Authorization': 'Bearer %s' % self.api_key, 'Content-Type': 'application/json'},
            json=body,
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            raise RuntimeError('%s 识图失败 HTTP %s: %s' % (self.provider, resp.status_code, resp.text[:300]))

        payload = resp.json()
        content = payload['choices'][0]['message']['content']
        if isinstance(content, list):
            content = ''.join(part.get('text', '') for part in content if isinstance(part, dict))

        data = _parse_json_text(content)
        data['scenario'] = ''
        logger.info('%s 识图完成 model=%s category=%s', self.provider, self.model, data.get('category'))
        return _normalize(data, source=self.provider)


def get_vision():
    """
    按配置返回识图实现。

    @returns {object} 带 analyze(path) 的实例
    """
    mode = (os.environ.get('DG_VISION_MODE') or '').strip().lower()
    if mode == 'mock':
        return MockVision(reason='DG_VISION_MODE=mock')

    settings = load_settings()
    if not settings['api_key'] or not settings['base_url'] or not settings['model']:
        return MockVision(reason='未配置视觉模型 Key（config/llmconfig.py 或环境变量）')

    return RemoteVision(
        provider=settings['provider'],
        api_key=settings['api_key'],
        base_url=settings['base_url'],
        model=settings['model'],
        timeout=settings['timeout'],
    )
