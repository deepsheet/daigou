# -*- coding: utf-8 -*-

"""
SnapGlobal 应用行为参数

约定：
- 本文件是唯一随部署同步的 config 文件（deploy.sh 定向 rsync）。
- 本文件不允许出现任何密钥；密钥一律放 dbconfig.py / llmconfig.py。
- 所有参数支持环境变量覆盖（前缀 DG_），临时调整无需改文件。
  例：DG_IMAGE_MAX_MB=10 bash restart.sh
"""

import os


def _env_str(key, default):
    return os.environ.get(key, default)


def _env_int(key, default):
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def _env_bool(key, default):
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip().lower() in ('1', 'true', 'yes', 'on')


# ============================================================
# 站点信息
# ============================================================
SITE_NAME = _env_str('DG_SITE_NAME', 'SnapGlobal 拍照跨境代购')
SITE_NAME_EN = _env_str('DG_SITE_NAME_EN', 'SnapGlobal')
SITE_SLOGAN = _env_str('DG_SITE_SLOGAN', '拍一张照片，找到中国的同款好价')
VERSION = '0.1.0'

# ============================================================
# 分页
# ============================================================
PAGE_SIZE = _env_int('DG_PAGE_SIZE', 20)

# ============================================================
# 账号
# ============================================================
MIN_PASSWORD_LEN = _env_int('DG_MIN_PASSWORD_LEN', 6)
MAX_USERNAME_LEN = _env_int('DG_MAX_USERNAME_LEN', 32)
MAX_NICKNAME_LEN = _env_int('DG_MAX_NICKNAME_LEN', 16)
MAX_BIO_LEN = _env_int('DG_MAX_BIO_LEN', 200)

# ============================================================
# 拍照识货（功能开发中，先把参数定下来）
# ============================================================
# 单张图片上限（MB）
IMAGE_MAX_MB = _env_int('DG_IMAGE_MAX_MB', 10)
# 允许的图片格式
IMAGE_ALLOWED_EXTS = ('jpg', 'jpeg', 'png', 'webp')
# 服务端压缩后长边像素上限
IMAGE_MAX_SIDE = _env_int('DG_IMAGE_MAX_SIDE', 1280)
# 一次识图最多返回的候选商品数
MAX_RESULTS_PER_SEARCH = _env_int('DG_MAX_RESULTS_PER_SEARCH', 20)


# ============================================================
# 商品数据源（P0-3：适配层开关）
# ============================================================
# auto：优先真实数据源，失败/为空时回落 mock；live：只走真实源；mock：只用演示数据
CATALOG_MODE = _env_str('DG_CATALOG_MODE', 'auto')
# 单个数据源超时（秒），超时即视为失败并回落
SOURCE_TIMEOUT = _env_int('DG_SOURCE_TIMEOUT', 3)
# 真实数据源优先级；新接一个平台时在这里追加名字即可
LIVE_SOURCES = tuple(x.strip() for x in _env_str('DG_LIVE_SOURCES', 'ali1688').split(',') if x.strip())


# ============================================================
# P1：订单自动推进 / 提醒 / 邮件 / 价格提醒
# ============================================================
# 站点对外地址（邮件里的链接用）
BASE_URL = _env_str('DG_BASE_URL', 'http://127.0.0.1:8004')
# 邮件后端：console（写文件，默认）/ smtp（读 config/mailconfig.py）
MAIL_BACKEND = _env_str('DG_MAIL_BACKEND', 'console')
# 自动推进阈值（小时）
AUTO_SOURCING_HOURS = _env_int('DG_AUTO_SOURCING_HOURS', 24)
AUTO_SHIP_HOURS = _env_int('DG_AUTO_SHIP_HOURS', 72)
AUTO_DELIVER_HOURS = _env_int('DG_AUTO_DELIVER_HOURS', 168)
# paid 超过这个小时数还没采购，就发一次超时提醒
PAID_REMINDER_HOURS = _env_int('DG_PAID_REMINDER_HOURS', 12)
