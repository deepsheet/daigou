# -*- coding: utf-8 -*-

"""公开门户：产品首页（拍照识货功能开发中，当前只做介绍页）"""

from flask import Blueprint, render_template

home_bp = Blueprint('home', __name__)


@home_bp.route('/')
def index():
    return render_template('home/landing.html')
