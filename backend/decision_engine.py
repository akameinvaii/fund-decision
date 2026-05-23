def _calc_ma20_direction(navs):
    """计算20日均线方向。"""
    if len(navs) < 21:
        return "走平"  # 数据不足，无法判断方向

    cur_ma20 = sum(navs[-20:]) / 20
    prev_ma20 = sum(navs[-21:-1]) / 20

    if cur_ma20 > prev_ma20 * 1.001:
        return "向上"
    elif cur_ma20 < prev_ma20 * 0.999:
        return "向下"
    else:
        return "走平"


def _calc_max_drawdown(navs):
    """计算历史最大回撤。"""
    if not navs:
        return 0.0
    peak = navs[0]
    max_dd = 0.0
    for n in navs:
        if n > peak:
            peak = n
        dd = (peak - n) / peak
        if dd > max_dd:
            max_dd = dd
    return round(max_dd * 100, 2)


def _calc_current_drawdown(navs):
    """计算当前回撤（从历史净值最高点算）。"""
    if not navs:
        return 0.0
    peak = max(navs)
    current = navs[-1]
    return round((peak - current) / peak * 100, 2)


def _calc_recovery_probability(navs, current_drawdown):
    """
    计算历史上类似回撤后5日上涨概率。
    遍历历史每一天，找到回撤 >= 当前回撤的事件，统计其后第5个交易日是否上涨。
    """
    if not navs or len(navs) < 7:
        return None

    events = 0
    recovered = 0

    for i in range(len(navs)):
        # 需要至少还有5个交易日数据
        if i + 5 >= len(navs):
            break

        # 计算第 i 天的回撤
        peak_before = max(navs[: i + 1])
        dd = (peak_before - navs[i]) / peak_before * 100

        # 回撤幅度 >= 当前回撤
        if dd >= current_drawdown:
            events += 1
            # 5个交易日后净值是否高于当天净值
            if navs[i + 5] > navs[i]:
                recovered += 1

    if events == 0:
        return None

    return round(recovered / events * 100, 1)


def analyze(nav_list, current_profit_pct, stop_loss_pct=-10.0):
    """
    根据净值数据和当前收益率给出买卖信号。

    Args:
        nav_list: list[dict], 每项包含 "date"（日期）和 "nav"（单位净值），按日期升序排列
        current_profit_pct: float, 当前盈利百分比，如 15.0 表示盈利 15%
        stop_loss_pct: float, 止损线，默认 -10.0（即 -10%），当盈利低于此值时触发止损保护

    Returns:
        dict: {
            "signal": "持有" | "卖出信号" | "止损保护" | "止盈保护",
            "current_drawdown": float,   # 当前回撤（%）
            "max_drawdown": float,       # 历史最大回撤（%）
            "ma5": float,                # 5日均线值
            "ma20": float,               # 20日均线值
            "ma_direction": "向上" | "向下" | "走平",
            "tolerance_drawdown": float, # 当前容忍回撤（%）
            "stop_loss_line": float,     # 止损线（%）
            "recovery_probability": float | None,  # 类似回撤后5日上涨概率（%）
        }
    """
    if not nav_list or len(nav_list) < 2:
        return {
            "signal": "持有",
            "current_drawdown": 0.0,
            "max_drawdown": 0.0,
            "ma5": 0.0,
            "ma20": 0.0,
            "ma_direction": "走平",
            "tolerance_drawdown": 10.0,
            "stop_loss_line": stop_loss_pct,
            "recovery_probability": None,
        }

    navs = [item["nav"] for item in nav_list]
    latest_nav = navs[-1]

    # 计算均线
    window5 = min(5, len(navs))
    ma5 = round(sum(navs[-window5:]) / window5, 4)

    window20 = min(20, len(navs))
    ma20 = round(sum(navs[-window20:]) / window20, 4)

    # 判断均线方向
    ma_direction = _calc_ma20_direction(navs)

    # 计算回撤
    current_drawdown = _calc_current_drawdown(navs)
    max_drawdown = _calc_max_drawdown(navs)

    # 动态回撤容忍阈值
    if current_profit_pct < 10:
        tolerance_drawdown = 10.0
    elif current_profit_pct <= 30:
        tolerance_drawdown = 10.0
    else:
        tolerance_drawdown = 15.0

    # 判断信号（优先级：趋势卖出 > 止损保护 > 止盈保护 > 持有）
    if latest_nav < ma20 and ma_direction == "向下":
        signal = "卖出信号"
    elif current_profit_pct <= stop_loss_pct:
        signal = "止损保护"
    elif current_drawdown >= tolerance_drawdown:
        signal = "止盈保护"
    else:
        signal = "持有"

    return {
        "signal": signal,
        "current_drawdown": current_drawdown,
        "max_drawdown": max_drawdown,
        "ma5": ma5,
        "ma20": ma20,
        "ma_direction": ma_direction,
        "tolerance_drawdown": tolerance_drawdown,
        "stop_loss_line": stop_loss_pct,
        "recovery_probability": _calc_recovery_probability(navs, current_drawdown),
    }