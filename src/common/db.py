# -*- coding: utf-8 -*-

"""
pymysql 统一封装

- 请求上下文内：连接挂在 flask.g，teardown 时统一关闭（见 web_server.py）。
- 请求上下文外（后台任务等）：每次操作新建连接、用完即关。
- 默认 autocommit=True；需要多语句原子性时使用 transaction()。
- 全部使用 DictCursor，查询结果直接是 dict。

用法：
    from src.common import db
    rows = db.query_all('SELECT * FROM dg_users WHERE status=1')
    row = db.query_one('SELECT * FROM dg_users WHERE id=%s', (1,))
    db.execute('UPDATE dg_users SET bio=%s WHERE id=%s', ('x', 1))
    new_id = db.insert('INSERT INTO dg_users (username) VALUES (%s)', ('u1',))
    with db.transaction() as cur:
        cur.execute(...)
"""

from contextlib import contextmanager

import pymysql
from flask import g, has_request_context
from pymysql.cursors import DictCursor

from config.dbconfig import DB_CONFIG


def _connect():
    """新建一个数据库连接（DictCursor + autocommit）"""
    return pymysql.connect(
        host=DB_CONFIG.get('host', 'localhost'),
        port=int(DB_CONFIG.get('port', 3306)),
        user=DB_CONFIG.get('user', 'root'),
        password=DB_CONFIG.get('password', ''),
        database=DB_CONFIG.get('database', 'daigou'),
        charset=DB_CONFIG.get('charset', 'utf8mb4'),
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=5,
        init_command="SET time_zone = '+00:00'",
    )


def get_conn():
    """取当前连接：请求内复用（g 缓存），请求外新建（调用方负责关闭）"""
    if has_request_context():
        conn = getattr(g, '_dg_db_conn', None)
        if conn is None:
            conn = _connect()
            g._dg_db_conn = conn
        return conn
    return _connect()


def close_request_conn(exc=None):
    """请求结束时关闭连接（在 web_server.py 的 teardown 中调用）"""
    conn = getattr(g, '_dg_db_conn', None) if has_request_context() else None
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass
        g._dg_db_conn = None


@contextmanager
def _cursor():
    """内部游标上下文：请求内复用连接不关闭，请求外新建并关闭"""
    in_request = has_request_context()
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            yield cur
    finally:
        if not in_request:
            try:
                conn.close()
            except Exception:
                pass


def query_all(sql, args=None):
    with _cursor() as cur:
        cur.execute(sql, args)
        # pymysql 的 fetchall() 返回 tuple，统一转 list：调用方常做 reverse/append
        return list(cur.fetchall())


def query_one(sql, args=None):
    with _cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


def execute(sql, args=None):
    """执行写操作，返回受影响行数"""
    with _cursor() as cur:
        return cur.execute(sql, args)


def insert(sql, args=None):
    """执行插入，返回自增 id"""
    with _cursor() as cur:
        cur.execute(sql, args)
        return cur.lastrowid


@contextmanager
def transaction():
    """
    事务上下文：yield 原始 cursor，异常自动回滚。
    请求内连接与请求级生命周期一致；请求外新建并关闭。
    """
    in_request = has_request_context()
    conn = get_conn()
    try:
        conn.begin()
    except Exception:
        pass
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        if not in_request:
            try:
                conn.close()
            except Exception:
                pass


def get_lock(name, timeout=0):
    """获取 MySQL 命名锁（返回 1 成功），用于跨 worker 互斥"""
    row = query_one('SELECT GET_LOCK(%s, %s) AS ok', (name, timeout))
    return bool(row and row.get('ok') == 1)


def release_lock(name):
    try:
        query_one('SELECT RELEASE_LOCK(%s) AS ok', (name,))
    except Exception:
        pass
