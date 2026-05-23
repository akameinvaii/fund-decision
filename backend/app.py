import os
from datetime import datetime

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from data_fetcher import get_fund_name, get_fund_nav, get_fund_detail_data, get_fund_realtime_valuation
from decision_engine import analyze
from models import db, Holding, DecisionLog
import config

app = Flask(__name__)
CORS(app)

# 数据库配置
basedir = os.path.abspath(os.path.dirname(__file__))
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(basedir, 'fund_decision.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

with app.app_context():
    db.create_all()


# ==================== 内部辅助函数 ====================

def _build_response(code, profit_pct, include_warning=False):
    """构建统一的分析结果响应。"""
    nav_list = get_fund_nav(code)
    if not nav_list:
        return jsonify({"error": f"基金 {code} 未获取到净值数据"}), 404

    result = analyze(nav_list, profit_pct, stop_loss_pct=config.get_stop_loss())

    resp = {
        "code": code,
        "name": get_fund_name(code),
        "latest_nav": nav_list[-1]["nav"] if nav_list else 0,
        "profit_pct": profit_pct,
        "signal": result["signal"],
        "current_drawdown": result["current_drawdown"],
        "max_drawdown": result["max_drawdown"],
        "ma5": result["ma5"],
        "ma20": result["ma20"],
        "ma_direction": result["ma_direction"],
        "tolerance_drawdown": result["tolerance_drawdown"],
        "stop_loss_line": result["stop_loss_line"],
        "recovery_probability": result["recovery_probability"],
        "nav_data": nav_list,
    }

    if include_warning:
        resp["profit_warning"] = _check_profit_warning(result, profit_pct)

    # 记录决策日志
    try:
        log = DecisionLog(
            fund_code=code,
            signal=result["signal"],
            current_drawdown=result["current_drawdown"],
        )
        db.session.add(log)
        db.session.commit()
    except Exception:
        db.session.rollback()

    return jsonify(resp)


def _check_profit_warning(result, profit_pct):
    """利润安全垫预警。"""
    if profit_pct <= 0:
        return "当前无盈利，无需安全垫预警"
    tolerance = result["tolerance_drawdown"]
    drawdown = result["current_drawdown"]
    if result["signal"] == "止盈保护":
        return f"已触发止盈保护！当前回撤 {drawdown}% 超过容忍阈值 {tolerance}%"
    elif drawdown >= tolerance * 0.7:
        return f"利润安全垫预警：当前回撤 {drawdown}% 已接近容忍阈值 {tolerance}%，建议关注"
    else:
        return "安全"


# ==================== 主页 ====================




# ==================== 单基金诊断接口 ====================

@app.route("/api/fund/drawdown")
def fund_drawdown():
    code = request.args.get("code", "")
    profit_pct = float(request.args.get("profit", 0))
    if not code:
        return jsonify({"error": "缺少参数 code"}), 400
    return _build_response(code, profit_pct)


@app.route("/api/decision/check")
def decision_check():
    code = request.args.get("code", "")
    profit_str = request.args.get("profit", "0")
    if not code:
        return jsonify({"error": "缺少参数 code"}), 400
    try:
        profit_pct = float(profit_str)
    except ValueError:
        return jsonify({"error": "profit 参数格式错误"}), 400
    return _build_response(code, profit_pct, include_warning=True)


# ==================== 持仓 CRUD ====================

@app.route("/api/holdings", methods=["GET"])
def list_holdings():
    holdings = Holding.query.all()
    return jsonify([h.to_dict() for h in holdings])


@app.route("/api/holdings", methods=["POST"])
def add_holding():
    data = request.get_json()
    if not data:
        return jsonify({"error": "请求体为空"}), 400
    required = ["fund_code", "fund_name", "shares", "avg_cost"]
    for field in required:
        if field not in data:
            return jsonify({"error": f"缺少字段 {field}"}), 400

    holding = Holding(
        fund_code=data["fund_code"],
        fund_name=data["fund_name"],
        shares=float(data["shares"]),
        avg_cost=float(data["avg_cost"]),
        purchase_date=data.get("purchase_date", ""),
    )
    db.session.add(holding)
    db.session.commit()
    return jsonify(holding.to_dict()), 201


@app.route("/api/holdings/<int:id>", methods=["DELETE"])
def delete_holding(id):
    holding = Holding.query.get(id)
    if not holding:
        return jsonify({"error": "持仓不存在"}), 404
    db.session.delete(holding)
    db.session.commit()
    return jsonify({"message": "已删除"})


@app.route("/api/holdings/<int:id>", methods=["PUT"])
def update_holding(id):
    holding = Holding.query.get(id)
    if not holding:
        return jsonify({"error": "持仓不存在"}), 404
    data = request.get_json()
    if not data:
        return jsonify({"error": "请求体为空"}), 400
    for field in ["fund_code", "fund_name", "shares", "avg_cost"]:
        if field in data:
            setattr(holding, field, data[field])
    if "purchase_date" in data:
        holding.purchase_date = data["purchase_date"]
    db.session.commit()
    return jsonify(holding.to_dict())


def _get_daily_change(code, nav_list):
    """获取今日涨跌幅：优先用历史净值计算，兜底用实时估值。"""
    # 优先用最近两个交易日的净值计算（准确值）
    if nav_list and len(nav_list) >= 2:
        prev_nav = nav_list[-2]["nav"]
        latest_nav = nav_list[-1]["nav"]
        if prev_nav > 0:
            return round((latest_nav - prev_nav) / prev_nav * 100, 2)
    # 兜底：实时估值（估算值）
    realtime = get_fund_realtime_valuation(code)
    if realtime.get("gszzl"):
        try:
            return float(realtime["gszzl"])
        except (ValueError, TypeError):
            pass
    return 0


# ==================== 系统配置 ====================

@app.route("/api/config", methods=["GET"])
def get_config():
    return jsonify(config.load())


@app.route("/api/config", methods=["PUT"])
def update_config():
    data = request.get_json()
    if not data:
        return jsonify({"error": "请求体为空"}), 400
    current = config.load()
    if "stop_loss_pct" in data:
        current["stop_loss_pct"] = data["stop_loss_pct"]
    config.save(current)
    return jsonify(current)


# ==================== 组合分析 ====================

@app.route("/api/portfolio/analysis")
def portfolio_analysis():
    holdings = Holding.query.all()
    if not holdings:
        return jsonify({
            "holdings": [],
            "summary": {
                "total_market_value": 0,
                "total_cost": 0,
                "total_profit": 0,
                "total_profit_pct": 0,
                "portfolio_drawdown": 0,
                "portfolio_peak": 0,
            },
        })

    fund_list = []
    total_cost = 0
    total_market_value = 0

    for h in holdings:
        nav_list = get_fund_nav(h.fund_code)
        latest_nav = nav_list[-1]["nav"] if nav_list else 0
        market_value = latest_nav * h.shares
        cost = h.avg_cost * h.shares
        profit = market_value - cost
        profit_pct = (profit / cost * 100) if cost > 0 else 0

        # 今日涨跌幅
        daily_change = _get_daily_change(h.fund_code, nav_list)

        # 调用决策引擎
        decision_result = analyze(nav_list, profit_pct, stop_loss_pct=config.get_stop_loss()) if nav_list else {"signal": "持有"}

        fund_list.append({
            "id": h.id,
            "fund_code": h.fund_code,
            "fund_name": h.fund_name,
            "shares": h.shares,
            "avg_cost": h.avg_cost,
            "latest_nav": latest_nav,
            "market_value": round(market_value, 2),
            "profit": round(profit, 2),
            "profit_pct": round(profit_pct, 2),
            "signal": decision_result["signal"],
            "current_drawdown": decision_result.get("current_drawdown", 0),
            "ma_direction": decision_result.get("ma_direction", "走平"),
            "daily_change_pct": daily_change,
        })

        total_cost += cost
        total_market_value += market_value

    total_profit = total_market_value - total_cost
    total_profit_pct = (total_profit / total_cost * 100) if total_cost > 0 else 0

    # 计算组合回撤：基于各基金历史净值加权组合曲线
    portfolio_drawdown, portfolio_peak = _calc_portfolio_drawdown(holdings)

    return jsonify({
        "holdings": fund_list,
        "summary": {
            "total_market_value": round(total_market_value, 2),
            "total_cost": round(total_cost, 2),
            "total_profit": round(total_profit, 2),
            "total_profit_pct": round(total_profit_pct, 2),
            "portfolio_drawdown": portfolio_drawdown,
            "portfolio_peak": portfolio_peak,
        },
    })


def _calc_portfolio_drawdown(holdings):
    """根据所有持仓基金的近期净值计算组合回撤。"""
    try:
        from collections import defaultdict

        fund_navs = {}
        for h in holdings:
            navs = get_fund_nav(h.fund_code)
            if navs:
                fund_navs[h.fund_code] = navs

        if not fund_navs:
            return 0, 0

        # 按日期汇总组合市值
        date_values = defaultdict(float)
        for h in holdings:
            navs = fund_navs.get(h.fund_code)
            if not navs:
                continue
            for item in navs:
                date_values[item["date"]] += item["nav"] * h.shares

        if not date_values:
            return 0, 0

        sorted_dates = sorted(date_values.keys())
        values = [date_values[d] for d in sorted_dates]

        peak = max(values)
        current = values[-1] if values else 0
        drawdown = round((peak - current) / peak * 100, 2) if peak > 0 else 0
        return drawdown, round(peak, 2)
    except Exception:
        return 0, 0


# ==================== 组合历史净值曲线 ====================

@app.route("/api/portfolio/history")
def portfolio_history():
    holdings = Holding.query.all()
    if not holdings:
        return jsonify({"dates": [], "values": []})

    from collections import defaultdict

    fund_navs = {}
    for h in holdings:
        navs = get_fund_nav(h.fund_code)
        if navs:
            fund_navs[h.fund_code] = navs

    if not fund_navs:
        return jsonify({"dates": [], "values": []})

    # 按日期汇总组合市值
    date_values = defaultdict(float)
    for h in holdings:
        navs = fund_navs.get(h.fund_code)
        if not navs:
            continue
        for item in navs:
            date_values[item["date"]] += item["nav"] * h.shares

    sorted_dates = sorted(date_values.keys())
    values = [round(date_values[d], 2) for d in sorted_dates]

    return jsonify({"dates": sorted_dates, "values": values})


# ==================== 基金详情 ====================

@app.route("/api/fund/detail")
def fund_detail():
    code = request.args.get("code", "")
    if not code:
        return jsonify({"error": "缺少参数 code"}), 400
    return jsonify(get_fund_detail_data(code))


# ==================== 启动 ====================

# ==================== 前端静态文件托管（生产模式） ====================

static_dir = os.path.join(os.path.dirname(__file__), "static")


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path and os.path.isfile(os.path.join(static_dir, path)):
        return send_from_directory(static_dir, path)
    return send_from_directory(static_dir, "index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)