import json
import os

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "settings.json")

DEFAULTS = {
    "stop_loss_pct": -10.0,  # 止损线，-10%（百分数，与 profit_pct 同单位）
}


def load():
    """加载配置，缺失时返回默认值。"""
    if not os.path.exists(CONFIG_FILE):
        return dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for key, val in DEFAULTS.items():
            if key not in data:
                data[key] = val
        return data
    except Exception:
        return dict(DEFAULTS)


def save(data):
    """保存配置到 JSON 文件。"""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_stop_loss():
    return load().get("stop_loss_pct", DEFAULTS["stop_loss_pct"])