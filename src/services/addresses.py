# -*- coding: utf-8 -*-

"""
收货地址簿（P1）

- 一个用户可存多个地址，其中一个设为默认；
- 结账时优先带出默认地址，也可以直接选已保存的地址；
- 地址字段与 dg_orders.address 保持一致（recipient/phone/country/state/city/postal/line1/line2）。
"""

from src.common import db
from src.logger import logger

FIELDS = ('recipient', 'phone', 'country', 'state', 'city', 'postal', 'line1', 'line2')


def list_for_user(user_id, limit=20):
    return db.query_all(
        'SELECT * FROM dg_addresses WHERE user_id=%s ORDER BY is_default DESC, id DESC LIMIT %s',
        (user_id, int(limit)),
    )


def get(address_id, user_id):
    return db.query_one(
        'SELECT * FROM dg_addresses WHERE id=%s AND user_id=%s', (address_id, user_id)
    )


def default_for(user_id):
    return db.query_one(
        'SELECT * FROM dg_addresses WHERE user_id=%s ORDER BY is_default DESC, id DESC LIMIT 1',
        (user_id,),
    )


def _payload(data):
    return tuple((data.get(field) or '').strip()[:255] for field in FIELDS)


def create(user_id, data, make_default=False):
    count = db.query_one('SELECT COUNT(*) AS n FROM dg_addresses WHERE user_id=%s', (user_id,))
    is_default = 1 if (make_default or not count or count['n'] == 0) else 0
    if is_default:
        db.execute('UPDATE dg_addresses SET is_default=0 WHERE user_id=%s', (user_id,))
    addr_id = db.insert(
        'INSERT INTO dg_addresses (user_id, %s, is_default, created_at, updated_at) '
        'VALUES (%%s, %s, %%s, NOW(), NOW())' % (', '.join(FIELDS), ', '.join(['%s'] * len(FIELDS))),
        (user_id,) + _payload(data) + (is_default,),
    )
    logger.info('地址已保存 user=%s addr=%s default=%s', user_id, addr_id, is_default)
    return addr_id


def update(address_id, user_id, data):
    db.execute(
        'UPDATE dg_addresses SET %s, updated_at=NOW() WHERE id=%%s AND user_id=%%s'
        % ', '.join('%s=%%s' % field for field in FIELDS),
        _payload(data) + (address_id, user_id),
    )
    return True


def delete(address_id, user_id):
    db.execute('DELETE FROM dg_addresses WHERE id=%s AND user_id=%s', (address_id, user_id))
    return True


def set_default(address_id, user_id):
    db.execute('UPDATE dg_addresses SET is_default=0 WHERE user_id=%s', (user_id,))
    db.execute(
        'UPDATE dg_addresses SET is_default=1, updated_at=NOW() WHERE id=%s AND user_id=%s',
        (address_id, user_id),
    )
    return True


def to_dict(row):
    """DB 行 → 与结账页表单一致的 dict"""
    if not row:
        return None
    return {field: row.get(field) or '' for field in FIELDS}
