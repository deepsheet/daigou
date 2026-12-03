# -*- coding: utf-8 -*-

"""
邮件发送（P1）

两种后端：
- console（默认）：不发真信，写成 .eml 放到 userdata/emails/YYYYMMDD/，本地开发和测试用；
- smtp：读 config/mailconfig.py 或 DG_SMTP_* 环境变量，真实发信。

调用方只需要 send(to, subject, text, html='')，失败返回 False，不抛异常。
"""

import os
import smtplib
import uuid
from datetime import datetime
from email.message import EmailMessage

from config import settings
from src.logger import logger

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAIL_DIR = os.path.join(PROJECT_ROOT, 'userdata', 'emails')


def load_config():
    """合并 config/mailconfig.py 与环境变量（环境变量优先）"""
    conf = {}
    try:
        from config import mailconfig  # type: ignore
        conf = dict(getattr(mailconfig, 'MAIL', {}) or {})
    except Exception:
        conf = {}

    def env(name, key, default=''):
        value = os.environ.get(name)
        return value if value not in (None, '') else conf.get(key, default)

    return {
        'backend': (os.environ.get('DG_MAIL_BACKEND') or conf.get('backend') or settings.MAIL_BACKEND or 'console').lower(),
        'from_addr': env('DG_MAIL_FROM', 'from_addr', 'SnapGlobal <no-reply@snapglobal.local>'),
        'smtp_host': env('DG_SMTP_HOST', 'smtp_host'),
        'smtp_port': int(env('DG_SMTP_PORT', 'smtp_port', 587) or 587),
        'smtp_user': env('DG_SMTP_USER', 'smtp_user'),
        'smtp_password': env('DG_SMTP_PASSWORD', 'smtp_password'),
        'use_tls': bool(conf.get('use_tls', True)),
        'use_ssl': bool(conf.get('use_ssl', False)),
        'timeout': int(conf.get('timeout', 8) or 8),
    }


def _build_message(conf, to, subject, text, html=''):
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = conf['from_addr']
    msg['To'] = to
    msg.set_content(text or '')
    if html:
        msg.add_alternative(html, subtype='html')
    return msg


def _send_console(conf, to, msg):
    day = datetime.now().strftime('%Y%m%d')
    folder = os.path.join(MAIL_DIR, day)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, '%s-%s.eml' % (datetime.now().strftime('%H%M%S'), uuid.uuid4().hex[:6]))
    with open(path, 'wb') as fp:
        fp.write(msg.as_bytes())
    logger.info('邮件（console）已写入 %s -> %s | %s', path, to, msg.get('Subject'))
    return True, path


def _send_smtp(conf, to, msg):
    if not conf['smtp_host']:
        logger.warning('SMTP 未配置（smtp_host 为空），邮件未发送')
        return False, 'smtp_not_configured'
    if conf['use_ssl']:
        client = smtplib.SMTP_SSL(conf['smtp_host'], conf['smtp_port'], timeout=conf['timeout'])
    else:
        client = smtplib.SMTP(conf['smtp_host'], conf['smtp_port'], timeout=conf['timeout'])
    try:
        client.ehlo()
        if conf['use_tls'] and not conf['use_ssl']:
            client.starttls()
            client.ehlo()
        if conf['smtp_user']:
            client.login(conf['smtp_user'], conf['smtp_password'])
        client.send_message(msg)
        return True, 'sent'
    finally:
        try:
            client.quit()
        except Exception:
            pass


def send(to, subject, text, html=''):
    """
    发送一封邮件。

    @returns {dict} {ok, backend, detail}
    """
    to = (to or '').strip()
    if not to or '@' not in to:
        return {'ok': False, 'backend': 'none', 'detail': 'invalid_recipient'}

    conf = load_config()
    try:
        msg = _build_message(conf, to, subject, text, html)
        if conf['backend'] == 'smtp':
            ok, detail = _send_smtp(conf, to, msg)
        else:
            ok, detail = _send_console(conf, to, msg)
        return {'ok': bool(ok), 'backend': conf['backend'], 'detail': str(detail)}
    except Exception as exc:
        logger.warning('邮件发送失败 to=%s subject=%s: %s', to, subject, exc)
        return {'ok': False, 'backend': conf.get('backend'), 'detail': str(exc)[:200]}
