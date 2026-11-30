#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
SnapGlobal 数据库初始化（幂等）

用法：
    python3 scripts/init_db.py            # 建库建表 + 种子（可重复执行）
    python3 scripts/init_db.py --drop     # ⚠️ 先删除全部 dg_ 表再重建（数据全丢）

- 库名取 config/dbconfig.py 的 DB_CONFIG['database']（daigou）
- 所有业务表统一 dg_ 前缀
- 管理员密码取环境变量 DG_ADMIN_PASSWORD，未设置时默认 admin123456
"""

import argparse
import os
import sys

import pymysql
from pymysql.cursors import DictCursor

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from config.dbconfig import DB_CONFIG  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

DATABASE = DB_CONFIG.get('database', 'daigou')

# 建表顺序（被引用的表在前）；DROP 时逆序。新表往后追加即可
TABLES = [
    'dg_users',
]

DDL = """
CREATE TABLE IF NOT EXISTS dg_users (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  username VARCHAR(32) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL DEFAULT '',
  nickname VARCHAR(32) UNIQUE NOT NULL,
  avatar VARCHAR(8) NOT NULL DEFAULT '🙂',
  role ENUM('admin','user') DEFAULT 'user',
  status TINYINT DEFAULT 1,
  bio VARCHAR(200) DEFAULT '',
  created_at DATETIME,
  updated_at DATETIME
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


def connect(with_db=True):
    return pymysql.connect(
        host=DB_CONFIG.get('host', 'localhost'),
        port=int(DB_CONFIG.get('port', 3306)),
        user=DB_CONFIG.get('user', 'root'),
        password=DB_CONFIG.get('password', ''),
        database=DATABASE if with_db else None,
        charset=DB_CONFIG.get('charset', 'utf8mb4'),
        cursorclass=DictCursor,
        autocommit=True,
    )


def create_database():
    conn = connect(with_db=False)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'CREATE DATABASE IF NOT EXISTS `%s` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci' % DATABASE
            )
        print('[ok] 数据库 %s 就绪' % DATABASE)
    finally:
        conn.close()


def drop_tables(conn):
    with conn.cursor() as cur:
        for table in reversed(TABLES):
            cur.execute('DROP TABLE IF EXISTS %s' % table)
    print('[ok] 已删除全部 dg_ 表')


def create_tables(conn):
    # DDL 字符串用逗号拼接会麻烦，这里按 CREATE TABLE 拆分逐个执行
    statements = []
    for block in DDL.split('CREATE TABLE'):
        block = block.strip()
        if not block:
            continue
        statements.append('CREATE TABLE ' + block.strip().strip(',').strip())
    with conn.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
    print('[ok] 数据表就绪（%d 张）' % len(statements))


def seed(conn):
    admin_password = os.environ.get('DG_ADMIN_PASSWORD', 'admin123456')
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM dg_users WHERE username='admin'")
        existing = cur.fetchone()
        if existing:
            print('[skip] 管理员 admin 已存在（密码不变）')
        else:
            cur.execute(
                'INSERT INTO dg_users (username, password_hash, nickname, avatar, role, status, bio, created_at, updated_at) '
                "VALUES ('admin', %s, '管理员', '🛡️', 'admin', 1, '', NOW(), NOW())",
                (generate_password_hash(admin_password),),
            )
            print('[ok] 管理员已创建')
            if 'DG_ADMIN_PASSWORD' not in os.environ:
                print('')
                print('  ⚠️  管理员账号：admin / admin123456（默认密码）')
                print('  ⚠️  上线前请修改密码，或用环境变量 DG_ADMIN_PASSWORD 重新初始化')
                print('')


def main():
    parser = argparse.ArgumentParser(description='SnapGlobal 数据库初始化')
    parser.add_argument('--drop', action='store_true', help='先删除全部 dg_ 表再重建（危险）')
    args = parser.parse_args()

    print('==========================================')
    print('SnapGlobal 数据库初始化（库：%s，表前缀：dg_）' % DATABASE)
    print('==========================================')
    create_database()
    conn = connect()
    try:
        if args.drop:
            drop_tables(conn)
        create_tables(conn)
        seed(conn)
    finally:
        conn.close()
    print('[done] 初始化完成')


if __name__ == '__main__':
    main()
