# -*- coding: utf-8 -*-

"""
商品标题多语化（P1-10）

- 用 OpenAI 兼容的文本模型把英文标题翻成 es / fr / de；
- 结果缓存在 userdata/cache/titles.json（按 文本+语言 做 key），并写进 dg_products.title_i18n；
- 任何失败都静默回退英文，不影响页面。

配置：config/llmconfig.py（与识图共用 provider / api_key / base_url），
文本模型默认 glm-4-flash（智谱），可用 DG_TRANSLATE_MODEL 覆盖。
"""

import hashlib
import json
import os
import time

from config import settings

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE_FILE = os.path.join(PROJECT_ROOT, 'userdata', 'cache', 'titles.json')
CACHE_TTL = 90 * 24 * 3600
TARGET_LANGS = ('es', 'fr', 'de')

TEXT_MODELS = {
    'zhipu': 'glm-4-flash',
    'dashscope': 'qwen-turbo',
    'openai': 'gpt-4o-mini',
    'custom': 'gpt-4o-mini',
}


def _load_settings():
    """复用识图那套 provider/api_key，文本模型单独指定"""
    try:
        from src.services import vision
        conf = vision.load_settings()
        provider = conf.get('provider') or 'zhipu'
        preset = vision.PROVIDER_PRESETS.get(provider) or {}
        return {
            'provider': provider,
            'api_key': conf.get('api_key') or '',
            'base_url': (conf.get('base_url') or preset.get('base_url') or '').rstrip('/'),
            'model': os.environ.get('DG_TRANSLATE_MODEL') or TEXT_MODELS.get(provider, 'glm-4-flash'),
        }
    except Exception:
        return {}


def _cache_load():
    try:
        with open(CACHE_FILE, 'r', encoding='utf-8') as fp:
            return json.load(fp)
    except Exception:
        return {}


def _cache_save(data):
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, 'w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False)
    except Exception:
        pass


def _key(text, lang):
    return hashlib.sha1(('%s|%s' % (lang, text)).encode('utf-8')).hexdigest()


def translate_text(text, lang):
    """翻一条标题；失败返回空串"""
    text = (text or '').strip()
    if not text or lang not in TARGET_LANGS:
        return ''

    cache = _cache_load()
    key = _key(text, lang)
    hit = cache.get(key)
    if hit and time.time() - hit.get('ts', 0) < CACHE_TTL:
        return hit.get('text') or ''

    result = _call_llm(text, lang)
    if result:
        cache[key] = {'text': result, 'ts': int(time.time())}
        _cache_save(cache)
    return result


def _call_llm(text, lang):
    conf = _load_settings()
    api_key = conf.get('api_key') or ''
    base_url = (conf.get('base_url') or '').rstrip('/')
    model = conf.get('model') or 'glm-4-flash'
    if not api_key or not base_url:
        return ''

    lang_name = {'es': 'Spanish', 'fr': 'French', 'de': 'German'}[lang]
    try:
        import requests
        resp = requests.post(
            base_url + '/chat/completions',
            headers={'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'},
            json={
                'model': model,
                'temperature': 0.2,
                'messages': [
                    {'role': 'system', 'content': 'You are a product title translator for an e-commerce site.'},
                    {'role': 'user', 'content': 'Translate this product title into %s. '
                                               'Return only the translation, no quotes.\n\n%s' % (lang_name, text)},
                ],
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        content = (data.get('choices') or [{}])[0].get('message', {}).get('content', '')
        cleaned = (content or '').strip().strip('"').strip()
        return cleaned[:200]
    except Exception:
        return ''


def _default_base(provider):
    return {
        'zhipu': 'https://open.bigmodel.cn/api/paas/v4',
        'dashscope': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'openai': 'https://api.openai.com/v1',
    }.get(provider, 'https://api.openai.com/v1')


def localize(product, lang):
    """从商品快照里取对应语言的标题，取不到回退英文/中文"""
    if not product:
        return ''
    if lang == 'zh':
        return product.get('title_zh') or product.get('title_en') or ''
    i18n_titles = product.get('title_i18n') or {}
    if isinstance(i18n_titles, dict) and i18n_titles.get(lang):
        return i18n_titles[lang]
    return product.get('title_en') or product.get('title_zh') or ''
