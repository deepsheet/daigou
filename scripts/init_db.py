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
    'dg_products',
    'dg_1688_catalog',
    'dg_orders',
    'dg_order_events',
    'dg_scans',
    'dg_favorites',
    'dg_price_alerts',
    'dg_addresses',
    'dg_feedback',
    'dg_password_resets',
    'dg_reviews',
]

DDL = """
CREATE TABLE IF NOT EXISTS dg_users (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  username VARCHAR(32) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL DEFAULT '',
  nickname VARCHAR(32) UNIQUE NOT NULL,
  avatar VARCHAR(8) NOT NULL DEFAULT '🙂',
  avatar_url VARCHAR(255) NOT NULL DEFAULT '',
  email VARCHAR(120) NULL,
  provider VARCHAR(16) NOT NULL DEFAULT 'local',
  provider_uid VARCHAR(64) NULL,
  role ENUM('admin','user') DEFAULT 'user',
  status TINYINT DEFAULT 1,
  bio VARCHAR(200) DEFAULT '',
  created_at DATETIME,
  updated_at DATETIME,
  UNIQUE KEY uniq_provider_uid (provider, provider_uid),
  UNIQUE KEY uniq_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4

CREATE TABLE IF NOT EXISTS dg_orders (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  order_no VARCHAR(32) UNIQUE NOT NULL,
  user_id INT UNSIGNED NULL,
  email VARCHAR(120) NOT NULL DEFAULT '',
  address LONGTEXT NULL,
  product_id VARCHAR(32) NOT NULL,
  title VARCHAR(255) NOT NULL,
  platform VARCHAR(16) NOT NULL DEFAULT '',
  image VARCHAR(255) NOT NULL DEFAULT '',
  price_usd DECIMAL(10,2) NOT NULL DEFAULT 0,
  ship_usd DECIMAL(10,2) NOT NULL DEFAULT 0,
  total_usd DECIMAL(10,2) NOT NULL DEFAULT 0,
  currency VARCHAR(3) NOT NULL DEFAULT 'USD',
  fx_rate DECIMAL(12,6) NOT NULL DEFAULT 1,
  total_local DECIMAL(10,2) NOT NULL DEFAULT 0,
  size_label VARCHAR(16) NOT NULL DEFAULT '',
  status VARCHAR(16) NOT NULL DEFAULT 'paid',
  status_updated_at DATETIME NULL,
  note VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME,
  paid_at DATETIME NULL,
  UNIQUE KEY uniq_order_no (order_no),
  KEY idx_email (email),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4

CREATE TABLE IF NOT EXISTS dg_products (
  id VARCHAR(32) PRIMARY KEY,
  payload LONGTEXT NOT NULL,
  created_at DATETIME,
  updated_at DATETIME
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
CREATE TABLE IF NOT EXISTS dg_order_events (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  order_no VARCHAR(32) NOT NULL,
  status VARCHAR(16) NOT NULL,
  note VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME,
  KEY idx_order (order_no),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4

CREATE TABLE IF NOT EXISTS dg_scans (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  scan_id VARCHAR(32) UNIQUE NOT NULL,
  user_id INT UNSIGNED NULL,
  mode VARCHAR(24) NOT NULL DEFAULT 'mock',
  detected LONGTEXT NULL,
  products LONGTEXT NULL,
  image VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME,
  KEY idx_user (user_id),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4

CREATE TABLE IF NOT EXISTS dg_favorites (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  product_id VARCHAR(32) NOT NULL,
  snapshot LONGTEXT NULL,
  created_at DATETIME,
  UNIQUE KEY uniq_user_product (user_id, product_id),
  KEY idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
CREATE TABLE IF NOT EXISTS dg_price_alerts (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  email VARCHAR(120) NOT NULL,
  user_id INT UNSIGNED NULL,
  product_id VARCHAR(32) NOT NULL,
  target_usd DECIMAL(10,2) NOT NULL,
  snapshot LONGTEXT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at DATETIME,
  triggered_at DATETIME NULL,
  KEY idx_status (status),
  KEY idx_email (email),
  KEY idx_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
CREATE TABLE IF NOT EXISTS dg_addresses (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  recipient VARCHAR(60) NOT NULL DEFAULT '',
  phone VARCHAR(32) NOT NULL DEFAULT '',
  country VARCHAR(2) NOT NULL DEFAULT 'US',
  state VARCHAR(60) NOT NULL DEFAULT '',
  city VARCHAR(60) NOT NULL DEFAULT '',
  postal VARCHAR(16) NOT NULL DEFAULT '',
  line1 VARCHAR(120) NOT NULL DEFAULT '',
  line2 VARCHAR(120) NOT NULL DEFAULT '',
  is_default TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME,
  updated_at DATETIME,
  KEY idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
CREATE TABLE IF NOT EXISTS dg_feedback (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  scan_id VARCHAR(32) NOT NULL DEFAULT '',
  product_id VARCHAR(32) NOT NULL DEFAULT '',
  user_id INT UNSIGNED NULL,
  reason VARCHAR(32) NOT NULL DEFAULT 'not_same',
  created_at DATETIME,
  KEY idx_scan (scan_id),
  KEY idx_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
CREATE TABLE IF NOT EXISTS dg_password_resets (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  token CHAR(43) NOT NULL,
  expires_at DATETIME NOT NULL,
  used TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME,
  UNIQUE KEY uniq_token (token),
  KEY idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
CREATE TABLE IF NOT EXISTS dg_reviews (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  product_id VARCHAR(32) NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  rating TINYINT NOT NULL DEFAULT 5,
  body VARCHAR(500) NOT NULL DEFAULT '',
  created_at DATETIME,
  UNIQUE KEY uniq_user_product (user_id, product_id),
  KEY idx_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4

CREATE TABLE IF NOT EXISTS dg_1688_catalog (
  offer_id VARCHAR(32) PRIMARY KEY,
  payload LONGTEXT NOT NULL,
  title VARCHAR(255) NOT NULL DEFAULT '',
  cost_cny DECIMAL(10,2) NOT NULL DEFAULT 0,
  retail_usd DECIMAL(10,2) NOT NULL DEFAULT 0,
  authorized TINYINT NOT NULL DEFAULT 0,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  synced_at DATETIME NULL,
  updated_at DATETIME,
  KEY idx_synced (synced_at),
  KEY idx_status_retail (status, retail_usd)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

# 老库升级：缺哪列补哪列（幂等，可重复执行）
COLUMN_MIGRATIONS = [
    ('dg_users', 'avatar_url', "ALTER TABLE dg_users ADD COLUMN avatar_url VARCHAR(255) NOT NULL DEFAULT '' AFTER avatar"),
    ('dg_users', 'email', "ALTER TABLE dg_users ADD COLUMN email VARCHAR(120) NULL AFTER avatar_url"),
    ('dg_users', 'provider', "ALTER TABLE dg_users ADD COLUMN provider VARCHAR(16) NOT NULL DEFAULT 'local' AFTER email"),
    ('dg_users', 'provider_uid', "ALTER TABLE dg_users ADD COLUMN provider_uid VARCHAR(64) NULL AFTER provider"),
]

ORDER_MIGRATIONS = [
    ('dg_orders', 'size_label',
     "ALTER TABLE dg_orders ADD COLUMN size_label VARCHAR(16) NOT NULL DEFAULT '' AFTER total_usd"),
    ('dg_orders', 'address',
     "ALTER TABLE dg_orders ADD COLUMN address LONGTEXT NULL AFTER email"),
    ('dg_orders', 'currency',
     "ALTER TABLE dg_orders ADD COLUMN currency VARCHAR(3) NOT NULL DEFAULT 'USD' AFTER total_usd"),
    ('dg_orders', 'fx_rate',
     "ALTER TABLE dg_orders ADD COLUMN fx_rate DECIMAL(12,6) NOT NULL DEFAULT 1 AFTER currency"),
    ('dg_orders', 'total_local',
     "ALTER TABLE dg_orders ADD COLUMN total_local DECIMAL(10,2) NOT NULL DEFAULT 0 AFTER fx_rate"),
    ('dg_orders', 'status_updated_at',
     "ALTER TABLE dg_orders ADD COLUMN status_updated_at DATETIME NULL AFTER status"),
]

INDEX_MIGRATIONS = [
    ('uniq_provider_uid', "ALTER TABLE dg_users ADD UNIQUE KEY uniq_provider_uid (provider, provider_uid)"),
    ('uniq_email', "ALTER TABLE dg_users ADD UNIQUE KEY uniq_email (email)"),
]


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


def _has_column(cur, table, column):
    cur.execute(
        'SELECT 1 FROM information_schema.COLUMNS '
        'WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s',
        (DATABASE, table, column),
    )
    return cur.fetchone() is not None


def _has_index(cur, index):
    cur.execute(
        'SELECT 1 FROM information_schema.STATISTICS '
        'WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND INDEX_NAME=%s',
        (DATABASE, 'dg_users', index),
    )
    return cur.fetchone() is not None


def ensure_schema(conn):
    """老库升级：Google 登录要用的列与唯一索引，缺哪补哪（幂等）"""
    added = 0
    with conn.cursor() as cur:
        for table, column, ddl in COLUMN_MIGRATIONS + ORDER_MIGRATIONS:
            if _has_column(cur, table, column):
                continue
            try:
                cur.execute(ddl)
                added += 1
                print('[ok] 补列 %s.%s' % (table, column))
            except pymysql.err.OperationalError as exc:
                print('[skip] %s.%s 未创建：%s' % (table, column, exc))

        for index, ddl in INDEX_MIGRATIONS:
            if _has_index(cur, index):
                continue
            try:
                cur.execute(ddl)
                print('[ok] 补索引 %s' % index)
            except pymysql.err.OperationalError as exc:
                # 已有重复数据时唯一索引建不上，提示人工处理（不阻断其它步骤）
                print('[skip] 索引 %s 未创建：%s' % (index, exc))
    if not added:
        print('[skip] 表结构已是最新')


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
        ensure_schema(conn)
        seed(conn)
    finally:
        conn.close()
    print('[done] 初始化完成')


if __name__ == '__main__':
    main()
