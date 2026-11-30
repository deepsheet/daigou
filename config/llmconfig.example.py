# -*- coding: utf-8 -*-

"""
模型 API Key 示例配置

用法：
    cp config/llmconfig.example.py config/llmconfig.py
然后填入自己的密钥（config/llmconfig.py 已被 .gitignore 忽略，不会上传）。

当前版本还没有调用模型的代码，这里是给后续「拍照识图」预留的位置。
"""

LLM_MODELS = {
    'vision': {
        'api_key': '',
        'base_url': '',
        'model': '',
    },
}

# 当前使用的模型（取值必须是 LLM_MODELS 的 key）
CURRENT_MODEL = 'vision'
