# -*- coding: utf-8 -*-

"""公开门户：深色商城风首页（海内外价对比橱窗 + 搜索 + 拍照入口）"""

from flask import Blueprint, render_template

from src.services import catalog, orders

home_bp = Blueprint('home', __name__)


@home_bp.route('/')
def index():
    rows = catalog.marketplace_feed(per_row=8)
    for row in rows:
        orders.remember(row['products'])
    return render_template('home/landing.html', rows=rows)
