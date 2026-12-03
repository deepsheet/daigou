# -*- coding: utf-8 -*-

"""
数据源注册表（P0-3）

新增一个平台：
1. 在 sources/ 下新建 <name>.py，实现 CatalogSource 的两个方法
2. 在 SOURCE_CLASSES 里登记
3. 需要参与真实检索时，把名字加进 settings.LIVE_SOURCES（或环境变量 DG_LIVE_SOURCES）
"""

from src.services.sources.ali1688 import Ali1688Source
from src.services.sources.base import CatalogSource, SourceError
from src.services.sources.mock import MockSource

SOURCE_CLASSES = {
    'mock': MockSource,
    'ali1688': Ali1688Source,
}

__all__ = ['CatalogSource', 'SourceError', 'MockSource', 'Ali1688Source', 'get_source', 'source_names']


def source_names():
    return sorted(SOURCE_CLASSES)


def get_source(name):
    cls = SOURCE_CLASSES.get((name or '').strip().lower())
    if not cls:
        raise SourceError('未知数据源: %s' % name)
    return cls()
