# -*- coding: utf-8 -*-

"""商品评价（P2）：一个用户对一个商品一条，可修改"""

from src.common import db
from src.logger import logger


def list_for_product(product_id, limit=20):
    return db.query_all(
        'SELECT r.id, r.rating, r.body, r.created_at, u.nickname '
        'FROM dg_reviews r LEFT JOIN dg_users u ON u.id = r.user_id '
        'WHERE r.product_id=%s ORDER BY r.id DESC LIMIT %s',
        (product_id, int(limit)),
    )


def summary(product_id):
    row = db.query_one(
        'SELECT COUNT(*) AS n, COALESCE(AVG(rating), 0) AS avg FROM dg_reviews WHERE product_id=%s',
        (product_id,),
    )
    return {'count': int(row['n'] or 0), 'avg': round(float(row['avg'] or 0), 1)}


def upsert(user_id, product_id, rating, body):
    rating = max(1, min(5, int(rating)))
    body = (body or '').strip()[:500]
    db.execute(
        'INSERT INTO dg_reviews (product_id, user_id, rating, body, created_at) '
        'VALUES (%s, %s, %s, %s, NOW()) '
        'ON DUPLICATE KEY UPDATE rating=VALUES(rating), body=VALUES(body), created_at=NOW()',
        (product_id, user_id, rating, body),
    )
    logger.info('评价已保存 product=%s user=%s rating=%s', product_id, user_id, rating)


def mine(user_id, product_id):
    if not user_id:
        return None
    return db.query_one(
        'SELECT rating, body FROM dg_reviews WHERE user_id=%s AND product_id=%s',
        (user_id, product_id),
    )
