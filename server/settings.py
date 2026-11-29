"""설정(API 키, 모델, 하루 한도)과 AI 사용량 기록.

설정과 사용량은 config 폴더에 저장된다. API 키는 이 컴퓨터에만 저장되고 다른 곳으로 보내지지 않는다
(Claude API를 부를 때만 쓰인다).
"""

import datetime
import json
import os
import threading

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(BASE, "config")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.json")
USAGE_PATH = os.path.join(CONFIG_DIR, "usage.json")

MODELS = {
    "claude-sonnet-5-5": {"label": "Claude Sonnet 5.5 (추천)", "in": 2.00, "out": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5": {"label": "Claude Haiku 5.5 (저렴)", "in": 0.10, "out": 0.50, "cache_read": 0.01, "cache_write": 0.125},
    "claude-opus-5-5": {"label": "Claude Opus 5.5 (최고급)", "in": 4.00, "out": 20.00, "cache_read": 0.20, "cache_write": 5.00},
}

DEFAULTS = {
    "api_key": "",
    "model": "claude-sonnet-5-5",
    "daily_limit_krw": 15000,
    "krw_per_usd": 1400,
    "effort": "low",
    "mix_cheap": True,   # 섞어 쓰기: 사람이 나오지 않는 단순한 장면은 Haiku로
    # 9단계: Java 학습
    "java_on": True,
    "java_topics": ["var", "op", "if", "loop"],   # 학습 범위 (engine/javaquiz.TOPICS의 열쇠)
    "java_freq": "always",                          # always / often / sometimes — 희박한 선택지에서 문제가 나올 확률
}

_lock = threading.Lock()


def _read(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write(path, data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_settings():
    s = dict(DEFAULTS)
    s.update(_read(SETTINGS_PATH, {}))
    if s["model"] not in MODELS:
        s["model"] = DEFAULTS["model"]
    return s


def save_settings(changes):
    with _lock:
        s = load_settings()
        for k in ["api_key", "model", "daily_limit_krw", "krw_per_usd", "effort", "mix_cheap", "java_on", "java_topics", "java_freq"]:
            if k in changes and changes[k] is not None:
                s[k] = changes[k]
        from engine import javaquiz
        s["java_topics"] = [t for t in (s.get("java_topics") or []) if t in javaquiz.TOPICS] or list(DEFAULTS["java_topics"])
        if s.get("java_freq") not in javaquiz.FREQ:
            s["java_freq"] = "always"
        s["java_on"] = bool(s.get("java_on", True))
        s["daily_limit_krw"] = max(0, int(s["daily_limit_krw"]))
        s["krw_per_usd"] = max(1, int(s["krw_per_usd"]))
        if s["effort"] not in ("low", "medium", "high"):
            s["effort"] = "low"
        _write(SETTINGS_PATH, s)
        return s


def public_settings():
    s = load_settings()
    key = s["api_key"]
    return {
        "has_key": bool(key),
        "key_hint": (key[:7] + "…" + key[-4:]) if len(key) > 12 else ("설정됨" if key else ""),
        "model": s["model"],
        "models": [{"id": k, "label": v["label"]} for k, v in MODELS.items()],
        "daily_limit_krw": s["daily_limit_krw"],
        "krw_per_usd": s["krw_per_usd"],
        "effort": s["effort"],
        "mix_cheap": bool(s.get("mix_cheap", True)),
        "java_on": bool(s.get("java_on", True)),
        "java_topics": s.get("java_topics") or DEFAULTS["java_topics"],
        "java_freq": s.get("java_freq") or "always",
    }


# ---------------- 사용량 ----------------

def today():
    return datetime.date.today().isoformat()


def _day(data):
    return data.setdefault(today(), {"krw": 0.0, "calls": 0, "override": False, "warned80": False})


def cost_krw(model, usage, krw_per_usd):
    price = None
    for mid, p in MODELS.items():
        if model and model.startswith(mid):
            price = p
    price = price or MODELS["claude-sonnet-5-5"]
    usd = (
        usage.get("input_tokens", 0) * price["in"]
        + usage.get("output_tokens", 0) * price["out"]
        + usage.get("cache_read_input_tokens", 0) * price["cache_read"]
        + usage.get("cache_creation_input_tokens", 0) * price["cache_write"]
    ) / 1_000_000
    return usd * krw_per_usd


def record_usage(model, usage):
    with _lock:
        s = load_settings()
        data = _read(USAGE_PATH, {})
        d = _day(data)
        krw = cost_krw(model, usage, s["krw_per_usd"])
        d["krw"] += krw
        d["calls"] += 1
        _write(USAGE_PATH, data)
        return krw


def usage_status():
    s = load_settings()
    data = _read(USAGE_PATH, {})
    d = data.get(today(), {"krw": 0.0, "calls": 0, "override": False, "warned80": False})
    limit = s["daily_limit_krw"]
    return {
        "spent_krw": round(d["krw"]),
        "limit_krw": limit,
        "calls": d["calls"],
        "ratio": (d["krw"] / limit) if limit else 0,
        "override": d["override"],
        "warned80": d["warned80"],
        "blocked": bool(limit) and d["krw"] >= limit and not d["override"],
    }


def set_override():
    with _lock:
        data = _read(USAGE_PATH, {})
        _day(data)["override"] = True
        _write(USAGE_PATH, data)


def mark_warned80():
    with _lock:
        data = _read(USAGE_PATH, {})
        _day(data)["warned80"] = True
        _write(USAGE_PATH, data)
