# -*- coding: utf-8 -*-

"""
1688 货源的前台定价规则

背景：代购平台不能把 1688 的实时价直接透出给用户——
供应商改一次价、做个活动，前台价格就跟着跳，用户会质疑「价格怎么变了」，
而且不同用户看到的价格也不一致。所以我们把「采购成本」和「前台售价」拆成两层：

    成本（cost_cny，接口给的） → 规则 → 前台零售价（retail_usd，锁住不动）

规则参数全部在 config/settings.py（可用 DG_ 环境变量覆盖）：
    ALI1688_PRICE_MARKUP    加价率（默认 1.35，即成本上浮 35%）
    ALI1688_HANDLING_USD    固定处理费（默认 0，可当打包/人工成本）
    ALI1688_MIN_MARGIN_USD  最低毛利（默认 0.5 美元，防止低价商品亏本）
    ALI1688_CHARM_PRICING   是否凑「x.99」的价格（默认 True）

定价是纯函数，不碰网络也不碰数据库，方便单测和回溯。
"""

import math

from src.services import fx

# 与 config/settings.py 的默认值保持一致；settings 未加载时也能工作
DEFAULTS = {
    'markup': 1.35,
    'handling_usd': 0.0,
    'min_margin_usd': 0.5,
    'charm': True,
    'ship_cny': 25.0,
}


def _to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def charm_price(value):
    """
    把价格凑成「x.99」：12.34 → 12.99，12.99 → 12.99，13.00 → 13.99。

    @param {float} value - 原始价格（>=0）
    @returns {float} 两位小数的魅力价
    """
    value = max(0.0, _to_float(value))
    base = int(math.floor(value + 1e-9))
    candidate = base + 0.99
    # 12.999 这种向上取整后不能低于原值
    if candidate < value - 1e-9:
        candidate = base + 1.99
    return round(candidate, 2)


def retail_price(cost_usd, markup=None, handling_usd=None, min_margin_usd=None, charm=None):
    """
    成本价（美元）→ 前台零售价（美元）。

    计算顺序：成本 × 加价率 + 处理费 → 与「成本 + 最低毛利」取较大值 → 凑 .99。

    @param {float} cost_usd - 采购成本（美元）
    @param {float} markup - 加价率，None 用默认
    @param {float} handling_usd - 固定处理费（美元）
    @param {float} min_margin_usd - 最低毛利（美元）
    @param {bool} charm - 是否凑 .99
    @returns {float} 两位小数零售价
    """
    cost = max(0.0, _to_float(cost_usd))
    markup = _to_float(DEFAULTS['markup'] if markup is None else markup, DEFAULTS['markup'])
    handling_usd = _to_float(DEFAULTS['handling_usd'] if handling_usd is None else handling_usd)
    min_margin_usd = _to_float(DEFAULTS['min_margin_usd'] if min_margin_usd is None else min_margin_usd)
    charm = DEFAULTS['charm'] if charm is None else bool(charm)

    if markup < 1:
        markup = 1.0
    raw = cost * markup + max(0.0, handling_usd)
    floor = cost + max(0.0, min_margin_usd)
    value = max(raw, floor)
    if charm:
        return charm_price(value)
    return round(value, 2)


def quote(cost_cny, ship_cny=None, rate=None, **overrides):
    """
    一次算完「成本 / 运费 / 零售价」，写入商品快照的就是这个结果。

    @param {float} cost_cny - 采购价（人民币）
    @param {float} ship_cny - 运费（人民币），None 用默认 25
    @param {float} rate - CNY→USD 汇率，None 用 fx.usd_cny()
    @param {dict} overrides - markup / handling_usd / min_margin_usd / charm
    @returns {dict} cost_cny / cost_usd / ship_cny / ship_usd / retail_usd / margin_usd
    """
    cost_cny = max(0.0, _to_float(cost_cny))
    ship_cny = DEFAULTS['ship_cny'] if ship_cny is None else max(0.0, _to_float(ship_cny))
    rate = _to_float(rate or fx.usd_cny(), fx.DEFAULT_USD_CNY)
    if rate <= 0:
        rate = fx.DEFAULT_USD_CNY

    cost_usd = round(cost_cny / rate, 2)
    ship_usd = round(ship_cny / rate, 2)
    retail = retail_price(cost_usd, **overrides)

    return {
        'cost_cny': round(cost_cny, 2),
        'cost_usd': cost_usd,
        'ship_cny': round(ship_cny, 2),
        'ship_usd': ship_usd,
        'retail_usd': retail,
        'margin_usd': round(retail - cost_usd, 2),
        'fx_rate': rate,
    }


def lock_is_fresh(locked_at, days, now=None):
    """
    价格锁是否还在有效期内。

    @param {str|datetime} locked_at - 锁定时间（ISO 字符串或 datetime）
    @param {int} days - 有效期天数，<=0 表示永不过期
    @param {datetime} now - 当前时间，默认 utcnow
    @returns {bool}
    """
    from datetime import datetime, timedelta, timezone

    if not locked_at:
        return False
    if not days or int(days) <= 0:
        return True
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    stamp = locked_at
    if isinstance(stamp, str):
        try:
            stamp = datetime.strptime(stamp[:19], '%Y-%m-%dT%H:%M:%S')
        except ValueError:
            try:
                stamp = datetime.strptime(stamp[:19], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                return False
    if not isinstance(stamp, datetime):
        return False
    return now - stamp < timedelta(days=int(days))
