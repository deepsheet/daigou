# -*- coding: utf-8 -*-

"""
通用助手：时间格式化、分页、文本/账号校验、异步任务派发。
只保留与具体业务无关的工具函数，业务逻辑一律放各自模块。
"""

import re
from datetime import datetime

# 昵称：2-16 位，允许中英文、数字、下划线、连字符，禁止空格
NICKNAME_RE = re.compile(r'^[\w\u4e00-\u9fff\-]{2,16}$')
USERNAME_RE = re.compile(r'^[a-zA-Z0-9_]{3,32}$')


def now():
    return datetime.now()


def fmt_time(dt):
    """统一时间展示：刚刚 / N 分钟前 / 今天 HH:MM / 昨天 HH:MM / YYYY-MM-DD HH:MM"""
    if not dt:
        return ''
    current = datetime.now()
    diff = (current - dt).total_seconds()
    if diff < 60:
        return '刚刚'
    if diff < 3600:
        return '%d 分钟前' % int(diff // 60)
    if dt.date() == current.date():
        return '今天 %s' % dt.strftime('%H:%M')
    if diff < 172800:
        return '昨天 %s' % dt.strftime('%H:%M')
    return dt.strftime('%Y-%m-%d %H:%M')


def fmt_date(dt):
    return dt.strftime('%Y-%m-%d') if dt else ''


def clamp_text(text, max_len):
    """去首尾空白并截断到 max_len"""
    text = (text or '').strip()
    return text[:max_len]


def validate_nickname(nickname, lang='zh'):
    """校验昵称，返回错误信息（None 表示通过）"""
    from src.services import i18n
    nickname = (nickname or '').strip()
    if not nickname:
        return i18n.t(lang, 'flash_nickname')
    if not NICKNAME_RE.match(nickname):
        return i18n.t(lang, 'flash_nickname')
    return None


def validate_username(username, lang='zh'):
    from src.services import i18n
    if not USERNAME_RE.match(username or ''):
        return i18n.t(lang, 'flash_username')
    return None


def parse_page(value, default=1):
    try:
        page = int(value)
    except (TypeError, ValueError):
        return default
    return max(1, page)


def paginate(total, page, per_page):
    """返回分页信息 dict：page / pages / total / has_prev / has_next"""
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(max(1, page), pages)
    return {
        'page': page,
        'pages': pages,
        'total': total,
        'has_prev': page > 1,
        'has_next': page < pages,
    }


def spawn_background(fn, *args, **kwargs):
    """
    异步执行函数（识图等耗时任务用）：
    - gevent worker（生产）下用 gevent.spawn，业务函数需为阻塞式写法
    - 非 gevent 环境（本地 dev server / 测试）退回守护线程
    """
    try:
        from gevent import monkey
        if monkey.is_module_patched('socket'):
            from gevent import spawn
            spawn(fn, *args, **kwargs)
            return
    except Exception:
        pass
    import threading
    t = threading.Thread(target=fn, args=args, kwargs=kwargs, daemon=True)
    t.start()


def today_start():
    """今天 00:00:00"""
    current = datetime.now()
    return current.replace(hour=0, minute=0, second=0, microsecond=0)
