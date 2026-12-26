# -*- coding: utf-8 -*-

"""
商品图片转存（媒体镜像）

为什么要转存，不能直接引用 1688 的图片地址：

1. 防盗链：alicdn 对站外 referer 会返回占位图或 403，前台会出现一排空白图。
2. 版权：供应商图片的使用授权覆盖不到「热链第三方 CDN」这种用法，
   转存到你自己的域名下，授权范围才是「你自己的网站」。
3. 稳定性：源图被供应商删除后，你的商品页会变成死图。

所以同步时把授权商品的图片下载到本地静态目录，前台只引用本站路径：

    src/static/img/mirror/1688/<offer_id>.<ext>  →  /static/img/mirror/1688/<offer_id>.<ext>

安全约束（缺一不可）：
- 只允许 https，且域名必须是 alicdn.com 的子域
- Content-Type 必须是 image/*
- 响应体大小不超过 ALI1688_IMAGE_MAX_KB
- 文件头魔数必须是真的 JPEG / PNG / WEBP（防伪装成图片的脚本）
"""

import os
import re

import requests

from src.logger import logger

# 允许的图片域名后缀
ALLOWED_HOSTS = ('alicdn.com',)

DEFAULT_MAX_KB = 2048
DEFAULT_TIMEOUT = 10

# 文件头魔数
MAGIC = (
    (b'\xff\xd8\xff', 'jpg'),
    (b'\x89PNG\r\n\x1a\n', 'png'),
)


def _ext_of(data):
    """按文件头判断真实格式；不是图片返回空串"""
    for magic, ext in MAGIC:
        if data.startswith(magic):
            return ext
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'webp'
    return ''


def _host_ok(url):
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme != 'https':
        return False
    host = (parsed.hostname or '').lower()
    return any(host == allowed or host.endswith('.' + allowed) for allowed in ALLOWED_HOSTS)


def safe_name(offer_id):
    """offer_id 来自接口，落盘前必须过滤，防止路径穿越"""
    cleaned = re.sub(r'[^0-9A-Za-z_-]', '', str(offer_id or ''))[:40]
    return cleaned or 'unknown'


def mirror(url, offer_id, dest_dir, url_prefix, max_kb=DEFAULT_MAX_KB, timeout=DEFAULT_TIMEOUT,
           session=None):
    """
    下载一张图片到本地静态目录。

    @param {str} url - 源图片地址（必须是 alicdn 的 https 地址）
    @param {str} offer_id - 商品 ID，用作文件名
    @param {str} dest_dir - 本地目录（绝对路径）
    @param {str} url_prefix - 对外 URL 前缀，如 /static/img/mirror/1688
    @param {int} max_kb - 大小上限（KB）
    @returns {str} 本地可访问的 URL；失败返回空串（调用方回落占位图）
    """
    url = (url or '').strip()
    if not url:
        return ''
    if not _host_ok(url):
        logger.warning('图片域名不在白名单，拒绝转存 url=%s', url[:120])
        return ''

    http = session or requests
    try:
        resp = http.get(url, timeout=timeout, headers={'User-Agent': 'SnapGlobal/1.0'})
    except Exception as exc:
        logger.warning('图片下载失败 offer=%s err=%s', offer_id, exc)
        return ''

    status = getattr(resp, 'status_code', 0)
    if status != 200:
        logger.warning('图片下载非 200 offer=%s status=%s', offer_id, status)
        return ''

    ctype = (resp.headers.get('Content-Type') or '').lower()
    if not ctype.startswith('image/'):
        logger.warning('图片 Content-Type 异常 offer=%s type=%s', offer_id, ctype)
        return ''

    data = resp.content or b''
    if not data:
        return ''
    if len(data) > max_kb * 1024:
        logger.warning('图片超过大小上限 offer=%s size=%sKB', offer_id, len(data) // 1024)
        return ''

    ext = _ext_of(data)
    if not ext:
        logger.warning('图片文件头不是 JPEG/PNG/WEBP offer=%s', offer_id)
        return ''

    filename = '%s.%s' % (safe_name(offer_id), ext)
    try:
        os.makedirs(dest_dir, exist_ok=True)
        tmp_path = os.path.join(dest_dir, filename + '.part')
        final_path = os.path.join(dest_dir, filename)
        with open(tmp_path, 'wb') as fp:
            fp.write(data)
        os.replace(tmp_path, final_path)
    except OSError as exc:
        logger.warning('图片落盘失败 offer=%s err=%s', offer_id, exc)
        return ''

    return '%s/%s' % (url_prefix.rstrip('/'), filename)
