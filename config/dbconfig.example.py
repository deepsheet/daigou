# -*- coding: utf-8 -*-

"""
数据库连接示例配置

用法：
    cp config/dbconfig.example.py config/dbconfig.py
然后按自己的环境修改 config/dbconfig.py（该文件已被 .gitignore 忽略，不会上传）。
"""

DB_CONFIG = {
    'port': 3306,
    'charset': 'utf8mb4',
    'database': 'daigou',

    'host': 'localhost',
    'user': 'root',
    'password': '',
}

REDIS_CONFIG = {
    'expire': 3600 * 24 * 30,  # 过期时间 30 天
    'prefix': '',

    'host': 'localhost',
    'port': 6379,
    'password': '',
}
