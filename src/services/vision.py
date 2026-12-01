# -*- coding: utf-8 -*-

"""
视觉识图服务：把用户拍的照片变成「品类 + 属性 + 中英文关键词 + 英文标题」。

两种实现，同一个接口 analyze(path) -> dict：
- QwenVision：阿里云百炼（DashScope）OpenAI 兼容接口 + 千问视觉模型
- MockVision：没有 API Key 时的本地兜底，按图片哈希返回固定样例，保证流程能跑通

选择规则见 get_vision()：
1. DG_VISION_MODE=mock  → 强制 mock
2. config/llmconfig.py 的 api_key 或环境变量 DASHSCOPE_API_KEY 非空 → 千问
3. 否则 → mock（结果里 source=mock，前端会标 Demo）
"""

import base64
import hashlib
import json
import os
import re

import requests

from src.logger import logger

DEFAULT_BASE_URL = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
DEFAULT_MODEL = 'qwen-vl-max'
DEFAULT_TIMEOUT = 60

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

# 演示时可用 DG_MOCK_SCENARIO=sneakers|tote|earbuds 固定 mock 场景
SCENARIO_MAP = {item['scenario']: item for item in MOCK_SCENARIOS}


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


class QwenVision:
    """千问视觉模型（DashScope OpenAI 兼容接口）"""

    def __init__(self, api_key, base_url=DEFAULT_BASE_URL, model=DEFAULT_MODEL, timeout=DEFAULT_TIMEOUT):
        self.api_key = api_key
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip('/')
        self.model = model or DEFAULT_MODEL
        self.timeout = timeout or DEFAULT_TIMEOUT

    @staticmethod
    def _data_url(path):
        ext = os.path.splitext(path)[1].lower()
        mime = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.webp': 'image/webp',
        }.get(ext, 'image/jpeg')
        with open(path, 'rb') as fp:
            payload = base64.b64encode(fp.read()).decode('ascii')
        return 'data:%s;base64,%s' % (mime, payload)

    def analyze(self, path):
        body = {
            'model': self.model,
            'messages': [
                {
                    'role': 'user',
                    'content': [
                        {'type': 'image_url', 'image_url': {'url': self._data_url(path)}},
                        {'type': 'text', 'text': PROMPT},
                    ],
                }
            ],
            'temperature': 0.1,
        }
        resp = requests.post(
            self.base_url + '/chat/completions',
            headers={
                'Authorization': 'Bearer %s' % self.api_key,
                'Content-Type': 'application/json',
            },
            json=body,
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            raise RuntimeError('千问识图失败 HTTP %s: %s' % (resp.status_code, resp.text[:300]))

        payload = resp.json()
        content = payload['choices'][0]['message']['content']
        # 兼容 qwen 返回 content 为分片数组的情况
        if isinstance(content, list):
            content = ''.join(part.get('text', '') for part in content if isinstance(part, dict))

        data = _parse_json_text(content)
        data['scenario'] = ''
        logger.info(
            '千问识图完成 model=%s category=%s confidence=%.2f',
            self.model, data.get('category'), float(data.get('confidence') or 0),
        )
        return _normalize(data, source='qwen')


def _load_llm_config():
    """读取 config/llmconfig.py（不存在时返回空 dict，允许全新克隆直接跑）"""
    try:
        from config import llmconfig  # type: ignore
    except Exception:
        return {}
    models = getattr(llmconfig, 'LLM_MODELS', None) or {}
    current = getattr(llmconfig, 'CURRENT_MODEL', 'vision')
    return models.get(current) or {}


def get_vision():
    """
    按配置返回识图实现。

    @returns {object} 带 analyze(path) 的实例
    """
    mode = (os.environ.get('DG_VISION_MODE') or '').strip().lower()
    if mode == 'mock':
        return MockVision(reason='DG_VISION_MODE=mock')

    conf = _load_llm_config()
    api_key = (os.environ.get('DASHSCOPE_API_KEY') or conf.get('api_key') or '').strip()
    if not api_key:
        return MockVision(reason='未配置 DASHSCOPE_API_KEY / config/llmconfig.py')

    return QwenVision(
        api_key=api_key,
        base_url=conf.get('base_url') or DEFAULT_BASE_URL,
        model=conf.get('model') or DEFAULT_MODEL,
        timeout=int(conf.get('timeout') or DEFAULT_TIMEOUT),
    )
