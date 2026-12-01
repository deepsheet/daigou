# -*- coding: utf-8 -*-

"""
Google 登录配置示例

用法：
    cp config/oauthconfig.example.py config/oauthconfig.py
然后填入 Google Cloud Console 里的 OAuth 2.0 客户端信息（该文件已被 .gitignore 忽略）。

Google Cloud Console 配置步骤：
1. 选择（或新建）一个项目 → API 和服务 → OAuth 同意屏幕：填应用名、支持邮箱，发布状态选「测试」即可先跑
2. 凭据 → 创建凭据 → OAuth 客户端 ID → 应用类型选「Web 应用」
3. 已获授权的重定向 URI 必须精确填写（本地开发示例）：
       http://127.0.0.1:8004/account/google/callback
   线上换成 https 域名，一文不差，否则会报 redirect_uri_mismatch
4. 把客户端 ID / 客户端密钥填到下面，或改用环境变量：
       GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REDIRECT_URI

留空时：登录页不显示「Continue with Google」按钮，直接访问 /account/google 会跳回登录页并提示未配置。
"""

GOOGLE_OAUTH = {
    'client_id': '',
    'client_secret': '',
    # 不填则按请求 host 自动拼 <scheme>://<host>/account/google/callback
    'redirect_uri': '',
    # 允许登录的邮箱域名（留空 = 不限）；例如 ['yourcompany.com']
    'allowed_domains': [],
    'timeout': 15,
}
