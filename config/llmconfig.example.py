# -*- coding: utf-8 -*-

"""
模型 API Key 示例配置

用法：
    cp config/llmconfig.example.py config/llmconfig.py
然后填入自己的密钥（config/llmconfig.py 已被 .gitignore 忽略，不会上传）。
改完不需要重启服务，程序会按文件修改时间自动重新加载。

支持的 provider（都是 OpenAI 兼容接口，只换 base_url / model 即可）：
- dashscope : 阿里云百炼 / 千问，base_url 固定，模型 qwen-vl-max / qwen-vl-plus / qwen3-vl-plus
              （新用户有 90 天免费额度，仅华北2北京地域）
- zhipu     : 智谱 GLM-4V，模型 glm-4v-flash（目前官方免费），注册手机号即可拿 Key
- openai    : OpenAI，gpt-4o-mini / gpt-4o
- custom    : 任何自建或第三方 OpenAI 兼容服务（Ollama、vLLM、SiliconFlow、OpenRouter…）
              这时 base_url 和 model 必须自己填

也可以完全不改文件，用环境变量（优先级更高）：
    DG_VISION_PROVIDER / DG_VISION_API_KEY / DG_VISION_BASE_URL / DG_VISION_MODEL
"""

LLM_MODELS = {
    'vision': {
        # dashscope | zhipu | openai | custom
        'provider': 'dashscope',

        # 你的 Key（必填；留空则自动走 Demo 模式）
        'api_key': '',

        # 留空就用 provider 的默认地址；custom 必须填
        'base_url': '',

        # 留空就用 provider 的默认模型；custom 必须填
        'model': '',

        # 单次识图超时（秒）
        'timeout': 60,
    },
}

# 当前使用的模型（取值必须是 LLM_MODELS 的 key）
CURRENT_MODEL = 'vision'
