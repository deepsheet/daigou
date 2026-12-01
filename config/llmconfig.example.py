# -*- coding: utf-8 -*-

"""
模型 API Key 示例配置

用法：
    cp config/llmconfig.example.py config/llmconfig.py
然后填入自己的密钥（config/llmconfig.py 已被 .gitignore 忽略，不会上传）。

当前使用：阿里云百炼（DashScope）的千问视觉模型，OpenAI 兼容接口。
- 控制台：https://bailian.console.aliyun.com/  → API-KEY 管理
- 兼容地址：https://dashscope.aliyuncs.com/compatible-mode/v1
- 视觉模型：qwen-vl-max（通用）、qwen-vl-plus（更便宜）、qwen3-vl-plus（新一代）

api_key 留空时，站点自动退回 mock 识图（流程可跑通，结果标注 Demo）。
"""

LLM_MODELS = {
    'vision': {
        # 建议只通过 config/llmconfig.py（不入库）或环境变量 DASHSCOPE_API_KEY 提供
        'api_key': '',
        # OpenAI 兼容的 base_url，末尾不要带 /chat/completions
        'base_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'model': 'qwen-vl-max',
        # 单次识图的超时秒数
        'timeout': 60,
    },
}

# 当前使用的模型（取值必须是 LLM_MODELS 的 key）
CURRENT_MODEL = 'vision'
