# -*- coding: utf-8 -*-

"""
邮件配置示例

用法：
    cp config/mailconfig.example.py config/mailconfig.py
然后按实际情况填写（config/mailconfig.py 已被 .gitignore 忽略）。

默认 backend=console：不真正发信，把邮件写成 .eml 文件放到 userdata/emails/，
方便本地开发和测试。上线时改成 smtp，并填服务器信息。

也可以用环境变量覆盖：
    DG_MAIL_BACKEND=console|smtp
    DG_MAIL_FROM / DG_SMTP_HOST / DG_SMTP_PORT / DG_SMTP_USER / DG_SMTP_PASSWORD
"""

MAIL = {
    # console：写文件；smtp：真实发信
    'backend': 'console',

    # 发件人（显示名 <地址>）
    'from_addr': 'SnapGlobal <no-reply@snapglobal.local>',

    # SMTP（backend=smtp 时必填）
    'smtp_host': '',
    'smtp_port': 587,
    'smtp_user': '',
    'smtp_password': '',
    'use_tls': True,     # STARTTLS（587 常用）
    'use_ssl': False,    # SMTPS（465 常用），与 use_tls 二选一
    'timeout': 8,
}
