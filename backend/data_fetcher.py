import json
import re
from datetime import datetime, timedelta

import akshare as ak
import requests


def get_fund_nav(code):
    """
    获取指定基金的近3年单位净值历史数据。

    Args:
        code: 基金代码，如 "000001"

    Returns:
        list[dict]: 净值列表，每项包含 "date"（日期）和 "nav"（累计净值）
        获取失败时返回空列表
    """
    try:
        df = ak.fund_open_fund_info_em(
            symbol=code, indicator="单位净值走势"
        )
        if df is None or df.empty:
            print(f"[get_fund_nav] 基金 {code} 未获取到净值数据")
            return []

        cutoff = datetime.now() - timedelta(days=365 * 3)
        records = df.to_dict(orient="records")
        result = []
        for r in records:
            date_str = str(r.get("净值日期", ""))
            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            except ValueError:
                continue
            if date_obj < cutoff:
                continue
            nav_val = float(r.get("单位净值", 0.0))
            result.append(
                {
                    "date": date_str,
                    "nav": nav_val,
                }
            )
        return result
    except Exception as e:
        print(f"[get_fund_nav] 获取基金 {code} 净值失败: {e}")
        return []


def get_fund_realtime_valuation(code):
    """
    通过天天基金实时估值接口获取实时估值。

    Args:
        code: 基金代码，如 "000001"

    Returns:
        dict: {"gztime": "估值时间", "gszzl": "估算增长率"}
        获取失败时返回空 dict
    """
    url = f"http://fundgz.1234567.com.cn/js/{code}.js"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        text = resp.text

        match = re.search(r"jsonpgz\((.+?)\)", text, re.S)
        if not match:
            print(f"[get_fund_realtime_valuation] 基金 {code} 返回数据格式异常")
            return {}

        data = json.loads(match.group(1))
        return {
            "gztime": data.get("gztime", ""),
            "gszzl": data.get("gszzl", ""),
        }
    except Exception as e:
        print(f"[get_fund_realtime_valuation] 获取基金 {code} 实时估值失败: {e}")
        return {}


def get_fund_name(code):
    """通过实时估值接口或 akshare 全局列表获取基金名称。"""
    # 优先用实时估值接口（快）
    url = f"http://fundgz.1234567.com.cn/js/{code}.js"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        match = re.search(r"jsonpgz\((.+?)\)", resp.text, re.S)
        if match:
            data = json.loads(match.group(1))
            name = data.get("name", "")
            if name:
                return name
    except Exception:
        pass

    # 实时接口失败，用 akshare 全量基金列表（含 QDII 基金）
    try:
        df = _get_fund_name_map()
        name = df.get(code, "")
        if name:
            return name
    except Exception:
        pass

    return code


# 缓存全量基金名称映射
_fund_name_map = None


def _get_fund_name_map():
    global _fund_name_map
    if _fund_name_map is None:
        import akshare as ak
        df = ak.fund_name_em()
        _fund_name_map = dict(zip(df["基金代码"], df["基金简称"]))
    return _fund_name_map


def get_fund_detail_data(code):
    """
    获取基金详细数据：历史复权净值、日涨跌幅、52周高低、最大/当前回撤。

    Returns:
        dict: {
            "name": 基金名称,
            "code": 基金代码,
            "latest_nav": 最新复权净值,
            "nav_list": 历史复权净值列表,
            "daily_change_pct": 日涨跌幅(%),
            "price_type": "realtime" | "historical",
            "high_52w": 近一年最高净值,
            "low_52w": 近一年最低净值,
            "max_drawdown_1y": 近一年最大回撤(%),
            "current_drawdown": 当前回撤(%),
        }
    """
    name = get_fund_name(code)
    nav_list = get_fund_nav(code)

    if not nav_list:
        return {
            "name": name,
            "code": code,
            "latest_nav": 0,
            "nav_list": [],
            "daily_change_pct": 0,
            "price_type": "unavailable",
            "high_52w": 0,
            "low_52w": 0,
            "max_drawdown_1y": 0,
            "current_drawdown": 0,
        }

    latest_nav = nav_list[-1]["nav"]

    # 日涨跌幅：优先实时估值
    daily_change_pct = 0
    price_type = "historical"
    valuation = get_fund_realtime_valuation(code)
    if valuation and valuation.get("gszzl"):
        try:
            daily_change_pct = float(valuation["gszzl"])
            price_type = "realtime"
        except (ValueError, TypeError):
            pass

    # 如果实时估值不可用，用最近两日净值计算
    if price_type != "realtime" and len(nav_list) >= 2:
        prev_nav = nav_list[-2]["nav"]
        if prev_nav > 0:
            daily_change_pct = round((latest_nav - prev_nav) / prev_nav * 100, 2)
            price_type = "historical"
    else:
        daily_change_pct = round(daily_change_pct, 2)

    # 近一年高/低点
    one_year_ago = datetime.now() - timedelta(days=365)
    year_navs = [item["nav"] for item in nav_list
                 if datetime.strptime(item["date"], "%Y-%m-%d") >= one_year_ago]
    # 如果数据不足一年，就用全部
    if not year_navs:
        year_navs = [item["nav"] for item in nav_list]

    high_52w = round(max(year_navs), 4)
    low_52w = round(min(year_navs), 4)

    # 当前回撤
    peak = max(year_navs)
    current_drawdown = round((peak - latest_nav) / peak * 100, 2) if peak > 0 else 0

    # 近一年最大回撤
    max_drawdown_1y = 0.0
    peak_val = year_navs[0]
    for n in year_navs:
        if n > peak_val:
            peak_val = n
        dd = (peak_val - n) / peak_val * 100
        if dd > max_drawdown_1y:
            max_drawdown_1y = dd
    max_drawdown_1y = round(max_drawdown_1y, 2)

    return {
        "name": name,
        "code": code,
        "latest_nav": latest_nav,
        "nav_list": nav_list,
        "daily_change_pct": daily_change_pct,
        "price_type": price_type,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "max_drawdown_1y": max_drawdown_1y,
        "current_drawdown": current_drawdown,
    }