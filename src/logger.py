# -*- coding: utf-8 -*-

"""
统一日志：输出到 stdio，由 gunicorn 的 errorlog（logs/gunicorn_error.log）收集。
业务模块统一使用 from src.logger import logger。
"""

import logging
import os

logging.basicConfig(
    level=os.environ.get('LOG_LEVEL', 'INFO').upper(),
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)

logger = logging.getLogger('snapglobal')
