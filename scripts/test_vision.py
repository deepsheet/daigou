#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
识图自测脚本：验证「配好的 Key」能不能真的识别一张图。

用法：
    python scripts/test_vision.py                       # 用内置示例图
    python scripts/test_vision.py path/to/photo.jpg     # 用你自己的图
    python scripts/test_vision.py --provider zhipu      # 临时换 provider 测
    python scripts/test_vision.py --key sk-xxx          # 临时用某个 Key 测

成功会打印模型返回的 JSON（品类 / 关键词 / 中英标题），失败打印原因。
不写任何 Key 到磁盘，临时参数只在本次进程有效。
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DEFAULT_IMAGE = os.path.join(ROOT, 'src', 'static', 'img', 'products', 'sneakers-1.jpg')


def mask(value):
    if not value:
        return '(空)'
    return value[:6] + '…' + value[-4:] if len(value) > 12 else value[:3] + '…'


def main():
    parser = argparse.ArgumentParser(description='Qwen / GLM / OpenAI 视觉模型自测')
    parser.add_argument('image', nargs='?', default=DEFAULT_IMAGE)
    parser.add_argument('--provider', help='dashscope | zhipu | openai | custom')
    parser.add_argument('--key', help='临时 API Key（不落盘）')
    parser.add_argument('--model', help='临时模型名')
    parser.add_argument('--base-url', help='临时 base_url')
    args = parser.parse_args()

    if args.provider:
        os.environ['DG_VISION_PROVIDER'] = args.provider
    if args.key:
        os.environ['DG_VISION_API_KEY'] = args.key
    if args.model:
        os.environ['DG_VISION_MODEL'] = args.model
    if args.base_url:
        os.environ['DG_VISION_BASE_URL'] = args.base_url

    from src.services import vision

    settings = vision.load_settings()
    print('provider :', settings['provider'], '(%s)' % settings['label'])
    print('base_url :', settings['base_url'] or '(未配置)')
    print('model    :', settings['model'] or '(未配置)')
    print('api_key  :', mask(settings['api_key']))
    print('image    :', args.image)

    if not settings['api_key'] or not settings['base_url'] or not settings['model']:
        print('\n[跳过] 还没有配置 Key。两种方式二选一：')
        print('  1) 编辑 config/llmconfig.py，填 provider + api_key')
        print('  2) 临时测试：python scripts/test_vision.py --provider zhipu --key sk-xxx')
        return 2

    if not os.path.exists(args.image):
        print('\n[错误] 图片不存在:', args.image)
        return 2

    engine = vision.get_vision()
    print('\n调用中……')
    try:
        result = engine.analyze(args.image)
    except Exception as exc:
        print('\n[失败]', exc)
        print('\n排查建议：')
        print('  - 401 / invalid api key：Key 不对或没开通该模型')
        print('  - 404 / model not found：模型名写错（千问 qwen-vl-max、智谱 glm-4v-flash）')
        print('  - 超时：网络或 base_url 不对，本机可直连 dashscope / open.bigmodel.cn')
        return 1

    print('\n[成功] 模型返回：')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
