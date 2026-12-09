# app.py — Калькулятор опционов QCKSLVR TRADING (единый файл)
from __future__ import annotations
import math, re, time, uuid, json, hashlib, urllib3
from datetime import datetime, date, timedelta
from pathlib import Path
from urllib.parse import quote
import numpy as np
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from requests.adapters import HTTPAdapter, Retry
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ============================ КОНСТАНТЫ ============================
API_BASE_URL = "https://iss.moex.com/iss/apps/option-calc/v1"
SHEET_ID = "1cHQnG1M7gQI5BpL9W0ijWgK-AI38NleQW_DOxccLDm0"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
COMMISSIONS_OPT_URL = (
    f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq"
    f"?tqx=out:csv&sheet={quote('Комиссии опционов')}"
)

ASSET_TYPE_MAP = {
    "Фьючерс": "futures", "Акция": "share", "Валюта": "currency",
    "Товар": "commodity", "Индекс": "index",
}
CAT_OPTIONS = ["Акция", "Фьючерс", "Валюта", "Товар", "Индекс"]

_SHARE_TO_FUTURE_ALIAS = {
    "GAZP": "GAZR", "SBER": "SBRF", "SBERP": "SBPR",
    "MTSS": "MTSI", "SNGS": "SNGR", "SNGSP": "SNGP", "TRNFP": "TRNF",
}
_UI_TO_ASSET_TYPES = {
    "Акция":   [("share",     None)],
    "Фьючерс": [("futures",   None)],
    "Индекс":  [("index",     None), ("futures", "index")],
    "Валюта":  [("currency",  None), ("futures", "currency")],
    "Товар":   [("commodity", None), ("futures", "commodity")],
}

DIR_EMOJI = {"LONG": "🟩", "SHORT": "🟥"}
ZONE_EMOJI = {1: "1️⃣", 2: "2️⃣", 3: "3️⃣"}
BELL = "🔔"
ZONE_LABEL = {1: ("Зона 1", "оптимальная"), 2: ("Зона 2", "повышенный риск"),
              3: ("Зона 3", "высокий риск")}
MOVE_CLASSES = {"Зигзаг": "move-zigzag", "Тенденция": "move-trend", "Волна": "move-wave"}

OPTION_STRATEGY = {
    ("LONG", 1): ("+C / −P", "Покупка Call / Продажа Put"),
    ("LONG", 2): ("+C×0.5 / −P×0.5", "Покупка Call / Продажа Put (×0.5)"),
    ("LONG", 3): ("−C / +P", "Продажа Call / Покупка Put (фиксация)"),
    ("SHORT", 1): ("+P / −C", "Покупка Put / Продажа Call"),
    ("SHORT", 2): ("+P×0.5 / −C×0.5", "Покупка Put / Продажа Call (×0.5)"),
    ("SHORT", 3): ("−P / +C", "Продажа Put / Покупка Call (фиксация)"),
}

MOEX_INSTRUMENTS = {
    "Индексы": {"RTS": ("Индекс", "РТС"), "MIX": ("Индекс", "МосБиржи"),
                "RVI": ("Индекс", "RVI"), "RGBI": ("Индекс", "RGBI")},
    "Акции": {"GAZP": ("Акция", "Газпром"), "SBER": ("Акция", "Сбер о.с."),
              "SBERP": ("Акция", "Сбер п.с."), "LKOH": ("Акция", "ЛУКОЙЛ"),
              "ROSN": ("Акция", "Роснефть"), "NOTK": ("Акция", "НОВАТЭК"),
              "TATN": ("Акция", "Татнефть"), "SNGSP": ("Акция", "Сургут п.с."),
              "MTSS": ("Акция", "МТС"), "MGNT": ("Акция", "Магнит"),
              "GMKN": ("Акция", "Норникель"), "NLMK": ("Акция", "НЛМК"),
              "CHMF": ("Акция", "Северсталь"), "ALRS": ("Акция", "АЛРОСА"),
              "VTBR": ("Акция", "ВТБ"), "MOEX": ("Акция", "МосБиржа"),
              "PLZL": ("Акция", "Полюс"), "YDEX": ("Акция", "Яндекс")},
    "Фьючерсы": {"Si": ("Фьючерс", "USD/RUB"), "Eu": ("Фьючерс", "EUR/RUB"),
                 "CNY": ("Фьючерс", "CNY/RUB"), "BR": ("Фьючерс", "Brent"),
                 "GOLD": ("Фьючерс", "Золото"), "RTS": ("Фьючерс", "РТС"),
                 "MIX": ("Фьючерс", "МосБиржи")},
    "Валюты": {"Si": ("Валюта", "USD/RUB"), "Eu": ("Валюта", "EUR/RUB")},
    "Товары": {"BR": ("Товар", "Brent"), "GOLD": ("Товар", "Золото")},
}

DEFAULT_COMM_FIXED = 0.5
DEFAULT_COMM_PCT = 3.0
DEFAULT_COMM_MIN = 0.01
LOT_SIZES = {"Акция": 1, "Фьючерс": 1, "Валюта": 1, "Товар": 1, "Индекс": 1, "Опцион": 1}

TF_DISPLAY_OPTIONS = [
    {"code": "D",   "interval": 24, "days": 365, "label": "Дневной"},
    {"code": "H1",  "interval": 60, "days": 90,  "label": "1 час"},
    {"code": "M10", "interval": 10, "days": 7,   "label": "10 минут"},
]
TF_CODES = [t["code"] for t in TF_DISPLAY_OPTIONS]
TF_LABELS_MAP = {t["code"]: t["label"] for t in TF_DISPLAY_OPTIONS}
TF_PARAMS_MAP = {t["code"]: (t["interval"], t["days"]) for t in TF_DISPLAY_OPTIONS}

_TF_TO_ANOMALY = {"D": "D1", "H1": "H1", "M10": "M10"}

# ============================ УТИЛИТЫ ============================
def parse_number(val):
    if val is None: return None
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "—", "-"}: return None
    s = re.sub(r"[^\d,.\-+]", "", s)
    if not s or s in {"-", "+", ".", ","}: return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try: v = float(s)
    except ValueError: return None
    return v if math.isfinite(v) else None

def normalize_move(val):
    if val is None: return None
    s = str(val).strip().lower()
    if not s or s in {"nan", "none", "—", "-", "нет"}: return None
    if "зигзаг" in s or "zigzag" in s: return "Зигзаг"
    if "тенденц" in s or "trend" in s: return "Тенденция"
    if "волн" in s or "wave" in s: return "Волна"
    return None

def normalize_direction(d):
    if d == "BULL": return "LONG"
    if d == "BEAR": return "SHORT"
    return d

def fmt_px(v, decimals=2):
    try: v = float(v)
    except (TypeError, ValueError): return "—"
    if not math.isfinite(v): return "—"
    d = max(0, min(int(decimals), 8))
    return f"{v:.{d}f}".replace(".", ",")

def fmt_n(v, decimals=0):
    try: v = float(v)
    except (TypeError, ValueError): return "—"
    if not math.isfinite(v): return "—"
    d = max(0, min(int(decimals), 6))
    s = f"{v:.{d}f}"
    if "." in s: s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")

def fmt_clock(ts):
    if not ts: return "—"
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")

def move_tag_html(move):
    if not move or move not in MOVE_CLASSES: return ""
    return f'<span class="move-tag {MOVE_CLASSES[move]}">{move}</span>'

def _norm(s):
    return re.sub(r"\s+", " ", str(s or "").strip().lower())

def _get_engine_market(asset_type_ui):
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"): return "futures", "forts"
    if asset_type_ui == "Индекс": return "stock", "index"
    return "stock", "shares"

def resolve_canonical_asset_code(user_input, asset_type_ui=None):
    if not user_input: return user_input
    s = user_input.strip()
    if not s: return s
    s_upper = s.upper()
    if asset_type_ui and asset_type_ui in MOEX_INSTRUMENTS:
        for code in MOEX_INSTRUMENTS[asset_type_ui].keys():
            if code.upper() == s_upper: return code
        return s_upper
    for cat_items in MOEX_INSTRUMENTS.values():
        for code in cat_items.keys():
            if code.upper() == s_upper: return code
    return s_upper

def resolve_underlying_secid(asset_code, asset_type_ui):
    if asset_type_ui == "Акция": return asset_code.upper()
    if asset_type_ui == "Индекс":
        return {"RTS": "RTSI", "MIX": "IMOEX"}.get(asset_code.upper(), asset_code.upper())
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        url = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
        data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities"}, timeout=20)
        if data is None: return None
        try:
            cols = data["securities"]["columns"]
            rows = data["securities"]["data"]
            df = pd.DataFrame(rows, columns=cols)
            if "ASSETCODE" not in df.columns: return None
            df = df[df["ASSETCODE"] == asset_code.upper()]
            if df.empty: return None
            today_str = date.today().isoformat()
            if "LASTTRADEDATE" in df.columns:
                df_live = df[df["LASTTRADEDATE"] >= today_str]
                df = df_live if not df_live.empty else df
                df = df.dropna(subset=["LASTTRADEDATE"]).sort_values("LASTTRADEDATE")
            return df.iloc[0]["SECID"] if not df.empty else None
        except Exception: return None
    return asset_code.upper()

def expiry_marker(expiry_str):
    try: d = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    except Exception: return "⚪"
    today = date.today()
    mon = today - timedelta(days=today.weekday())
    if d <= mon + timedelta(days=13): return "🔴"
    if d <= mon + timedelta(days=20): return "🔵"
    return "🟢"

def format_series_label(expiry_str):
    try:
        d = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        return f"{expiry_marker(expiry_str)} {d.strftime('%d.%m.%Y')}"
    except Exception: return f"⚪ {expiry_str}"

def _new_position_id():
    return uuid.uuid4().hex[:8]

def _fmt_strike(k, asset_type=None):
    if k is None: return "—"
    try: kf = float(k)
    except (TypeError, ValueError): return str(k)
    if asset_type == "Валюта": return f"{kf:.1f}"
    if kf.is_integer(): return f"{int(kf)}"
    return f"{kf:.2f}"

def _nearest_strike(strikes, level):
    if level is None or not strikes: return None
    return min(strikes, key=lambda s: abs(float(s) - float(level)))

# ============================ HTTP-КЛИЕНТ ISS ============================
@st.cache_resource(show_spinner=False)
def _session():
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": "moex-options-desk/1.0", "Accept": "application/json, */*"})
    s.mount("https://", HTTPAdapter(
        max_retries=Retry(total=3, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504)),
        pool_maxsize=8))
    return s

def iss_get(url, params=None, timeout=20):
    for attempt in range(3):
        try:
            r = _session().get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException:
            if attempt == 2: return None
            time.sleep(0.7 * (attempt + 1))
    return None

def iss_get_json(url, params=None, timeout=20):
    r = iss_get(url, params=params, timeout=timeout)
    if r is None: return None
    try: return r.json()
    except Exception: return None

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_all_moex_tickers():
    url = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities"}, timeout=20)
    if data is None: return []
    try:
        cols = data["securities"]["columns"]
        rows = data["securities"]["data"]
        df = pd.DataFrame(rows, columns=cols)
        if "ASSETCODE" in df.columns:
            tickers = df["ASSETCODE"].dropna().astype(str).unique().tolist()
            return sorted([t.upper() for t in tickers if t])
    except Exception:
        pass
    return []

# ============================ G-КРИВАЯ (БЕЗРИСКОВАЯ СТАВКА) ============================
@st.cache_data(ttl=600, show_spinner=False)
def fetch_g_curve_params():
    url = "https://iss.moex.com/iss/engines/stock/zcyc/securities.json"
    data = iss_get_json(url, timeout=15)
    if data is None: return None
    params = data.get('params', {})
    columns = params.get('columns', [])
    values = params.get('data', [])
    if not columns or not values: return None
    df = pd.DataFrame(values, columns=columns)
    row = df.iloc[0]
    try:
        return {'beta0': float(row['B1']), 'beta1': float(row['B2']),
                'beta2': float(row['B3']), 'tau': float(row['T1']),
                'g': [float(row[f'G{i}']) for i in range(1, 10)]}
    except Exception:
        return None

_GC_A = [0.0, 0.4, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0, 21.0]
_GC_B = [0.4, 0.6, 1.0, 1.6, 2.4, 4.0, 6.4, 9.6, 16.0]

def g_curve_yield(t_years: float, p: dict):
    if p is None or t_years <= 0: return None
    b0, b1, b2, tau = p['beta0'], p['beta1'], p['beta2'], p['tau']
    g = p['g']
    if tau <= 0: tau = 1.0
    exp_term = math.exp(-t_years / tau)
    frac = (1 - exp_term) * tau / t_years
    term1 = b0
    term2 = b1 * frac
    term3 = b2 * (frac - exp_term)
    term4 = 0.0
    for i in range(9):
        if _GC_B[i] != 0:
            term4 += g[i] * math.exp(-((t_years - _GC_A[i]) ** 2) / (_GC_B[i] ** 2))
    raw = term1 + term2 + term3 + term4
    rate_pct = raw / 10000.0
    if rate_pct < 0.5 or rate_pct > 50:
        rate_pct = raw / 100.0 if raw > 100 else raw
    return rate_pct

def get_risk_free_rate_for_expiry(expiry_str: str, current_str: str = None):
    params = fetch_g_curve_params()
    if params is None: return None
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        cur_date = (datetime.strptime(current_str, "%Y-%m-%d").date()
                    if current_str else date.today())
        days = (exp_date - cur_date).days
        if days <= 0: return None
        return round(g_curve_yield(days / 365.0, params), 4)
    except Exception:
        return None

# ============================ ДИВИДЕНДЫ (SMART-LAB) ============================
@st.cache_data(ttl=21600, show_spinner=False)
def fetch_dividends_smartlab() -> pd.DataFrame:
    url = "https://smart-lab.ru/dividends/index/order_by_ticker/desc/"
    headers = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0 Safari/537.36")}
    try:
        r = requests.get(url, headers=headers, timeout=20)
        r.raise_for_status()
    except Exception:
        return pd.DataFrame(columns=["ticker", "dividend_rub", "record_date", "stock_price"])
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', r.text, flags=re.DOTALL | re.IGNORECASE)
    records = []
    for row_html in rows:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row_html, flags=re.DOTALL | re.IGNORECASE)
        if len(cells) < 10: continue
        clean = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
        ticker = clean[1].upper() if len(clean) > 1 else ""
        if not ticker or not re.match(r'^[A-Z0-9]+$', ticker): continue
        try:
            dividend = float(clean[3].replace(",", ".").replace(" ", ""))
        except Exception:
            continue
        date_str = None
        for idx in (7, 6, 8):
            if idx < len(clean) and re.match(r'\d{2}\.\d{2}\.\d{4}', clean[idx]):
                date_str = clean[idx]
                break
        if not date_str: continue
        try:
            record_date = datetime.strptime(date_str, "%d.%m.%Y").date()
        except Exception:
            continue
        stock_price = None
        try:
            price_str = clean[9].replace(",", ".").replace(" ", "").replace("₽", "")
            stock_price = float(price_str)
        except Exception:
            pass
        records.append({"ticker": ticker, "dividend_rub": dividend,
                        "record_date": record_date, "stock_price": stock_price})
    return pd.DataFrame(records)

def get_dividend_yield_for_ticker(ticker: str, expiry_str: str):
    df = fetch_dividends_smartlab()
    if df.empty: return None, None, None
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    except Exception:
        return None, None, None
    candidates = df[
        (df["ticker"] == ticker.upper())
        & (df["record_date"] <= exp_date)
        & (df["record_date"] >= date.today())
    ]
    if candidates.empty: return None, None, None
    row = candidates.sort_values("record_date").iloc[0]
    div = float(row["dividend_rub"])
    price = row["stock_price"]
    if price is None or price <= 0: return None, None, None
    return div / price, float(price), row["record_date"]

# ============================ РЕЗОЛВЕР КОДОВ ============================
_OPTION_CALC_ASSETS = None
_OPTION_CALC_ASSETS_TS = 0.0

def _load_option_calc_assets():
    global _OPTION_CALC_ASSETS, _OPTION_CALC_ASSETS_TS
    now = time.time()
    if _OPTION_CALC_ASSETS is not None and (now - _OPTION_CALC_ASSETS_TS) < 21600:
        return _OPTION_CALC_ASSETS
    data = iss_get_json(f"{API_BASE_URL}/assets", timeout=15)
    if isinstance(data, list):
        _OPTION_CALC_ASSETS = data
        _OPTION_CALC_ASSETS_TS = now
        return _OPTION_CALC_ASSETS or []
    _OPTION_CALC_ASSETS = None
    _OPTION_CALC_ASSETS_TS = 0.0
    return []

def resolve_option_calc_code(asset_input, asset_type_ui):
    ticker = (asset_input or "").strip().upper()
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    if not ticker: return ticker, moex_type
    if asset_type_ui == "Индекс" and ticker == "RTSI": ticker = "RTS"
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(ticker)
        if alias: ticker = alias
    assets = _load_option_calc_assets()
    if assets:
        wanted = _UI_TO_ASSET_TYPES.get(asset_type_ui, [(moex_type, None)])
        supported = {(a.get("asset_code"), a.get("asset_type"), a.get("asset_subtype")) for a in assets}
        for atype, sub in wanted:
            if (ticker, atype, sub) in supported: return ticker, atype
        for atype, _sub in wanted:
            for a in assets:
                if a.get("asset_code") == ticker and a.get("asset_type") == atype:
                    return ticker, atype
    return ticker, moex_type

def _asset_code_candidates(asset, asset_type_ui):
    s_upper = (asset or "").strip().upper()
    code, _ = resolve_option_calc_code(asset, asset_type_ui)
    cands = [code] if code else []
    if s_upper and s_upper not in cands: cands.append(s_upper)
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(s_upper)
        if alias and alias not in cands: cands.append(alias)
    return cands or [s_upper]

# ============================ ЗОНЫ A/B ============================
def zone_bands(a, b):
    p1 = a + (b - a) / 3.0
    p2 = a + 2.0 * (b - a) / 3.0
    return p1, p2

def determine_zone(price, a, b):
    if price is None or a is None or b is None or a == b:
        return None, None
    p1, p2 = zone_bands(a, b)
    lo, hi = min(a, b), max(a, b)
    info = {"a": a, "b": b, "p1": p1, "p2": p2, "lo": lo, "hi": hi,
            "dir": "LONG" if a < b else "SHORT"}
    if price < lo or price > hi:
        info["outside"] = "below" if price < lo else "above"
        return None, info
    info["outside"] = None
    if a < b:
        z = 1 if price <= p1 else (2 if price <= p2 else 3)
    else:
        z = 1 if price >= p1 else (2 if price >= p2 else 3)
    return z, info

def get_option_strategy(zone, direction):
    return OPTION_STRATEGY.get((direction, zone), ("—", "Не определено"))

def level_state(price, setup):
    lvl, a, d = setup.get("level"), setup.get("a"), setup.get("dir")
    if price is None or lvl is None or a is None or d is None: return "none"
    if d == "LONG":
        if price < a: return "expired"
        return "reached" if price <= lvl else "armed"
    if price > a: return "expired"
    return "reached" if price >= lvl else "armed"

def zone_ladder_html(info, price, level, lvl_state, decimals):
    lo, hi = info["lo"], info["hi"]
    span = hi - lo
    if span <= 0: return ""
    def y(v): return max(0.0, min(100.0, (hi - v) / span * 100.0))
    a, b, p1, p2 = info["a"], info["b"], info["p1"], info["p2"]
    bull = a < b
    def band(vf, vt, z):
        top = y(max(vf, vt)); bot = y(min(vf, vt))
        return f'<div class="lad-band z{z}" style="top:{top:.3f}%;height:{max(bot - top, 0):.3f}%"><i>{z}</i></div>'
    bands = band(a, p1, 1) + band(p1, p2, 2) + band(p2, b, 3)
    oor = info.get("outside") is not None
    price_line = f'<div class="lad-price{" oor" if oor else ""}" style="top:{y(price):.3f}%"><span class="dot"></span></div>'
    level_line = ""
    if level is not None and lo <= level <= hi:
        cls = "hit" if lvl_state == "reached" else ("off" if lvl_state == "expired" else "")
        bell = BELL if lvl_state == "reached" else ""
        level_line = f'<div class="lad-level {cls}" style="top:{y(level):.3f}%"><span>{bell}</span></div>'
    top_label = "B" if bull else "A"
    bot_label = "A" if bull else "B"
    mid_hi_v, mid_lo_v = (p2, p1) if bull else (p1, p2)
    axis = (
        f'<div class="lad-tick end" style="top:{y(hi):.3f}%"><b>{top_label}</b> {fmt_px(hi, decimals)}</div>'
        f'<div class="lad-tick" style="top:{y(mid_hi_v):.3f}%">{fmt_px(mid_hi_v, decimals)}</div>'
        f'<div class="lad-tick" style="top:{y(mid_lo_v):.3f}%">{fmt_px(mid_lo_v, decimals)}</div>'
        f'<div class="lad-tick end" style="top:{y(lo):.3f}%"><b>{bot_label}</b> {fmt_px(lo, decimals)}</div>'
    )
    short_cls = "" if bull else " is-short"
    return f'<div class="ladder{short_cls}"><div class="lad-bar">{bands}{level_line}{price_line}</div><div class="lad-axis">{axis}</div></div>'

# ============================ BLACK-SCHOLES / PAYOFF ============================
def _months_between(d1, d2):
    return max((d2 - d1).days, 0) / 365.0

def _bs_price_np(S, K, T, r_pct, vol_pct, q_pct, opt_type):
    if T <= 0 or S <= 0 or K <= 0 or vol_pct <= 0:
        return max(0.0, S - K) if opt_type == "call" else max(0.0, K - S)
    r = r_pct / 100.0; q = q_pct / 100.0; sigma = vol_pct / 100.0; sqrtT = math.sqrt(T)
    try:
        d1 = (math.log(S / K) + (r - q + sigma * sigma / 2) * T) / (sigma * sqrtT)
        d2 = d1 - sigma * sqrtT
        nd1 = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
        nd2 = 0.5 * (1.0 + math.erf(d2 / math.sqrt(2.0)))
        if opt_type == "call": return S * math.exp(-q * T) * nd1 - K * math.exp(-r * T) * nd2
        return K * math.exp(-r * T) * (1 - nd2) - S * math.exp(-q * T) * (1 - nd1)
    except Exception:
        return max(0.0, S - K) if opt_type == "call" else max(0.0, K - S)

def compute_payoff(positions, S_values, comm_func=None, anchor_expiry=None,
                   pricing_date=None, vol_default=20.0, r_default=0.0, q_default=0.0):
    S = np.asarray(S_values, dtype=float); pnl = np.zeros_like(S)
    all_expiries = []
    for p in positions:
        exp_str = p.get("Эксп.", "—")
        if exp_str and exp_str != "—":
            try: all_expiries.append(datetime.strptime(exp_str, "%Y-%m-%d").date())
            except Exception: pass
    if anchor_expiry:
        try: anchor_date = datetime.strptime(anchor_expiry, "%Y-%m-%d").date()
        except Exception: anchor_date = max(all_expiries) if all_expiries else date.today()
    else: anchor_date = max(all_expiries) if all_expiries else date.today()

    for p in positions:
        if not p.get("visible", True): continue
        qty = int(p.get("Кол-во", 0)); entry = float(p.get("Цена", 0))
        _instr = p.get("Тип инструмента", "Опцион")
        com = comm_func(entry, _instr) if comm_func else 0.0

        if p.get("Опцион") == "БА" or _instr == "БА":
            pnl += (S - entry) * qty; continue

        K = float(p["Страйк"]) if p.get("Страйк") is not None else 0
        if K == 0: continue

        leg_expiry = None
        leg_expiry_str = p.get("Эксп.", "—")
        if leg_expiry_str and leg_expiry_str != "—":
            try: leg_expiry = datetime.strptime(leg_expiry_str, "%Y-%m-%d").date()
            except Exception: leg_expiry = None

        if leg_expiry is None or leg_expiry <= anchor_date:
            intrinsic = np.maximum(0, S - K) if p["Опцион"] == "Call" else np.maximum(0, K - S)
            pnl += (intrinsic - entry) * qty
        else:
            T_remaining = _months_between(anchor_date, leg_expiry)
            opt_type = "call" if p["Опцион"] == "Call" else "put"
            vol_leg = float(p.get("_vol", vol_default) or vol_default)
            r_leg = float(p.get("_r", r_default) or r_default)
            q_leg = float(p.get("_q", q_default) or q_default)
            price_at_anchor = np.array([_bs_price_np(Si, K, T_remaining, r_leg, vol_leg, q_leg, opt_type) for Si in S])
            pnl += (price_at_anchor - entry - com) * qty
    return pnl

def find_breakevens(positions, price_min, price_max, n=500, comm_func=None, anchor_expiry=None):
    prices = np.linspace(price_min, price_max, n)
    pnl = compute_payoff(positions, prices, comm_func=comm_func, anchor_expiry=anchor_expiry)
    be = []
    for i in range(1, len(prices)):
        if pnl[i - 1] * pnl[i] < 0:
            denom = pnl[i] - pnl[i - 1]
            if abs(denom) > 1e-12:
                be.append(float(prices[i - 1] + (prices[i] - prices[i - 1]) * (-pnl[i - 1]) / denom))
    return be

# ============================ КОМИССИИ ============================
def calc_commission(premium, fixed=DEFAULT_COMM_FIXED, pct=DEFAULT_COMM_PCT, min_comm=DEFAULT_COMM_MIN, qty=1, atype="Опцион"):
    if premium is None or premium <= 0: return 0.0
    turnover = abs(premium) * abs(qty)
    fee_fixed = fixed * abs(qty)
    fee_pct = (pct / 100.0) * turnover
    comm = max(fee_fixed, fee_pct, min_comm)
    return round(comm, 2)

def _make_comm_func(fixed, pct, min_comm):
    def _cf(premium, instr_type="Опцион"):
        return calc_commission(premium, fixed=fixed, pct=pct, min_comm=min_comm, qty=1, atype=instr_type)
    return _cf

# ============================ GOOGLE SHEETS ============================
@st.cache_data(ttl=900, show_spinner=False)
def load_sheet_data():
    deposit = 100_000.0; tmap = {}
    meta = {"ok": False, "error": None, "rows": 0, "ts": time.time()}
    tariff_name = ""
    try:
        raw = pd.read_csv(SHEET_URL, header=None, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"; return deposit, tmap, meta, tariff_name
    if raw.empty:
        meta["error"] = "таблица пуста"; return deposit, tmap, meta, tariff_name
    if raw.shape[1] > 1:
        v = parse_number(raw.iloc[0, 1])
        if v is not None and v > 0: deposit = v
    if raw.shape[1] > 4:
        tariff_name = str(raw.iloc[0, 4]).strip()
        if tariff_name.lower() in {"nan", "none", ""}: tariff_name = ""

    hdr = None
    for i in range(min(30, len(raw))):
        if _norm(raw.iloc[i, 0]) in {"тикер", "ticker", "secid"}:
            hdr = i; break
    if hdr is None:
        meta["error"] = "не найдена строка заголовков «Тикер»"; meta["ok"] = True
        return deposit, tmap, meta, tariff_name
    names = [_norm(x) for x in raw.iloc[hdr].tolist()]
    def find(pred, default):
        for i, n in enumerate(names):
            if pred(n): return i
        return default
    c_t = find(lambda n: n in {"тикер", "ticker", "secid"}, 0)
    c_cat = find(lambda n: "категор" in n or "category" in n, 1)
    c_a = find(lambda n: n in {"a", "точка a", "а"}, 2)
    c_b = find(lambda n: n in {"b", "точка b", "в"}, 3)
    c_buy = find(lambda n: "покуп" in n and "уровень" in n, None)
    c_sell = find(lambda n: "продаж" in n and "уровень" in n, None)
    c_m = find(lambda n: ("движен" in n or "movement" in n or "move" in n
                          or n in {"тип", "type", "движ", "движ."}), None)
    c_comment = find(lambda n: "коммент" in n or "comment" in n or n in {"комм", "прим", "примечание"}, None)
    def cell(row, idx):
        if idx is None or idx >= len(row): return None
        return row.iloc[idx]
    for i in range(hdr + 1, len(raw)):
        row = raw.iloc[i]
        t = str(cell(row, c_t) or "").strip().upper()
        if not t or _norm(t) in {"тикер", "ticker", "nan", "итого"}: continue
        cat = str(cell(row, c_cat) or "").strip()
        a = parse_number(cell(row, c_a)); b = parse_number(cell(row, c_b))
        buy_level = parse_number(cell(row, c_buy))
        sell_level = parse_number(cell(row, c_sell))
        move = normalize_move(cell(row, c_m))
        comment = str(cell(row, c_comment) or "").strip() if c_comment is not None else ""
        if move == "Зигзаг": continue
        if buy_level is None and sell_level is None: continue
        d = None
        if a is not None and b is not None and a != b:
            d = "LONG" if a < b else "SHORT"
        setup = {"category": cat, "a": a, "b": b, "buy_level": buy_level,
                 "sell_level": sell_level, "dir": d, "move": move, "comment": comment}
        bucket = tmap.setdefault(t, [])
        if setup not in bucket: bucket.append(setup)
        meta["rows"] += 1
    meta["ok"] = True
    return deposit, tmap, meta, tariff_name

@st.cache_data(ttl=3600, show_spinner=False)
def load_option_commissions():
    book = {}; meta = {"ok": False, "error": None, "ts": time.time()}
    try:
        raw = pd.read_csv(COMMISSIONS_OPT_URL, header=0, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"; return book, meta
    if raw.empty or raw.shape[1] < 3:
        meta["error"] = "лист пуст"; return book, meta

    cols = [str(c).strip().lower() for c in raw.columns]
    def find_col(*variants):
        for v in variants:
            for i, c in enumerate(cols):
                if v in c: return i
        return None

    c_name = find_col("название", "тариф", "name") or 0
    c_broker = find_col("брокер", "broker") or 1
    c_fixed = find_col("фикс", "fixed", "руб/конт")
    c_pct = find_col("комиссия", "%", "pct", "rate", "прем") or 2
    c_min = find_col("мин", "min") or 3

    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}: continue

        broker = str(row.iloc[c_broker]).strip() if c_broker < raw.shape[1] else ""

        fixed = 0.0
        if c_fixed is not None and c_fixed < raw.shape[1]:
            fixed = parse_number(row.iloc[c_fixed]) or 0.0

        pct = parse_number(row.iloc[c_pct]) if c_pct < raw.shape[1] else None
        if pct is None: continue

        mn = parse_number(row.iloc[c_min]) if c_min < raw.shape[1] else None
        if mn is None: mn = 0.01

        book[name] = {"broker": broker, "fixed": fixed, "pct": pct, "min": mn}
    meta["ok"] = True; return book, meta

def resolve_commission(tariff_name, book, default_pct=3.0, default_min=0.01):
    if not tariff_name:
        return 0.5, default_pct, default_min, "Не найден", False

    tariff_lower = tariff_name.lower()

    if tariff_name in book:
        rec = book[tariff_name]
        return rec["fixed"], rec["pct"], rec["min"], tariff_name, True

    for name, rec in book.items():
        if name.lower() == tariff_lower:
            return rec["fixed"], rec["pct"], rec["min"], name, True

    for name, rec in book.items():
        if name.lower() in tariff_lower or tariff_lower in name.lower():
            return rec["fixed"], rec["pct"], rec["min"], name, True

    return 0.5, default_pct, default_min, tariff_name, False

# ============================ ОПЦИОННЫЕ СЕРИИ ============================
def get_asset_code_and_type(asset_input, asset_type_ui):
    return resolve_option_calc_code(asset_input, asset_type_ui)

@st.cache_data(ttl=300, show_spinner=False)
def fetch_optionseries(asset, asset_type_ui):
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries"
        data = iss_get_json(url, params={"asset_type": moex_type}, timeout=15)
        if data is None: continue
        series = []
        if isinstance(data, list):
            for item in data:
                if "optionseries_code" in item and "expiration_date" in item:
                    series.append({"code": item["optionseries_code"], "expiry": item["expiration_date"]})
        elif isinstance(data, dict) and "data" in data:
            for item in data["data"]:
                if "optionseries_code" in item and "expiration_date" in item:
                    series.append({"code": item["optionseries_code"], "expiry": item["expiration_date"]})
        if series: return series
    return []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_all_series_for_asset(asset, asset_type_ui):
    return sorted(fetch_optionseries(asset, asset_type_ui), key=lambda x: x.get("expiry", ""))

@st.cache_data(ttl=300, show_spinner=False)
def fetch_series_info(asset, asset_type_ui, series_code):
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    data = None
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}"
        r = iss_get(url, params={"asset_type": moex_type}, timeout=15)
        if r is None or r.status_code != 200: r = iss_get(url, timeout=15)
        if r is None: continue
        try: data = r.json()
        except Exception: continue
        if data: break
    if not data: return {}
    out = {
        "Опционная серия": data.get("optionseries_code", "—"),
        "Базовый актив": data.get("asset_code", "—"),
        "Тип БА": data.get("asset_type", "—"),
        "Тикер": data.get("futures_code", "—"),
        "Тип серии": data.get("series_type", "—"),
        "Дата исполнения": data.get("expiration_date", "—"),
        "Центральный страйк": data.get("central_strike", "—"),
    }
    for side_key, label in (("call", "Опционы Call"), ("put", "Опционы Put")):
        if side_key in data:
            s = data[side_key]
            out[label] = {"Объем (руб.)": s.get("volume_rub", 0),
                          "Контрактов": s.get("volume_contracts", 0),
                          "Открытых позиций": s.get("openposition", 0),
                          "ОИ изменение": s.get("oichange", 0)}
    return out

@st.cache_data(ttl=120, show_spinner=False)
def fetch_optionboard(asset, asset_type_ui, series_code):
    board_data, used_type = None, None
    tried = []
    base_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        for at in [base_type, "share", "futures", "index", "currency", "commodity"]:
            key = (asset_code, at)
            if key in tried: continue
            tried.append(key)
            url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/optionboard"
            data = iss_get_json(url, params={"asset_type": at}, timeout=15)
            if data is not None:
                board_data, used_type = data, at; break
        if board_data: break
    if not board_data: raise RuntimeError("Не удалось получить доску опционов")
    cs = None
    try:
        info = fetch_series_info(asset, asset_type_ui, series_code)
        raw_cs = info.get("Центральный страйк")
        if raw_cs not in (None, "—", ""): cs = float(raw_cs)
    except Exception: cs = None
    board_data["central_strike"] = cs
    board_data["series_code"] = series_code
    return board_data

@st.cache_data(ttl=300, show_spinner=False)
def fetch_volatility_graph(asset, series_code, asset_type_ui):
    asset_code, moex_type = get_asset_code_and_type(asset, asset_type_ui)
    url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/volatility_graph"
    data = iss_get_json(url, params={"asset_type": moex_type}, timeout=15)
    return data if data is not None else []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_series_overview(asset, asset_type_ui):
    series_list = fetch_optionseries(asset, asset_type_ui)
    if not series_list: return pd.DataFrame()
    rows = []; today = date.today()
    for s in series_list:
        info = fetch_series_info(asset, asset_type_ui, s["code"])
        if not info: continue
        ci = info.get("Опционы Call", {}) or {}; pi = info.get("Опционы Put", {}) or {}
        vol_rub = float(ci.get("Объем (руб.)", 0) or 0) + float(pi.get("Объем (руб.)", 0) or 0)
        vol_contr = float(ci.get("Контрактов", 0) or 0) + float(pi.get("Контрактов", 0) or 0)
        oi = float(ci.get("Открытых позиций", 0) or 0) + float(pi.get("Открытых позиций", 0) or 0)
        oi_ch = float(ci.get("ОИ изменение", 0) or 0) + float(pi.get("ОИ изменение", 0) or 0)
        stype = str(info.get("Тип серии", "—")).strip().upper()
        m = {"WEEKLY": "W", "W": "W", "НЕДЕЛЬНАЯ": "W", "MONTHLY": "M", "M": "M",
             "МЕСЯЧНАЯ": "M", "QUARTERLY": "Q", "Q": "Q", "КВАРТАЛЬНАЯ": "Q"}
        stype_short = m.get(stype, stype[:1] or "—")
        expiry = info.get("Дата исполнения", s.get("expiry", "—"))
        try:
            d = datetime.strptime(expiry, "%Y-%m-%d").date()
            disp = f"{d.strftime('%Y-%m-%d')} ({(d - today).days})"
        except Exception: disp = expiry
        rows.append({"Тип": stype_short, "Экспирация": disp, "_expiry_raw": expiry,
                     "Объём": vol_rub, "Контр": vol_contr, "OI": oi, "Δ OI": oi_ch,
                     "_series_code": s["code"]})
    return pd.DataFrame(rows)

# ============================ БАРЫ / ЦЕНЫ ============================
@st.cache_data(ttl=300, show_spinner=False)
def fetch_bars(secid, interval=24, days=180, engine="futures", market="forts"):
    if not secid: return pd.DataFrame()
    end = datetime.now(); start = end - timedelta(days=days)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}/candles.json"
    params = {"from": start.strftime("%Y-%m-%d"), "till": end.strftime("%Y-%m-%d"),
              "interval": interval, "iss.meta": "off"}
    data = iss_get_json(url, params=params, timeout=20)
    if data is None: return pd.DataFrame()
    cols = data.get("candles", {}).get("columns", [])
    rows = data.get("candles", {}).get("data", [])
    if not rows or not cols: return pd.DataFrame()
    df = pd.DataFrame(rows, columns=cols)
    df["begin"] = pd.to_datetime(df["begin"], errors="coerce")
    df = df.dropna(subset=["begin", "open", "high", "low", "close"])
    df = df[df["begin"] >= pd.Timestamp("2000-01-01")]
    df = df[(df["high"] > 0) & (df["low"] > 0) & (df["close"] > 0)]
    df = df[df["begin"].dt.dayofweek < 5]
    return df.sort_values("begin").reset_index(drop=True)

@st.cache_data(ttl=10, show_spinner=False)
def get_last_close_price(secid, engine, market):
    if not secid: return None
    end = datetime.now(); start = end - timedelta(days=7)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}/candles.json"
    params = {"from": start.strftime("%Y-%m-%d"), "till": end.strftime("%Y-%m-%d"),
              "interval": 24, "iss.meta": "off"}
    data = iss_get_json(url, params=params, timeout=15)
    if data is None: return None
    cols = data.get("candles", {}).get("columns", [])
    rows = data.get("candles", {}).get("data", [])
    if not rows or not cols: return None
    df = pd.DataFrame(rows, columns=cols)
    if "close" not in df.columns: return None
    df = df.dropna(subset=["close"]); df = df[df["close"] > 0]
    if df.empty: return None
    try: return float(df.iloc[-1]["close"])
    except Exception: return None

@st.cache_data(ttl=60, show_spinner=False)
def fetch_rvi_current():
    url = "https://iss.moex.com/iss/engines/stock/markets/index/securities/RVI.json"
    data = iss_get_json(url, params={"iss.meta": "off"}, timeout=15)
    if data is None: return {"value": None, "change": None}
    md = data.get("marketdata", {})
    cols, rows = md.get("columns", []), md.get("data", [])
    if not rows or not cols: return {"value": None, "change": None}
    rd = dict(zip(cols, rows[0]))
    val, chg = None, None
    for key in ("LASTVALUE", "CURRENTVALUE", "LAST", "LCLOSEPRICE"):
        v = rd.get(key)
        if v is not None:
            try: val = float(v); break
            except (TypeError, ValueError): pass
    try: chg = float(rd.get("LASTCHANGE", 0) or 0)
    except (TypeError, ValueError): chg = 0.0
    return {"value": val, "change": chg}

def classify_iv_vs_rvi(iv, rvi):
    if iv is None or rvi is None or rvi <= 0: return None
    try: ratio = float(iv) / float(rvi)
    except (TypeError, ValueError, ZeroDivisionError): return None
    if ratio > 2.0: return {"zone": "very_high", "zone_color": "#d32f2f"}
    if ratio > 1.5: return {"zone": "high",      "zone_color": "#e6a500"}
    if ratio > 0.7: return {"zone": "normal",    "zone_color": "#7a7a7a"}
    if ratio > 0.5: return {"zone": "low",       "zone_color": "#00a651"}
    return {"zone": "very_low",  "zone_color": "#1e88e5"}

# ============================ ЦВЕТА ОБЪЁМОВ / VOLUME PROFILE ============================
def _anomaly_color(tf_name: str) -> str | None:
    return {"D1": "blue", "H1": "green", "M10": "red"}.get(tf_name)

def get_volume_colors(df, tf_name="H1", sensitivity=3.0):
    if df is None or df.empty or "volume" not in df.columns: return []
    v = pd.to_numeric(df["volume"], errors="coerce").fillna(0).to_numpy(dtype="float64", copy=False)
    n = v.size
    colors = np.full(n, "gray", dtype=object)
    if n > 2:
        m = np.zeros(n, dtype=bool)
        m[2:] = (v[2:] > v[1:-1]) & (v[2:] > v[:-2])
        colors[m] = "black"
    anomaly = _anomaly_color(_TF_TO_ANOMALY.get(tf_name, tf_name))
    if anomaly and n:
        avg = pd.Series(v).rolling(20, min_periods=5).mean().shift(1).to_numpy(dtype="float64")
        with np.errstate(invalid="ignore"):
            mask = np.isfinite(avg) & (avg > 0) & (v > avg * float(sensitivity))
        colors[mask] = anomaly
    return colors.tolist()

def calculate_volume_profile(df, tf_name="H1", threshold_pct=50, sensitivity=3.0, colors=None):
    if df is None or df.empty or "volume" not in df.columns: return []
    colors = np.asarray(colors if colors is not None else get_volume_colors(df, tf_name, sensitivity),
                        dtype=object)
    if colors.size != len(df): return []
    anomaly = _anomaly_color(_TF_TO_ANOMALY.get(tf_name, tf_name))
    mask = (colors == "black") | ((colors == anomaly) if anomaly else False)
    if not mask.any(): return []
    o = pd.to_numeric(df["open"],   errors="coerce").fillna(0).to_numpy(dtype="float64", copy=False)[mask]
    c = pd.to_numeric(df["close"],  errors="coerce").fillna(0).to_numpy(dtype="float64", copy=False)[mask]
    h = pd.to_numeric(df["high"],   errors="coerce").fillna(0).to_numpy(dtype="float64", copy=False)[mask]
    l = pd.to_numeric(df["low"],    errors="coerce").fillna(0).to_numpy(dtype="float64", copy=False)[mask]
    vol = pd.to_numeric(df["volume"], errors="coerce").fillna(0).to_numpy(dtype="float64", copy=False)[mask]
    is_buy = c > o
    low  = np.where(is_buy, l, c)
    high = np.where(is_buy, c, h)
    ok = (high > low) & (vol > 0)
    low, high, vol = low[ok], high[ok], vol[ok]
    if low.size == 0: return []
    edges = np.unique(np.concatenate((low, high)))
    if edges.size < 2: return []
    diff = np.zeros(edges.size, dtype="float64")
    np.add.at(diff, np.searchsorted(edges, low),  vol)
    np.add.at(diff, np.searchsorted(edges, high), -vol)
    band_vol = np.cumsum(diff)[:-1]
    keep = band_vol > 0
    if not keep.any(): return []
    max_vol, min_vol = float(band_vol[keep].max()), float(band_vol[keep].min())
    if max_vol > min_vol:
        threshold = min_vol + (max_vol - min_vol) * (int(threshold_pct) - 10) / 90.0
    else: threshold = min_vol
    sel = keep & (band_vol >= threshold)
    if not sel.any(): return []
    if max_vol > threshold:
        opacity = 0.15 + 0.45 * (band_vol - threshold) / (max_vol - threshold)
    else:
        opacity = np.full(band_vol.size, 0.60)
    out, i, idx = [], 0, np.flatnonzero(sel)
    while i < idx.size:
        j = i
        while (j + 1 < idx.size and idx[j + 1] == idx[j] + 1
               and band_vol[idx[j + 1]] == band_vol[idx[j]]):
            j += 1
        out.append({
            "low":     float(edges[idx[i]]),
            "high":    float(edges[idx[j] + 1]),
            "opacity": float(opacity[idx[i]]),
        })
        i = j + 1
    return out

# ============================ КЛАСТЕРНЫЙ ГРАФИК ============================
def build_cluster_chart(df, clusters, price_min, price_max,
                        current_price, tf_name, threshold_pct,
                        tf_code="H1", zoom_pct=100):
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.05, row_heights=[0.75, 0.25],
        specs=[[{"secondary_y": True}], [{"secondary_y": False}]])

    n_bars = max(10, int(len(df) * (zoom_pct / 100.0)))
    df_view = df.iloc[-n_bars:].copy()

    all_colors = get_volume_colors(df, tf_code, sensitivity=3.0)
    vol_colors_view = all_colors[-n_bars:]

    fig.add_trace(go.Ohlc(
        x=df_view["begin"], open=df_view["open"], high=df_view["high"],
        low=df_view["low"], close=df_view["close"],
        increasing_line_color="black", decreasing_line_color="black",
        name="Цена", showlegend=False), row=1, col=1, secondary_y=False)

    fig.add_trace(go.Bar(
        x=df_view["begin"], y=df_view["volume"], marker_color=vol_colors_view,
        name="Объём", showlegend=False), row=2, col=1)

    for cl in clusters:
        fig.add_shape(
            type="rect", xref="x domain", x0=0, x1=1,
            yref="y", y0=cl["low"], y1=cl["high"],
            fillcolor=f"rgba(251,140,0,{cl['opacity']:.2f})",
            line=dict(width=0),
            layer="below", row=1, col=1)

    fig.add_hline(y=price_min, line=dict(color="#0E9F6E", width=2, dash="dash"),
                  row=1, col=1, annotation_text=f"A {price_min:.2f}",
                  annotation_position="bottom right", annotation_font_color="#0E9F6E")
    fig.add_hline(y=price_max, line=dict(color="#E02424", width=2, dash="dash"),
                  row=1, col=1, annotation_text=f"B {price_max:.2f}",
                  annotation_position="top right", annotation_font_color="#E02424")
    if current_price and current_price > 0:
        fig.add_hline(y=current_price, line=dict(color="#1D4ED8", width=2, dash="dot"), row=1, col=1)

    fig.update_layout(
        title=f"{tf_name} · POC-зон: {len(clusters)} · threshold: {threshold_pct}% · кластеры на H1",
        height=460, margin=dict(l=6, r=6, t=40, b=12),
        plot_bgcolor="white", paper_bgcolor="white",
        hovermode="x unified", showlegend=False)

    _x_min = df_view["begin"].min(); _x_max = df_view["begin"].max()
    if pd.notna(_x_min) and pd.notna(_x_max):
        _step = df_view["begin"].diff().dropna().median() if len(df_view) >= 2 else pd.Timedelta(days=1)
        if pd.isna(_step) or _step <= pd.Timedelta(0): _step = pd.Timedelta(days=1)

        _span = _x_max - _x_min
        if _span > pd.Timedelta(0):
            _padding = min(_step * 15, max(_step * 3, _span * 0.04))
        else:
            _padding = _step * 5
        _x_ext = _x_max + _padding

        fig.update_xaxes(type="date", range=[_x_min, _x_ext],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                         rangeslider_visible=False, row=1, col=1,
                         rangebreaks=[dict(bounds=["sat", "mon"])])
        fig.update_xaxes(type="date", range=[_x_min, _x_ext],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                         row=2, col=1, rangebreaks=[dict(bounds=["sat", "mon"])])
    return fig

# ============================ БИРЖЕВОЙ ГРАФИК (для Позиции) ============================
def render_exchange_chart(df, positions, buy_level, sell_level, strikes, title, key,
                          current_price=None, comm_func=None, anchor_expiry=None,
                          interval=24, tf_code="H1"):
    if df is None or df.empty:
        st.info(f"Нет данных для {title}"); return
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.04, row_heights=[0.78, 0.22],
                        specs=[[{"secondary_y": True}], [{"secondary_y": False}]])
    _hover_dt_fmt = "%d.%m.%Y %H:%M" if interval in (1, 10, 60) else "%d.%m.%Y"

    fig.add_trace(go.Ohlc(
        x=df["begin"], open=df["open"], high=df["high"], low=df["low"], close=df["close"],
        increasing_line_color="black", decreasing_line_color="black",
        name="", showlegend=False,
        hovertemplate=(f"<b>%{{x|{_hover_dt_fmt}}}</b><br>"
                       "O: %{open:.2f}<br>H: %{high:.2f}<br>"
                       "L: %{low:.2f}<br>C: %{close:.2f}<extra></extra>")),
        row=1, col=1, secondary_y=False)

    vol_colors = get_volume_colors(df, tf_code, sensitivity=3.0)
    fig.add_trace(go.Bar(
        x=df["begin"], y=df["volume"], marker_color=vol_colors,
        name="", showlegend=False,
        hovertemplate=(f"<b>%{{x|{_hover_dt_fmt}}}</b><br>"
                       "V: %{y:,.0f}<extra></extra>")), row=2, col=1)

    price_min = float(df["low"].min()) * 0.97
    price_max = float(df["high"].max()) * 1.03

    be_points = []
    if positions:
        be_points = find_breakevens(positions, price_min, price_max,
                                     n=500, comm_func=comm_func, anchor_expiry=anchor_expiry)
        segments = [price_min] + sorted(be_points) + [price_max]
        for i in range(len(segments) - 1):
            seg_start = segments[i]; seg_end = segments[i + 1]
            mid = (seg_start + seg_end) / 2
            mid_pnl = compute_payoff(positions, [mid], comm_func=comm_func,
                                      anchor_expiry=anchor_expiry)[0]
            color = "rgba(0,220,80,0.28)" if mid_pnl > 0 else "rgba(255,40,40,0.22)"
            fig.add_shape(type="rect", xref="x domain", x0=0, x1=1,
                          yref="y", y0=seg_start, y1=seg_end,
                          fillcolor=color, line_width=0, layer="below", row=1, col=1)

    visible_strikes = []
    if strikes:
        visible_strikes = sorted(float(s) for s in strikes if price_min <= float(s) <= price_max)
        for K in visible_strikes:
            fig.add_hline(y=K, line=dict(color="#9c00ff", width=1, dash="dot"),
                          opacity=0.45, row=1, col=1)

    buy_markers, sell_markers = [], []
    for p in (positions or []):
        if not p.get("visible", True): continue
        if p.get("Опцион") not in ("Call", "Put"): continue
        qty = int(p.get("Кол-во", 0))
        if qty == 0: continue
        K = p.get("Страйк")
        if K is None: continue
        code = "C" if p["Опцион"] == "Call" else "P"
        color = "#00a651" if p["Опцион"] == "Call" else "#d32f2f"
        sign = "+" if qty > 0 else "-"
        Ks = _fmt_strike(K, p.get("_atype"))
        exp_marker = ""
        exp_str = p.get("Эксп.", "—")
        if exp_str and exp_str != "—":
            try:
                exp_d = datetime.strptime(exp_str, "%Y-%m-%d").date()
                exp_marker = f" [{exp_d.strftime('%m/%y')}]"
            except Exception: pass
        entry = {"text": f"{sign}{abs(qty)}{code} {Ks}{exp_marker}", "color": color}
        if qty > 0: buy_markers.append(entry)
        else: sell_markers.append(entry)

    def _add_level(level, label_txt, line_color, markers):
        fig.add_hline(y=level, line=dict(color=line_color, width=2.5), row=1, col=1)
        fig.add_annotation(x=0.5, y=level, xref="paper", yref="y",
                           text=label_txt, showarrow=False,
                           font=dict(size=10, color=line_color, family="Arial Black"),
                           bgcolor="rgba(255,255,255,0.85)", yshift=11, row=1, col=1)
        for i, m in enumerate(markers[:6]):
            fig.add_annotation(x=0.5, y=level, xref="paper", yref="y",
                               text=m["text"], showarrow=False,
                               font=dict(size=10, color=m["color"], family="Consolas, monospace"),
                               bgcolor="rgba(255,255,255,0.88)",
                               xshift=80 + i * 72, yshift=11, row=1, col=1)

    if buy_level and buy_level > 0:
        _add_level(buy_level, f"Покупка {buy_level:.2f}", "#9c00ff", buy_markers)
    if sell_level and sell_level > 0:
        _add_level(sell_level, f"Продажа {sell_level:.2f}", "#fb92f0", sell_markers)

    if current_price is not None and current_price > 0:
        fig.add_hline(y=current_price, line=dict(color="#1e88e5", width=1.5, dash="dash"), row=1, col=1)
        fig.add_annotation(x=1.0, y=current_price, xref="paper", yref="y",
                           text=f"{current_price:.2f}", showarrow=False,
                           xanchor="left", yanchor="middle", xshift=2,
                           font=dict(size=9, color="#ffffff", family="Arial"),
                           bgcolor="#1e88e5", borderpad=2, row=1, col=1)

    for be in be_points:
        fig.add_hline(y=be, line=dict(color="#00a651", width=1.5, dash="dot"), row=1, col=1)
        fig.add_annotation(x=0.5, y=be, xref="paper", yref="y",
                           text=f"БУ {be:.2f}", showarrow=False,
                           font=dict(size=10, color="#00a651", family="Arial Black"),
                           bgcolor="rgba(255,255,255,0.90)",
                           bordercolor="#00a651", borderwidth=1, yshift=10, row=1, col=1)

    fig.add_trace(go.Scatter(x=[df["begin"].iloc[0], df["begin"].iloc[-1]],
                             y=[price_min, price_max], mode="lines",
                             line=dict(width=0), opacity=0, showlegend=False,
                             hoverinfo="skip", name="_right_axis"),
                  row=1, col=1, secondary_y=True)
    fig.update_layout(
        title=title, height=520, margin=dict(l=20, r=70, t=50, b=20),
        plot_bgcolor="white", paper_bgcolor="white", hovermode="closest", showlegend=False)

    _x_min_val = df["begin"].min(); _x_max_val = df["begin"].max()
    if pd.notna(_x_min_val) and pd.notna(_x_max_val):
        if len(df) >= 2:
            _step = df["begin"].diff().dropna().median()
            if pd.isna(_step) or _step <= pd.Timedelta(0): _step = pd.Timedelta(days=1)
        else: _step = pd.Timedelta(days=1)

        _span = _x_max_val - _x_min_val
        if _span > pd.Timedelta(0):
            _padding = min(_step * 15, max(_step * 3, _span * 0.04))
        else:
            _padding = _step * 5

        _x_max_extended = _x_max_val + _padding
        _x_tickfmt = "%d.%m %H:%M" if interval in (1, 10, 60) else "%d.%m"

        fig.update_xaxes(type='date', range=[_x_min_val, _x_max_extended],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                         rangeslider_visible=False, row=1, col=1,
                         tickformat=_x_tickfmt,
                         rangebreaks=[dict(bounds=["sat", "mon"])])
        fig.update_xaxes(type='date', range=[_x_min_val, _x_max_extended],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)", row=2, col=1,
                         tickformat=_x_tickfmt,
                         rangebreaks=[dict(bounds=["sat", "mon"])])

    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.05)", side="left", row=1, col=1)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.05)", side="left", row=2, col=1)
    fig.update_yaxes(side="right", row=1, col=1, secondary_y=True, showgrid=False, zeroline=False)

    st.plotly_chart(fig, use_container_width=True, key=key,
                    config={"staticPlot": True, "displayModeBar": False, "displaylogo": False,
                            "scrollZoom": False, "doubleClick": False, "showTips": False,
                            "responsive": True})

# ============================ СВОДКА ============================
def build_summary(tmap, prices):
    out = []
    for t, setups in tmap.items():
        price = prices.get(t)
        for s in setups:
            if s.get("dir") is None: continue
            z, info = determine_zone(price, s["a"], s["b"])
            direction = s["dir"]
            level = s.get("buy_level") if direction == "LONG" else s.get("sell_level")
            act_short, act_full = get_option_strategy(z, direction) if z else ("—", "—")
            out.append({
                "ticker": t, "category": s.get("category", ""),
                "dir": direction, "zone": z, "price": price,
                "level": level, "act": act_short,
                "state": level_state(price, {"level": level, "a": s["a"], "dir": direction}),
                "a": s["a"], "b": s["b"], "move": s.get("move"),
                "comment": s.get("comment", ""),
            })
    return out

def sort_summary(items, mode):
    rank = {"reached": 0, "armed": 1, "none": 2, "expired": 3}
    if mode == "По тикеру": return sorted(items, key=lambda x: (x["ticker"], x["dir"]))
    if mode == "По уровню":
        def _lvl_key(x):
            if x["state"] == "reached": return (0, 0.0, x["ticker"])
            if x["state"] == "armed" and x.get("level") is not None and x.get("price"):
                return (1, abs(x["price"] - x["level"]), x["ticker"])
            return (2, float("inf"), x["ticker"])
        return sorted(items, key=_lvl_key)
    return sorted(items, key=lambda x: (rank.get(x["state"], 9), x["ticker"], x["dir"]))

# ============================ CSS ============================
APP_CSS = """
<style>
:root{
--ink:#0B1220; --ink2:#16233A; --muted:#5A6577; --warm:#6B6459;
--paper:#F2F5FA; --surface:#FFFFFF; --surface2:#E9EEF6; --line:#D3DCEA;
--long:#0E9F6E; --long-deep:#046C4E; --long-soft:#E1F5EE;
--short:#E02424; --short-deep:#B01B1B; --short-soft:#FDE7E7;
--warn:#C2740A; --warn-soft:#FDF1D8; --info:#1D4ED8; --info-soft:#E3E9FE;
--mono:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace;
}
html,body,[class*="css"]{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;}
.stApp{background:radial-gradient(1100px 420px at 12% -8%,#E6EDFB 0%,rgba(230,237,251,0) 62%),radial-gradient(760px 380px at 104% 4%,#E4F5EE 0%,rgba(228,245,238,0) 58%),var(--paper);}
.block-container{padding-top:3.5rem!important;padding-bottom:1.1rem;max-width:760px;}
#MainMenu,footer{visibility:hidden;}
header[data-testid="stHeader"] {background: transparent !important;z-index: 999999 !important;}
[data-testid="stAppDeployButton"] {display: none !important;}
[data-testid="stSidebarCollapsedControl"] {display: flex !important;visibility: visible !important;z-index: 9999999 !important;}
a[href="#main-content"],.skip-link{display:none!important;}
.app-title{display:flex;align-items:center;justify-content:space-between;gap:10px;background:linear-gradient(104deg,var(--ink) 0%,var(--ink2) 46%,#22357A 100%);color:#fff;border-radius:10px;padding:8px 12px;margin-bottom:9px;box-shadow:0 6px 18px -10px rgba(11,18,32,.75);}
.app-title h1{font-size:.95rem;font-weight:700;margin:0;letter-spacing:.2px;}
.app-title .sub{font-size:.63rem;color:#9FB2D8;font-family:var(--mono);letter-spacing:.4px;}
.app-title .pulse{font-size:.63rem;font-family:var(--mono);background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.20);border-radius:999px;padding:2px 8px;color:#DCE6FF;white-space:nowrap;flex-shrink:0;}
.app-title .pulse b{color:#FFD27A;}
div[data-testid="stTabs"]>div:first-child{overflow-x:auto!important;flex-wrap:nowrap!important;scrollbar-width:none;gap:1px;padding-bottom:1px;}
div[data-testid="stTabs"]>div:first-child::-webkit-scrollbar{display:none;}
div[data-testid="stTabs"] button[role="tab"]{padding:4px 6px!important;font-size:.68rem!important;white-space:nowrap;min-height:28px;line-height:1.1;}
div[data-testid="stHorizontalBlock"]{gap:.25rem!important;}
div[data-testid="stTextInput"] input,div[data-testid="stNumberInput"] input,div[data-testid="stSelectbox"] div[data-baseweb="select"]>div,div[data-testid="stDateInput"] input{font-size:14px!important;min-height:30px!important;padding:2px 6px!important;}
div[data-testid="stNumberInput"] button{min-height:30px!important;padding:0 4px!important;}
div[data-testid="stButton"]>button,div[data-testid="stDownloadButton"]>button,div[data-testid="stFormSubmitButton"]>button,div[data-testid="stPopover"]>button{min-height:30px!important;font-size:.75rem!important;padding:2px 8px!important;border-radius:8px;font-weight:600;}
div[data-testid="stMetric"]>div{padding:3px 5px!important;}
div[data-testid="stMetricValue"]{font-size:.9rem!important;}
div[data-testid="stMetricLabel"]{font-size:.62rem!important;}
details{margin-bottom:.2rem;}
div[data-testid="stExpander"]>details>summary{padding:4px 8px!important;font-size:.78rem;min-height:30px;}
div[data-testid="stDataEditor"] td,div[data-testid="stDataEditor"] th,div[data-testid="stDataFrame"] td,div[data-testid="stDataFrame"] th,div[data-testid="stDataEditor"] [role="gridcell"],div[data-testid="stDataFrame"] [role="gridcell"]{text-align:center!important;justify-content:center!important;}
[data-testid="stForm"]{border:1px solid var(--line)!important;border-radius:10px!important;padding:6px 8px!important;}
[data-testid="stForm"] label{font-size:.68rem!important;margin-bottom:1px!important;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#FFFFFF 0%,#F5F8FD 100%);border-right:1px solid var(--line);}
section[data-testid="stSidebar"] h2{font-size:.86rem!important;font-weight:700;color:var(--ink);margin:.2rem 0 .1rem!important;padding:0!important;}
section[data-testid="stSidebar"] h2::before{content:"";display:inline-block;width:3px;height:12px;background:linear-gradient(180deg,var(--info),var(--long));border-radius:2px;margin-right:7px;vertical-align:-1px;}
section[data-testid="stSidebar"] p{font-size:.7rem;color:var(--muted);margin-bottom:.45rem;}
section[data-testid="stSidebar"] hr{margin:.55rem 0;border-color:var(--line);}
.lbl{font-size:.6rem;font-weight:700;letter-spacing:.7px;text-transform:uppercase;color:var(--muted);margin:6px 0 3px;}
.ref{background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:5px 8px;margin:4px 0 6px;}
.ref-row{font-family:var(--mono);font-size:.68rem;color:var(--ink2);padding:2px 0;border-bottom:1px dashed var(--line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.ref-row:last-child{border-bottom:none;}
.strip{display:flex;background:var(--surface);border:1px solid var(--line);border-radius:9px;overflow:hidden;margin-bottom:8px;}
.strip .cell{flex:1;padding:6px 8px;text-align:center;border-left:1px solid var(--line);min-width:0;}
.strip .cell:first-child{border-left:none;}
.strip .k{display:block;font-size:.58rem;letter-spacing:.7px;text-transform:uppercase;color:var(--muted);}
.strip .v{display:block;font-family:var(--mono);font-size:.86rem;font-weight:600;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.desk{display:grid;grid-template-columns:146px 1fr;gap:10px;align-items:stretch;margin-bottom:8px;}
.ladder{display:flex;gap:6px;height:126px;background:var(--surface);border:1px solid var(--line);border-radius:9px;padding:8px 8px 8px 9px;}
.lad-bar{position:relative;width:34px;flex:0 0 34px;border-radius:5px;overflow:hidden;background:var(--surface2);box-shadow:inset 0 0 0 1px rgba(11,18,32,.07);}
.lad-band{position:absolute;left:0;right:0;display:flex;align-items:center;justify-content:center;}
.lad-band i{font-style:normal;font-size:.58rem;font-weight:700;font-family:var(--mono);opacity:.72;}
.lad-band.z1{background:linear-gradient(180deg,#BFE9DA,#8FD9BF);color:var(--long-deep);}
.lad-band.z2{background:linear-gradient(180deg,#FBE3B4,#F7D08A);color:#8A5308;}
.lad-band.z3{background:linear-gradient(180deg,#F6BDBD,#EFA0A0);color:var(--short-deep);}
.lad-price{position:absolute;left:-3px;right:-3px;height:0;border-top:2px solid var(--ink);transform:translateY(-1px);z-index:4;filter:drop-shadow(0 0 3px rgba(11,18,32,.45));}
.lad-price .dot{position:absolute;left:-1px;top:-4px;width:7px;height:7px;background:var(--ink);transform:rotate(45deg);border-radius:1px;}
.lad-price.oor{border-top-style:dashed;opacity:.55;}
.lad-level{position:absolute;left:0;right:0;height:0;border-top:2px dashed var(--warn);transform:translateY(-1px);z-index:3;}
.lad-level span{position:absolute;right:-2px;top:-8px;font-size:.55rem;line-height:1;}
.lad-level.hit{border-top-color:#8A5308;border-top-style:solid;}
.lad-level.off{opacity:.32;}
.lad-axis{position:relative;flex:1;min-width:0;}
.lad-tick{position:absolute;left:0;transform:translateY(-50%);font-family:var(--mono);font-size:.6rem;color:var(--muted);white-space:nowrap;}
.lad-tick.end{color:var(--ink);font-weight:600;}
.lad-tick.end b{color:var(--info);}
.ladder.is-short .lad-tick.end b{color:var(--short-deep);}
.desk-side{display:flex;flex-direction:column;gap:6px;min-width:0;}
.src-tag{font-size:.58rem;letter-spacing:.5px;text-transform:uppercase;color:var(--warm);font-family:var(--mono);}
.zone-card{border-radius:9px;padding:7px 10px;border:1px solid var(--line);background:var(--surface);flex:1;display:flex;flex-direction:column;justify-content:center;gap:2px;}
.zone-card .zn{font-size:1.02rem;font-weight:700;font-family:var(--mono);line-height:1.1;}
.zone-card .zl{font-size:.68rem;color:var(--muted);}
.zone-card.z1{background:linear-gradient(100deg,var(--long-soft),#F6FCF9);border-color:#A9DFCB;}
.zone-card.z1 .zn{color:var(--long-deep);}
.zone-card.z2{background:linear-gradient(100deg,var(--warn-soft),#FFFBF2);border-color:#EBC98A;}
.zone-card.z2 .zn{color:#8A5308;}
.zone-card.z3{background:linear-gradient(100deg,var(--short-soft),#FFF7F7);border-color:#EFB3B3;}
.zone-card.z3 .zn{color:var(--short-deep);}
.zone-card.z0 .zn{color:var(--muted);}
.lvl-line{font-size:.68rem;font-family:var(--mono);color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:4px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.lvl-line.hit{background:var(--warn-soft);border-color:#E3B96B;color:#7A4B06;font-weight:700;}
.lvl-line.off{color:var(--muted);}
.hit-banner{display:flex;align-items:center;gap:8px;background:linear-gradient(98deg,#FDF1D8,#FFF9EC);border:1px solid #E3B96B;border-left:4px solid var(--warn);border-radius:8px;padding:6px 10px;margin-bottom:8px;font-size:.74rem;color:#7A4B06;font-weight:600;font-family:var(--mono);}
.hit-banner .b{font-size:.9rem;}
.sum-head{display:flex;gap:5px;align-items:center;margin:2px 0 4px;flex-wrap:wrap;}
.badge{font-family:var(--mono);font-size:.62rem;font-weight:700;border-radius:999px;padding:2px 8px;background:var(--surface2);color:var(--ink2);border:1px solid var(--line);}
.badge.hot{background:var(--warn-soft);border-color:#E3B96B;color:#7A4B06;}
.sum{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:3px 5px;max-height:300px;overflow-y:auto;scrollbar-width:thin;}
.sum-row{display:flex;flex-direction:column;gap:2px;padding:6px 4px;border-bottom:1px dashed var(--line);font-size:.7rem;line-height:1.15;}
.sum-row:last-child{border-bottom:none;}
.sum-row.hot{background:linear-gradient(96deg,var(--warn-soft),rgba(253,241,216,0));border-radius:5px;border-bottom-color:#EBC98A;}
.sum-r1{display:flex;align-items:center;justify-content:space-between;gap:4px;}
.sum-r2{display:flex;align-items:center;justify-content:space-between;gap:4px;color:var(--muted);margin-top:2px;}
.sum-row .tk{font-family:var(--mono);font-weight:700;color:var(--ink);font-size:.78rem;white-space:nowrap;}
.sum-row .act{font-family:var(--mono);font-weight:700;color:#1E3A8A;white-space:nowrap;font-size:.65rem;}
.sum-row .zn{font-size:.68rem;}
.sum-row .cat{font-family:var(--mono);font-size:.6rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.sum-row .bell{font-family:var(--mono);font-size:.62rem;font-weight:700;color:#7A4B06;background:#FBE3B4;border:1px solid #E3B96B;border-radius:4px;padding:0 4px;white-space:nowrap;}
.sum-row .off{font-family:var(--mono);font-size:.58rem;color:var(--muted);background:var(--surface2);border-radius:4px;padding:0 4px;white-space:nowrap;}
.sum-r1 .move-tag { margin-left: 0; }
.sum-empty{font-size:.68rem;color:var(--muted);padding:6px 4px;font-family:var(--mono);}
.meta-note{font-family:var(--mono);font-size:.6rem;color:var(--warm);margin-top:4px;}
.move-tag{display:inline-block;font-family:var(--mono);font-size:.58rem;font-weight:700;padding:1px 5px;border-radius:3px;margin-left:3px;white-space:nowrap;}
.move-zigzag{background:var(--short-soft);color:var(--short-deep);border:1px solid #EFB3B3;}
.move-trend{background:var(--long-soft);color:var(--long-deep);border:1px solid #A9DFCB;}
.move-wave{background:var(--info-soft);color:#1E3A8A;border:1px solid #B9C6F7;}
@media (max-width:640px){
.block-container{padding-top:3.5rem!important;padding-bottom:.6rem!important;}
.app-title{flex-direction:column;align-items:stretch;gap:4px;padding:6px 10px;}
.app-title h1{font-size:.78rem;}
.app-title .sub{font-size:.55rem;}
.app-title .pulse{align-self:flex-start;font-size:.58rem;padding:2px 7px;}
div[data-testid="stNumberInput"] label{display:none!important;}
div[data-testid="stNumberInput"] input{height:2.15rem!important;font-size:14px!important;}
div[data-testid="stNumberInput"] button{display:none!important;}
div[data-testid="stCheckbox"] label p{font-size:.68rem!important;}
.stRadio>div{flex-direction:row!important;}
.stButton>button{padding:.24rem .4rem!important;font-size:.68rem!important;}
.streamlit-expanderHeader{font-size:.7rem!important;padding:.25rem 0!important;}
.desk{grid-template-columns:132px 1fr;gap:8px;}
.ladder{height:118px;padding:7px;}
.lad-bar{width:30px;flex:0 0 30px;}
.lad-tick{font-size:.56rem;}
.strip .v{font-size:.78rem;}
}
</style>
"""

# ============================ HTML ХЕЛПЕРЫ ============================
def html_app_title(level_cells):
    return (
        '<div class="app-title"><div style="flex:1;min-width:0;">'
        '<h1>Калькулятор опционов QCKSLVR TRADING</h1>'
        '<div class="sub">MOEX OPTIONS · RISK DESK · ZONES A/B</div></div>'
        f'<div class="pulse">уровни <b>{level_cells}</b></div></div>'
    )

def html_strip(price, ticker, category):
    return (
        '<div class="strip">'
        f'<div class="cell"><span class="k">Цена</span><span class="v">{price}</span></div>'
        f'<div class="cell"><span class="k">Тикер</span><span class="v">{ticker}</span></div>'
        f'<div class="cell"><span class="k">Категория</span><span class="v">{category}</span></div>'
        '</div>'
    )

def html_zone_card(zone, direction, price, decimals):
    if zone:
        zt, zl_text = ZONE_LABEL[zone]
        act_short, act_full = get_option_strategy(zone, direction)
        return (
            f'<div class="zone-card z{zone}">'
            f'<span class="zn">{ZONE_EMOJI[zone]} {zt}</span>'
            f'<span class="zl">{act_short} · {act_full}</span>'
            f'<span class="zl">цена {fmt_px(price, decimals)}</span></div>'
        )
    return f'<div class="zone-card z0"><span class="zn">▫️ Вне диапазона</span><span class="zl">цена {fmt_px(price, decimals)}</span></div>'

def html_lvl_line(level, lvl_state, direction, price, decimals):
    if level is None:
        return f'<div class="lvl-line off">цена {fmt_px(price, decimals)}</div>'
    op = "≤" if direction == "LONG" else "≥"
    if lvl_state == "reached":
        return f'<div class="lvl-line hit">{BELL} уровень {fmt_px(level, decimals)} отработан ({op})</div>'
    if lvl_state == "expired":
        return f'<div class="lvl-line off">уровень {fmt_px(level, decimals)} снят — цена за A</div>'
    return f'<div class="lvl-line">уровень {fmt_px(level, decimals)} · ждать {fmt_px(abs(price - level), decimals)}</div>'

def html_desk(ladder, src_label, zone_card, lvl_line):
    return ('<div class="desk">' + ladder +
            '<div class="desk-side"><span class="src-tag">' + src_label + '</span>' +
            zone_card + lvl_line + '</div></div>')

def html_hit_banner(direction, price, level, move, comment, decimals):
    mv = move_tag_html(move)
    cmt = f' · <i>{comment}</i>' if comment else ""
    if direction == "LONG":
        txt = f"LONG: цена {fmt_px(price, decimals)} ≤ уровень покупок {fmt_px(level, decimals)}{mv}{cmt} — сигнал (покупка Call / продажа Put)"
    else:
        txt = f"SHORT: цена {fmt_px(price, decimals)} ≥ уровень продаж {fmt_px(level, decimals)}{mv}{cmt} — сигнал (покупка Put / продажа Call)"
    return f'<div class="hit-banner"><span>{txt}</span></div>'

def html_sum_row(x):
    zn = ZONE_EMOJI.get(x["zone"], "▫️")
    em = DIR_EMOJI.get(x["dir"], "")
    mv = move_tag_html(x.get("move"))
    act = x.get("act", "—")
    mark = ""
    if x["state"] == "reached":
        mark = f'<span class="bell">{BELL} {fmt_px(x["level"], 2)}</span>'
    elif x["state"] == "expired":
        mark = '<span class="off">снят</span>'
    hot = " hot" if x["state"] == "reached" else ""
    hint = f'{x["ticker"]} · {x["dir"]} · A {fmt_px(x["a"], 2)} / B {fmt_px(x["b"], 2)}'

    return (
        f'<div class="sum-row{hot}" title="{hint}">'
        f'  <div class="sum-r1">'
        f'    <span class="tk">{em} {x["ticker"]}</span>'
        f'    {mv}'
        f'    <div>{mark}</div>'
        f'  </div>'
        f'  <div class="sum-r2">'
        f'    <div><span class="zn">{zn}</span> <span class="act">{act}</span></div>'
        f'    <span class="cat">{x["category"]}</span>'
        f'  </div>'
        f'</div>'
    )

def html_levels_block(setups, decimals):
    """Справка из таблицы (боковое меню).
    ВАЖНО: HTML собирается в одну строку без переносов, чтобы Markdown
    не интерпретировал его как code block (4+ пробела в начале → <pre>)."""
    if not setups:
        return '<div class="ref"><div class="ref-row">Тикера нет в таблице</div></div>'

    rows = []
    for s in setups:
        cls = "🟩" if s.get("dir") == "LONG" else "🟥"
        a_t = fmt_px(s.get("a"), decimals)
        b_t = fmt_px(s.get("b"), decimals)
        bl = fmt_px(s.get("buy_level"), decimals) if s.get("buy_level") is not None else "—"
        sl = fmt_px(s.get("sell_level"), decimals) if s.get("sell_level") is not None else "—"
        dir_val = s.get("dir") or "—"
        mv = move_tag_html(s.get("move"))
        cmt = (f'<span style="font-size:0.6rem; color:var(--muted);">'
               f'💬 {s["comment"]}</span>') if s.get("comment") else ""

        row_html = (
            f'<div style="display:grid;grid-template-columns:2.5rem 1fr 1fr 1fr 1fr;'
            f'gap:4px;font-family:var(--mono);font-size:0.65rem;align-items:center;'
            f'border-bottom:1px dashed var(--line);padding:4px 0;text-align:center;">'
            f'<div style="text-align:left;">{cls} {dir_val}</div>'
            f'<div>{a_t}</div>'
            f'<div>{b_t}</div>'
            f'<div style="color:#9c00ff;">{bl}</div>'
            f'<div style="color:#d81b60;">{sl}</div>'
            f'<div style="grid-column:1/-1;font-size:0.6rem;text-align:left;">'
            f'{mv} {cmt}</div>'
            f'</div>'
        )
        rows.append(row_html)
    return '<div class="ref">' + "".join(rows) + '</div>'

# ============================ СТРАНИЦА ============================
st.set_page_config(page_title="Калькулятор опционов QCKSLVR TRADING",
                   layout="centered", initial_sidebar_state="expanded")
st.markdown(APP_CSS, unsafe_allow_html=True)

if "cache_cleared_v1" not in st.session_state:
    st.cache_data.clear()
    st.session_state["cache_cleared_v1"] = True

for _stale_key in ["cluster_tf_select", "cluster_tf_select_v2", "pos_tf_select"]:
    _v = st.session_state.get(_stale_key)
    if _v is not None and _v not in TF_CODES:
        del st.session_state[_stale_key]

sheet_deposit, sheet_map, sheet_meta, tariff_name_raw = load_sheet_data()
option_comm_book, option_comm_meta = load_option_commissions()
comm_fixed_opt, comm_pct_opt, comm_min_opt, resolved_tariff_opt, tariff_found_opt = resolve_commission(
    tariff_name_raw, option_comm_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN
)

COMM_FUNC = _make_comm_func(comm_fixed_opt, comm_pct_opt, comm_min_opt)

level_cells = sum(1 for ss in sheet_map.values() for s in ss
                  if s.get("buy_level") is not None or s.get("sell_level") is not None)
st.markdown(html_app_title(level_cells), unsafe_allow_html=True)

# ── ВЫБОР ТИКЕРОВ ──
show_only_sheet_tickers = st.checkbox("Тикеры из таблицы", value=True, key="show_only_sheet")

if show_only_sheet_tickers:
    _active_map = {}
    for t, setups in sheet_map.items():
        valid_setups = [s for s in setups if s.get("move") in ("Волна", "Тенденция")]
        if valid_setups:
            _active_map[t] = valid_setups
    sheet_tickers = sorted(_active_map.keys())
else:
    _active_map = sheet_map
    _iss_tickers = fetch_all_moex_tickers()
    sheet_tickers = sorted(set(_iss_tickers) | set(_active_map.keys()))

if not sheet_tickers:
    st.warning("Список тикеров пуст или недоступен.")
    st.stop()

# ── ВЫБОР ТИКЕРА + КАТЕГОРИИ БА ──
_prev_ticker_for_cat = st.session_state.get("_cat_last_ticker")

col_ticker, col_cat = st.columns([2, 1], gap="small")
with col_ticker:
    ticker = st.selectbox("Тикер БА", sheet_tickers, key="side_ticker", label_visibility="collapsed")

_setups_for_cat = _active_map.get(ticker.upper(), [])
_sheet_default_cat = _setups_for_cat[0].get("category", "Акция") if _setups_for_cat else "Акция"
if _sheet_default_cat not in CAT_OPTIONS:
    _sheet_default_cat = "Акция"

if _prev_ticker_for_cat != ticker.upper():
    st.session_state["side_ticker_cat"] = _sheet_default_cat
    st.session_state["_cat_last_ticker"] = ticker.upper()
elif "side_ticker_cat" not in st.session_state:
    st.session_state["side_ticker_cat"] = _sheet_default_cat

with col_cat:
    selected_category = st.selectbox(
        "Категория БА", CAT_OPTIONS,
        key="side_ticker_cat", label_visibility="collapsed",
    )

dec = 2
setups = _active_map.get(ticker.upper(), [])

@st.cache_data(ttl=30, show_spinner=False)
def _load_prices(tmap):
    prices = {}
    for t, ss in tmap.items():
        cat = ss[0].get("category", "Акция") if ss else "Фьючерс"
        try:
            secid = resolve_underlying_secid(t.upper(), cat)
            if secid:
                eng, mkt = _get_engine_market(cat)
                p = get_last_close_price(secid, eng, mkt)
                if p: prices[t.upper()] = p
        except Exception: pass
    return prices

prices = _load_prices(_active_map)
cur_price = prices.get(ticker.upper())

_sheet_cat_current = setups[0].get("category") if setups else None
if _sheet_cat_current != selected_category or cur_price is None:
    try:
        _secid_ov = resolve_underlying_secid(ticker.upper(), selected_category)
        if _secid_ov:
            _eng_ov, _mkt_ov = _get_engine_market(selected_category)
            _p_ov = get_last_close_price(_secid_ov, _eng_ov, _mkt_ov)
            if _p_ov is not None:
                cur_price = _p_ov
    except Exception:
        pass

summary_all = build_summary(_active_map, prices)
hot_count = sum(1 for x in summary_all if x["state"] == "reached")

_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None: st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None: st.session_state["point_b_input"] = float(_pending["b"])

# ── САЙДБАР ──
with st.sidebar:
    st.header("Депозит и риск на сделку")
    deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(sheet_deposit),
                              step=1000.0, format="%.2f", key="deposit_input")
    risk_pct = st.number_input("Риск на сделку, %", min_value=0.1, max_value=100.0,
                               value=1.0, step=0.1, key="risk_pct_input")
    st.divider()
    st.header("Торговый тариф")
    if tariff_found_opt:
        st.markdown(
            f'<div class="ref"><div class="ref-row"><b>{resolved_tariff_opt}</b></div>'
            f'<div class="ref-row">фикс: {fmt_n(comm_fixed_opt, 2)} ₽ · процент: {fmt_n(comm_pct_opt, 2)}% · мин: {fmt_n(comm_min_opt, 2)} ₽</div></div>',
            unsafe_allow_html=True
        )
    st.divider()
    st.header("Сводка по активам")
    badge_class = "badge hot" if hot_count else "badge"
    st.markdown(f'<div class="sum-head"><span class="badge">{len({x["ticker"] for x in summary_all})} активов</span>'
                f'<span class="{badge_class}">🔔 {hot_count} сработало</span></div>',
                unsafe_allow_html=True)
    fcol2, scol2 = st.columns([1, 1], gap="small")
    only_hot = fcol2.checkbox("Только уровни", key="sum_only_hot")
    sort_mode = scol2.selectbox("Сортировка", ["По сигналу", "По уровню", "По тикеру"],
                                key="sum_sort", label_visibility="collapsed")
    items = [x for x in summary_all if x["state"] == "reached"] if only_hot else summary_all
    items = sort_summary(items, sort_mode)
    if items:
        rows_html = "".join(html_sum_row(x) for x in items)
        st.markdown(f'<div class="sum">{rows_html}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="sum"><div class="sum-empty">Нет данных</div></div>', unsafe_allow_html=True)
    st.divider()
    st.header("Зоны риска A-B")
    if setups:
        st.markdown('<div class="lbl">Загрузить сетап (A/B)</div>', unsafe_allow_html=True)
        for i, s in enumerate(setups):
            dir_label = "🟩 LONG" if s.get("dir") == "LONG" else "🟥 SHORT"
            a_val, b_val = s.get("a"), s.get("b")
            label = f"{dir_label} · A {fmt_px(a_val, dec)} / B {fmt_px(b_val, dec)}"
            if st.button(label, key=f"apply_ab_{ticker}_{i}", use_container_width=True):
                st.session_state["_pending_setup"] = {"a": s.get("a"), "b": s.get("b")}
                st.rerun()
    point_a = st.number_input("Точка A", value=None, step=0.01, format="%.2f",
                              placeholder="Точка A", key="point_a_input")
    point_b = st.number_input("Точка B", value=None, step=0.01, format="%.2f",
                              placeholder="Точка B", key="point_b_input")
    st.markdown('<div class="lbl">Справка из таблицы</div>', unsafe_allow_html=True)
    st.markdown(html_levels_block(setups, dec), unsafe_allow_html=True)
    st.divider()
    if st.button("Обновить данные", use_container_width=True):
        st.cache_data.clear(); st.rerun()
    sheet_note = "таблица OK" if sheet_meta.get("ok") else "таблица недоступна"
    comm_note = "тарифы OK" if option_comm_meta.get("ok") else "тарифы недоступны"
    clock_str = fmt_clock(time.time())
    st.markdown(f'<div class="meta-note">котировки {clock_str} · {sheet_note} · {comm_note}</div>',
                unsafe_allow_html=True)

# ── ЛЕСТНИЦА ЗОН + АЛЕРТЫ ──
if cur_price:
    st.markdown(html_strip(fmt_px(cur_price, dec), ticker.upper(), selected_category), unsafe_allow_html=True)

manual_ab = point_a is not None and point_b is not None and point_a != point_b
active_setup = None
src_a = None; src_b = None; src_label = "A/B не заданы"

if manual_ab:
    src_a, src_b = float(point_a), float(point_b)
    src_label = "По введённым A/B"
else:
    for s in setups:
        if s.get("dir"):
            active_setup = s; break
    if active_setup:
        src_a, src_b = active_setup["a"], active_setup["b"]
        src_label = "Таблица · " + str(active_setup["dir"])

cur_zone, cur_info = (determine_zone(cur_price, src_a, src_b) if src_a is not None else (None, None))
cur_level, cur_lvl_state = None, "none"
if active_setup is not None:
    direction = normalize_direction(active_setup.get("dir"))
    cur_level = active_setup.get("buy_level") if direction == "LONG" else active_setup.get("sell_level")
    cur_lvl_state = level_state(cur_price, {"level": cur_level, "a": src_a, "dir": direction})
elif manual_ab:
    d = "LONG" if src_a < src_b else "SHORT"
    for s in setups:
        if normalize_direction(s.get("dir")) == d:
            cur_level = s.get("buy_level") if d == "LONG" else s.get("sell_level")
            cur_lvl_state = level_state(cur_price, {"level": cur_level, "a": src_a, "dir": d})
            break

if cur_info:
    ladder = zone_ladder_html(cur_info, cur_price, cur_level, cur_lvl_state, dec)
    zone_card = html_zone_card(cur_zone, cur_info["dir"], cur_price, dec)
    lvl_line = html_lvl_line(cur_level, cur_lvl_state, cur_info["dir"], cur_price, dec)
    st.markdown(html_desk(ladder, src_label, zone_card, lvl_line), unsafe_allow_html=True)
else:
    empty_ladder = ('<div class="ladder" style="align-items:center;justify-content:center;">'
                    '<span style="font-size:.62rem;color:#5A6577;font-family:var(--mono);text-align:center;">'
                    'Задайте A и B<br>в боковом меню</span></div>')
    st.markdown(html_desk(empty_ladder, src_label,
                           '<div class="zone-card z0"><span class="zn">—</span><span class="zl">зона не определена</span></div>',
                           f'<div class="lvl-line off">цена {fmt_px(cur_price, dec) if cur_price else "—"}</div>'),
                unsafe_allow_html=True)

if cur_price:
    for s in setups:
        direction = normalize_direction(s.get("dir"))
        if direction is None: continue
        buy_lvl = s.get("buy_level"); sell_lvl = s.get("sell_level")
        if direction == "LONG" and buy_lvl is not None and cur_price <= buy_lvl:
            st.markdown(html_hit_banner("LONG", cur_price, buy_lvl, s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)
        if direction == "SHORT" and sell_lvl is not None and cur_price >= sell_lvl:
            st.markdown(html_hit_banner("SHORT", cur_price, sell_lvl, s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)

# ── ВКЛАДКИ ──
tab_calc, tab_board, tab_position, tab_chart, tab_alerts = st.tabs([
    "Калькулятор", "Доска", "Позиция", "График", "Оповещения",
])

# ============================ ВКЛАДКА 1: КАЛЬКУЛЯТОР ============================
with tab_calc:
    st.markdown("### Калькулятор опционов")
    _asset_canon = ticker.upper()
    _asset_type_ui = selected_category
    for _k, _v in (("calc_series_list", []), ("calc_selected_series", ""),
                   ("calc_selected_expiry", ""), ("calc_autoloaded_for", (None, None))):
        if _k not in st.session_state: st.session_state[_k] = _v
    _loaded_for = st.session_state.get("calc_autoloaded_for", (None, None))
    if _asset_canon and (_asset_canon, _asset_type_ui) != _loaded_for:
        with st.spinner("Загрузка серий…"):
            try:
                _series_loaded = fetch_optionseries(_asset_canon, _asset_type_ui)
                st.session_state.calc_series_list = _series_loaded or []
                st.session_state.calc_autoloaded_for = (_asset_canon, _asset_type_ui)
                if not _series_loaded:
                    st.warning(f"Нет серий для **{_asset_canon}** ({_asset_type_ui}).")
            except Exception as e:
                st.error(f"Ошибка загрузки серий: {e}")
                st.session_state.calc_series_list = []
    if st.session_state.calc_series_list:
        _sorted_series = sorted(st.session_state.calc_series_list, key=lambda x: x.get("expiry", ""))
        _option_labels = [format_series_label(s["expiry"]) for s in _sorted_series]
        _chosen = st.selectbox("Дата исполнения", _option_labels, index=0, key="calc_series_select")
        _selected = _sorted_series[_option_labels.index(_chosen)]
        st.session_state.calc_selected_series = _selected["code"]
        st.session_state.calc_selected_expiry = _selected["expiry"]
    if active_setup:
        _a_str = fmt_px(active_setup.get("a"), dec)
        _b_str = fmt_px(active_setup.get("b"), dec)
        _buy_str = fmt_px(active_setup.get("buy_level"), dec)
        _sell_str = fmt_px(active_setup.get("sell_level"), dec)
        _dir_txt = normalize_direction(active_setup.get("dir"))
        st.markdown(
            f"<div style='background:#E3E9FE;border-radius:8px;padding:8px 12px;"
            f"font-size:.85rem;color:#1E3A8A;margin-bottom:8px;font-family:var(--mono);'>"
            f"<b>{_asset_canon}</b> · {_dir_txt} · {selected_category}<br>"
            f"<b>A:</b> {_a_str} · <b>B:</b> {_b_str}<br>"
            f"<b>Ур. покупок:</b> {_buy_str} · <b>Ур. продаж:</b> {_sell_str}</div>",
            unsafe_allow_html=True)
    else:
        st.caption(f"Нет данных таблицы для {_asset_canon}")
    _board_calc = None
    if st.session_state.calc_selected_series:
        try:
            _board_calc = fetch_optionboard(_asset_canon, _asset_type_ui,
                                            st.session_state.calc_selected_series)
        except Exception: _board_calc = None
    _inject = {
        "strikes": [], "central_strike": None,
        "expiry": st.session_state.calc_selected_expiry or "",
        "series_code": st.session_state.calc_selected_series or "",
        "rf_buy": 0.0, "rf_sell": 0.0, "div_buy": 0.0, "div_sell": 0.0,
        "vol_buy": 30.0, "vol_sell": 30.0,
        "alerts": {"ticker": _asset_canon,
                   "buy": active_setup.get("buy_level") if active_setup else None,
                   "sell": active_setup.get("sell_level") if active_setup else None},
        "alert_targets": None, "market_price": cur_price,
    }

    if _board_calc is not None:
        try:
            _calls_inj = _board_calc.get("call") or []
            _puts_inj = _board_calc.get("put") or []
            _central_inj = _board_calc.get("central_strike")
            if _central_inj is not None:
                try: _inject["central_strike"] = float(_central_inj)
                except (TypeError, ValueError): pass
            _strikes_set = set()
            for _c in _calls_inj:
                if _c.get("strike") is not None: _strikes_set.add(_c["strike"])
            for _p in _puts_inj:
                if _p.get("strike") is not None: _strikes_set.add(_p["strike"])
            _strikes_iv_inj = []
            for _k in sorted(_strikes_set):
                _c_iv = next((c.get("volatility") for c in _calls_inj if c.get("strike") == _k), None)
                _p_iv = next((p.get("volatility") for p in _puts_inj if p.get("strike") == _k), None)
                _iv = _c_iv or _p_iv
                _k_val = float(_k)
                _strikes_iv_inj.append({"strike": int(_k_val) if _k_val.is_integer() else _k_val,
                                        "iv": float(_iv) if _iv is not None else None})
            _inject["strikes"] = _strikes_iv_inj
        except Exception: pass

    if _asset_type_ui == "Акция" and st.session_state.calc_selected_expiry:
        try:
            _rf_inj = get_risk_free_rate_for_expiry(st.session_state.calc_selected_expiry)
            _inject["rf_buy"] = _rf_inj
            _inject["rf_sell"] = _rf_inj
        except Exception: pass
        try:
            _q_inj, _sp_inj, _rd_inj = get_dividend_yield_for_ticker(
                _asset_canon, st.session_state.calc_selected_expiry
            )
            _inject["div_buy"] = _q_inj
            _inject["div_sell"] = _q_inj
        except Exception: pass

    _calc_html_path = Path("index.html")
    if not _calc_html_path.exists():
        st.error("Файл `index.html` не найден.")
    else:
        try:
            calc_html = _calc_html_path.read_text(encoding="utf-8")
            calc_html = calc_html.replace('"BULL"', '"LONG"').replace("'BULL'", "'LONG'")
            calc_html = calc_html.replace('"BEAR"', '"SHORT"').replace("'BEAR'", "'SHORT'")
            placeholder_pattern = r"/\*\s*__INJECT_PLACEHOLDER__\s*\*/\s*\{\s*\}"
            if not re.search(placeholder_pattern, calc_html):
                st.warning("В index.html не найден плейсхолдер.")
            else:
                _inject_json = json.dumps(_inject, ensure_ascii=False, default=str, sort_keys=True)
                _inject_hash = hashlib.md5(_inject_json.encode()).hexdigest()
                _cache_key = f"_calc_html_{_inject_hash}"
                if _cache_key not in st.session_state:
                    st.session_state[_cache_key] = re.sub(
                        placeholder_pattern, _inject_json.replace("</", "<\\/"), calc_html)
                components.html(st.session_state[_cache_key], height=1180, scrolling=True)
        except Exception as e:
            st.error(f"Не удалось прочитать index.html: {e}")

# ============================ ВКЛАДКА 2: ДОСКА ============================
with tab_board:
    st.markdown("### Доска опционов")
    for _k, _v in (("board_series_list", []), ("board_series_code", ""),
                   ("board_expiry", ""), ("board_autoloaded_for", (None, None))):
        if _k not in st.session_state: st.session_state[_k] = _v
    _board_asset = ticker.upper()
    _board_cat = selected_category
    _board_loaded_for = st.session_state.get("board_autoloaded_for", (None, None))
    _need_reload = _board_asset and (_board_asset, _board_cat) != _board_loaded_for
    if _need_reload and _board_asset:
        with st.spinner(f"Загрузка серий {_board_asset} ({_board_cat})…"):
            try:
                _new_series = fetch_optionseries(_board_asset, _board_cat)
                st.session_state.board_series_list = _new_series or []
                st.session_state.board_autoloaded_for = (_board_asset, _board_cat)
                if _new_series and not st.session_state.board_series_code:
                    _s_first = sorted(_new_series, key=lambda x: x.get("expiry", ""))[0]
                    st.session_state.board_series_code = _s_first["code"]
                    st.session_state.board_expiry = _s_first["expiry"]
                if not _new_series:
                    st.warning(f"Нет серий для **{_board_asset}** ({_board_cat}).")
            except Exception as e:
                st.error(f"Ошибка загрузки серий: {e}")
                st.session_state.board_series_list = []
    if not st.session_state.board_series_list:
        st.info("Нет доступных серий.")
    else:
        st.markdown("##### Все серии")
        try: _df_overview = fetch_series_overview(_board_asset, _board_cat)
        except Exception: _df_overview = pd.DataFrame()
        if not _df_overview.empty:
            _df_show = _df_overview.drop(columns=["_series_code", "_expiry_raw"], errors="ignore")
            _sel_event = st.dataframe(
                _df_show, use_container_width=True, hide_index=True,
                height=min(90 + 30 * len(_df_show), 280), on_select="rerun",
                selection_mode="single-row", key="series_overview_table",
                column_config={
                    "Тип": st.column_config.TextColumn("Тип", width="small"),
                    "Экспирация": st.column_config.TextColumn("Эксп.", width="medium"),
                    "Объём": st.column_config.NumberColumn("Объём", width="small", format="%.0f"),
                    "Контр": st.column_config.NumberColumn("Контр", width="small", format="%.0f"),
                    "OI": st.column_config.NumberColumn("OI", width="small", format="%.0f"),
                    "Δ OI": st.column_config.NumberColumn("Δ OI", width="small", format="%+.0f"),
                })
            try: _sel_rows = list(getattr(_sel_event.selection, "rows", []) or [])
            except Exception: _sel_rows = []
            if _sel_rows:
                _row_idx = _sel_rows[0]
                if 0 <= _row_idx < len(_df_overview):
                    _picked = _df_overview.iloc[_row_idx]
                    if _picked["_series_code"] != st.session_state.board_series_code:
                        st.session_state.board_series_code = _picked["_series_code"]
                        st.session_state.board_expiry = _picked["_expiry_raw"]
                        st.rerun()
        _active_series_code = st.session_state.board_series_code
        _active_expiry = st.session_state.board_expiry
        if not _active_series_code:
            st.info("Выберите серию.")
        else:
            st.markdown(f"##### Доска: **{_board_asset}** ({_board_cat}) · {format_series_label(_active_expiry)}")
            highlight_on = st.toggle("Раскрасить Bid/Offer (выгодные цены) и греки",
                                     value=True, key="board_highlight")
            try: board = fetch_optionboard(_board_asset, _board_cat, _active_series_code)
            except Exception as e: st.error(f"Не удалось загрузить доску: {e}"); board = None
            if board:
                calls = board.get("call") or []
                puts = board.get("put") or []
                central = board.get("central_strike")
                strikes = sorted({c["strike"] for c in calls} | {p["strike"] for p in puts})
                c_map = {c["strike"]: c for c in calls}
                p_map = {p["strike"]: p for p in puts}

                _all_gammas, _all_vegas = [], []
                for _k in strikes:
                    for _src in (c_map.get(_k, {}), p_map.get(_k, {})):
                        _g = _src.get("gamma"); _v = _src.get("vega")
                        if isinstance(_g, (int, float)) and _g > 0:
                            _all_gammas.append(abs(float(_g)))
                        if isinstance(_v, (int, float)) and _v > 0:
                            _all_vegas.append(abs(float(_v)))
                _median_gamma = float(np.median(_all_gammas)) if _all_gammas else 0.0
                _median_vega  = float(np.median(_all_vegas))  if _all_vegas  else 0.0

                _b_lvl = active_setup.get("buy_level") if active_setup else (setups[0].get("buy_level") if setups else None)
                _s_lvl = active_setup.get("sell_level") if active_setup else (setups[0].get("sell_level") if setups else None)

                def nearest_strike(level, strikes_list):
                    if level is None or level <= 0 or not strikes_list:
                        return None
                    return min(strikes_list, key=lambda s: abs(float(s) - float(level)))

                buy_strike_match  = nearest_strike(_b_lvl, strikes)
                sell_strike_match = nearest_strike(_s_lvl, strikes)

                _rvi_board_data = fetch_rvi_current()
                _rvi_board_val  = _rvi_board_data.get("value") if _rvi_board_data else None
                if _rvi_board_val is not None:
                    _rvi_chg = _rvi_board_data.get("change") or 0.0
                    st.markdown(
                        f"<div style='background:#f0f4f8; border-radius:8px; "
                        f"padding:8px 14px; margin-bottom:6px; font-size:.9rem;'>"
                        f"<b>RVI (рыночный фон):</b> <b>{_rvi_board_val:.2f}%</b> "
                        f"({_rvi_chg:+.2f} п.п.)</div>",
                        unsafe_allow_html=True,
                    )

                rows = []
                for k in strikes:
                    c = c_map.get(k, {}); p = p_map.get(k, {})
                    iv = c.get("volatility") or p.get("volatility")
                    rows.append({
                        "Call_Ticker": c.get("secid", "—"),
                        "Call_Rho":    c.get("rho"),
                        "Call_Theta":  c.get("theta"),
                        "Call_Vega":   c.get("vega"),
                        "Call_Gamma":  c.get("gamma"),
                        "Call_Delta":  c.get("delta"),
                        "Call_Theor":  c.get("theorprice"),
                        "Call_Last":   c.get("last"),
                        "Call_Offer":  c.get("offer"),
                        "Call_Bid":    c.get("bid"),
                        "Strike":      k,
                        "IV_%":        iv,
                        "Put_Bid":     p.get("bid"),
                        "Put_Offer":   p.get("offer"),
                        "Put_Last":    p.get("last"),
                        "Put_Theor":   p.get("theorprice"),
                        "Put_Delta":   p.get("delta"),
                        "Put_Gamma":   p.get("gamma"),
                        "Put_Vega":    p.get("vega"),
                        "Put_Theta":   p.get("theta"),
                        "Put_Rho":     p.get("rho"),
                        "Put_Ticker":  p.get("secid", "—"),
                    })
                df = pd.DataFrame(rows)

                def _bid_offer_color(price, theor, is_bid):
                    if price is None or theor is None: return None
                    if not isinstance(price, (int, float)) or not isinstance(theor, (int, float)): return None
                    if price <= 0 or theor <= 0: return None
                    if is_bid:
                        if price > theor: return "#fb92f0"
                    else:
                        if price < theor: return "#9c00ff"
                    return None

                def _greek_signal_color(greek_name, row, side, buy_active, sell_active):
                    _COL_BUY, _COL_SELL = "#9c00ff", "#fb92f0"
                    _key_map = {"delta": "Delta", "gamma": "Gamma",
                                "vega": "Vega", "theta": "Theta"}
                    _col_key = f"{side}_{_key_map.get(greek_name, '')}"
                    _v = row.get(_col_key)
                    if _v is None: return None
                    try: _va = abs(float(_v))
                    except (TypeError, ValueError): return None
                    if greek_name == "delta":
                        if buy_active  and 0.20 <= _va <= 0.45: return _COL_BUY
                        if sell_active and 0.45 <= _va <= 0.70: return _COL_SELL
                        return None
                    if greek_name == "gamma":
                        if buy_active and _median_gamma > 0 and _va >= 1.5 * _median_gamma:
                            return _COL_BUY
                        return None
                    if greek_name == "vega":
                        if _median_vega <= 0: return None
                        if buy_active  and _va >= 1.2 * _median_vega: return _COL_BUY
                        if sell_active and _va <= 0.8 * _median_vega: return _COL_SELL
                        return None
                    if greek_name == "theta":
                        _vv = row.get(f"{side}_Vega")
                        if _vv is None: return None
                        try: _vva = abs(float(_vv))
                        except (TypeError, ValueError): return None
                        if _vva < 1e-9: return None
                        _ratio = _va / _vva
                        if buy_active  and _ratio <= 0.7: return _COL_BUY
                        if sell_active and _ratio >= 1.2: return _COL_SELL
                        return None
                    return None

                def style_row(row):
                    strike = float(row["Strike"])
                    is_central    = (central is not None and abs(strike - float(central)) < 0.01)
                    is_buy_strike = (buy_strike_match is not None and abs(strike - float(buy_strike_match)) < 0.01)
                    is_sell_strike = (sell_strike_match is not None and abs(strike - float(sell_strike_match)) < 0.01)
                    call_bg = "#e1e3fb" if is_central else "#dbf3df"
                    put_bg  = "#fee5cd" if is_central else "#ffcdce"
                    styles = []
                    for col in row.index:
                        style = ""
                        if col.startswith("Call_"): style = f"background-color: {call_bg};"
                        elif col.startswith("Put_"): style = f"background-color: {put_bg};"
                        if col == "Strike":
                            if is_sell_strike: style = "background-color: #fb92f0; color: white; font-weight: bold"
                            elif is_buy_strike: style = "background-color: #9c00ff; color: white; font-weight: bold"
                            elif is_central: style = "background-color: #e3e7ec; font-weight: bold"
                        elif col == "IV_%":
                            if is_central:
                                style = "background-color: #e3e7ec; font-weight: bold"
                            else:
                                _iv_val = row.get("IV_%")
                                if _iv_val is not None and _rvi_board_val:
                                    try: _zone = classify_iv_vs_rvi(float(_iv_val), _rvi_board_val)
                                    except (TypeError, ValueError): _zone = None
                                    if _zone and _zone.get("zone") != "normal":
                                        _zc = _zone.get("zone_color", "")
                                        if _zc: style = (style + f" color: {_zc}; font-weight: 700;")
                        if highlight_on:
                            try:
                                _c_val = float(central) if central is not None else None
                            except (TypeError, ValueError): _c_val = None
                            _is_atm = (_c_val is not None and abs(strike - _c_val) < 0.01)
                            if col in ("Call_Bid", "Put_Bid"):
                                if _c_val is None or _is_atm: _allow_bid = True
                                else: _allow_bid = strike > _c_val
                                if _allow_bid:
                                    theor_col = ("Call_Theor" if col.startswith("Call_") else "Put_Theor")
                                    c = _bid_offer_color(row[col], row.get(theor_col), is_bid=True)
                                    if c: style = f"background-color: {c}; color: white; font-weight: 700"
                            elif col in ("Call_Offer", "Put_Offer"):
                                if _c_val is None or _is_atm: _allow_offer = True
                                else: _allow_offer = strike < _c_val
                                if _allow_offer:
                                    theor_col = ("Call_Theor" if col.startswith("Call_") else "Put_Theor")
                                    c = _bid_offer_color(row[col], row.get(theor_col), is_bid=False)
                                    if c: style = f"background-color: {c}; color: white; font-weight: 700"
                            elif col in ("Call_Delta", "Call_Gamma", "Call_Vega", "Call_Theta",
                                         "Put_Delta", "Put_Gamma", "Put_Vega", "Put_Theta"):
                                _g_side = "Call" if col.startswith("Call_") else "Put"
                                _g_name = col.split("_", 1)[1].lower()
                                if _g_side == "Call":
                                    _theor = row.get("Call_Theor"); _bid_val = row.get("Call_Bid"); _off_val = row.get("Call_Offer")
                                else:
                                    _theor = row.get("Put_Theor"); _bid_val = row.get("Put_Bid"); _off_val = row.get("Put_Offer")
                                _buy_a = (_off_val is not None
                                          and _bid_offer_color(_off_val, _theor, is_bid=False) is not None
                                          and (_c_val is None or _is_atm or strike < _c_val))
                                _sell_a = (_bid_val is not None
                                           and _bid_offer_color(_bid_val, _theor, is_bid=True) is not None
                                           and (_c_val is None or _is_atm or strike > _c_val))
                                if _buy_a or _sell_a:
                                    _gc = _greek_signal_color(_g_name, row, _g_side, _buy_a, _sell_a)
                                    if _gc: style = f"background-color: {_gc}; color: white; font-weight: 700"
                        styles.append(style)
                    return styles

                column_display = {
                    "Call_Ticker": st.column_config.TextColumn("Тикер", width="small"),
                    "Call_Rho":    st.column_config.NumberColumn("Ро", width="small", format="%.2f"),
                    "Call_Theta":  st.column_config.NumberColumn("Тета", width="small", format="%.2f"),
                    "Call_Vega":   st.column_config.NumberColumn("Вега", width="small", format="%.2f"),
                    "Call_Gamma":  st.column_config.NumberColumn("Гамма", width="small", format="%.2f"),
                    "Call_Delta":  st.column_config.NumberColumn("Дельта", width="small", format="%.2f"),
                    "Call_Theor":  st.column_config.NumberColumn("Теор.Ц", width="small", format="%.2f"),
                    "Call_Last":   st.column_config.NumberColumn("Посл.Ц", width="small", format="%.2f"),
                    "Call_Offer":  st.column_config.NumberColumn("Offer", width="small", format="%.2f"),
                    "Call_Bid":    st.column_config.NumberColumn("Bid", width="small", format="%.2f"),
                    "Strike":      st.column_config.NumberColumn("Страйк", width="small", format="%.2f"),
                    "IV_%":        st.column_config.NumberColumn("IV%", width="small", format="%.2f"),
                    "Put_Bid":     st.column_config.NumberColumn("Bid", width="small", format="%.2f"),
                    "Put_Offer":   st.column_config.NumberColumn("Offer", width="small", format="%.2f"),
                    "Put_Last":    st.column_config.NumberColumn("Посл.Ц", width="small", format="%.2f"),
                    "Put_Theor":   st.column_config.NumberColumn("Теор.Ц", width="small", format="%.2f"),
                    "Put_Delta":   st.column_config.NumberColumn("Дельта", width="small", format="%.2f"),
                    "Put_Gamma":   st.column_config.NumberColumn("Гамма", width="small", format="%.2f"),
                    "Put_Vega":    st.column_config.NumberColumn("Вега", width="small", format="%.2f"),
                    "Put_Theta":   st.column_config.NumberColumn("Тета", width="small", format="%.2f"),
                    "Put_Rho":     st.column_config.NumberColumn("Ро", width="small", format="%.2f"),
                    "Put_Ticker":  st.column_config.TextColumn("Тикер", width="small"),
                }

                caption_extra = ""
                if buy_strike_match is not None:
                    caption_extra += f" · страйк покупок ≈ {fmt_px(buy_strike_match, dec)}"
                if sell_strike_match is not None:
                    caption_extra += f" · страйк продаж ≈ {fmt_px(sell_strike_match, dec)}"
                st.caption(
                    f"Центральный страйк: {fmt_px(central, dec) if central is not None else 'не определён'} · "
                    f"всего страйков: {len(df)}{caption_extra}"
                )

                if "board_view_mode" not in st.session_state:
                    st.session_state.board_view_mode = "Таблица"
                _view_mode_board = st.radio(
                    "Вид доски", ["Таблица", "Карточки (мобильный)"],
                    index=(0 if st.session_state.board_view_mode == "Таблица" else 1),
                    horizontal=True, key="board_view_mode_radio",
                    label_visibility="collapsed",
                )
                st.session_state.board_view_mode = _view_mode_board

                _format_map = {
                    "Strike": "{:.2f}", "IV_%": "{:.2f}",
                    "Call_Rho": "{:.2f}", "Call_Theta": "{:.2f}",
                    "Call_Vega": "{:.2f}", "Call_Gamma": "{:.2f}",
                    "Call_Delta": "{:.2f}", "Call_Theor": "{:.2f}",
                    "Call_Last": "{:.2f}", "Call_Offer": "{:.2f}",
                    "Call_Bid": "{:.2f}",
                    "Put_Bid": "{:.2f}", "Put_Offer": "{:.2f}",
                    "Put_Last": "{:.2f}", "Put_Theor": "{:.2f}",
                    "Put_Delta": "{:.2f}", "Put_Gamma": "{:.2f}",
                    "Put_Vega": "{:.2f}", "Put_Theta": "{:.2f}",
                    "Put_Rho": "{:.2f}",
                }

                if st.session_state.board_view_mode == "Карточки (мобильный)":
                    _is_atm_val = None
                    if central is not None:
                        try: _is_atm_val = float(central)
                        except (TypeError, ValueError): _is_atm_val = None

                    def _fmt_p(v):
                        if v is None: return "—"
                        try: return f"{float(v):.2f}"
                        except (TypeError, ValueError): return "—"

                    def _fmt_g(v):
                        if v is None: return "—"
                        try: return f"{float(v):+.2f}"
                        except (TypeError, ValueError): return "—"

                    def _greek_cls(gname, side, buy_active, sell_active, row_dict):
                        _key_map = {"delta": "Delta", "gamma": "Gamma", "vega": "Vega", "theta": "Theta"}
                        _col = f"{side}_{_key_map.get(gname, '')}"
                        _v = row_dict.get(_col)
                        if _v is None: return ""
                        try: _va = abs(float(_v))
                        except (TypeError, ValueError): return ""
                        _BUY, _SELL = "#9c00ff", "#fb92f0"
                        if gname == "delta":
                            if buy_active  and 0.20 <= _va <= 0.45: return _BUY
                            if sell_active and 0.45 <= _va <= 0.70: return _SELL
                            return ""
                        if gname == "gamma":
                            if buy_active and _median_gamma > 0 and _va >= 1.5 * _median_gamma: return _BUY
                            return ""
                        if gname == "vega":
                            if _median_vega <= 0: return ""
                            if buy_active  and _va >= 1.2 * _median_vega: return _BUY
                            if sell_active and _va <= 0.8 * _median_vega: return _SELL
                            return ""
                        if gname == "theta":
                            _vv = row_dict.get(f"{side}_Vega")
                            if _vv is None: return ""
                            try: _vva = abs(float(_vv))
                            except (TypeError, ValueError): return ""
                            if _vva < 1e-9: return ""
                            _r = _va / _vva
                            if buy_active  and _r <= 0.7: return _BUY
                            if sell_active and _r >= 1.2: return _SELL
                            return ""
                        return ""

                    for _idx_card, _row_card in df.iterrows():
                        _rd = _row_card.to_dict()
                        _k_val = _rd.get("Strike")
                        _is_central = (_is_atm_val is not None and _k_val is not None
                                       and abs(float(_k_val) - _is_atm_val) < 0.01)
                        _is_buy_strike = (buy_strike_match is not None and _k_val is not None
                                          and abs(float(_k_val) - float(buy_strike_match)) < 0.01)
                        _is_sell_strike = (sell_strike_match is not None and _k_val is not None
                                           and abs(float(_k_val) - float(sell_strike_match)) < 0.01)
                        _theor_c = _rd.get("Call_Theor"); _bid_c = _rd.get("Call_Bid"); _off_c = _rd.get("Call_Offer")
                        _theor_p = _rd.get("Put_Theor");  _bid_p = _rd.get("Put_Bid");  _off_p = _rd.get("Put_Offer")
                        _is_atm_row = (_is_atm_val is not None and _k_val is not None
                                       and abs(float(_k_val) - _is_atm_val) < 0.01)
                        _buy_c  = (_off_c is not None and _bid_offer_color(_off_c, _theor_c, is_bid=False) is not None
                                   and (_is_atm_val is None or _is_atm_row or float(_k_val) < _is_atm_val))
                        _sell_c = (_bid_c is not None and _bid_offer_color(_bid_c, _theor_c, is_bid=True) is not None
                                   and (_is_atm_val is None or _is_atm_row or float(_k_val) > _is_atm_val))
                        _buy_p  = (_off_p is not None and _bid_offer_color(_off_p, _theor_p, is_bid=False) is not None
                                   and (_is_atm_val is None or _is_atm_row or float(_k_val) < _is_atm_val))
                        _sell_p = (_bid_p is not None and _bid_offer_color(_bid_p, _theor_p, is_bid=True) is not None
                                   and (_is_atm_val is None or _is_atm_row or float(_k_val) > _is_atm_val))
                        if _is_sell_strike: _k_bg, _k_fg = "#fb92f0", "white"
                        elif _is_buy_strike: _k_bg, _k_fg = "#9c00ff", "white"
                        elif _is_central: _k_bg, _k_fg = "#e3e7ec", "#111"
                        else: _k_bg, _k_fg = "#f6f9fc", "#111"
                        _k_disp = _fmt_strike(_k_val, _board_cat)
                        _iv_val = _rd.get("IV_%")
                        _iv_str = f"{float(_iv_val):.2f}%" if _iv_val is not None else "—"
                        with st.container(border=True):
                            _hdr1, _hdr2 = st.columns([1, 2])
                            with _hdr1:
                                st.markdown(
                                    f"<div style='background:{_k_bg}; color:{_k_fg}; "
                                    f"padding:8px 12px; border-radius:6px; "
                                    f"font-size:1.1rem; font-weight:800; text-align:center;'>"
                                    f"{_k_disp}</div>",
                                    unsafe_allow_html=True,
                                )
                            with _hdr2:
                                st.markdown(
                                    f"<div style='font-size:.85rem; padding-top:4px;'>"
                                    f"<b>IV:</b> {_iv_str}<br>"
                                    f"<b>Call:</b> {_rd.get('Call_Ticker', '—')} · "
                                    f"<b>Put:</b> {_rd.get('Put_Ticker', '—')}</div>",
                                    unsafe_allow_html=True,
                                )
                            _cc, _cp = st.columns(2)
                            with _cc:
                                _c_bg = "#e1e3fb" if _is_central else "#dbf3df"
                                st.markdown(
                                    f"<div style='background:{_c_bg}; padding:6px 10px; "
                                    f"border-radius:6px 6px 0 0; font-weight:700; "
                                    f"color:#00a651; font-size:.85rem;'>CALL</div>",
                                    unsafe_allow_html=True,
                                )
                                _cbid_col = _bid_offer_color(_bid_c, _theor_c, is_bid=True)
                                _coff_col = _bid_offer_color(_off_c, _theor_c, is_bid=False)
                                _cbid_style = (f"background-color:{_cbid_col}; color:white; font-weight:700;"
                                               if _cbid_col else "")
                                _coff_style = (f"background-color:{_coff_col}; color:white; font-weight:700;"
                                               if _coff_col else "")
                                st.markdown(
                                    f"<div style='font-size:.82rem; line-height:1.6;'>"
                                    f"Bid: <b style='{_cbid_style}'>{_fmt_p(_bid_c)}</b> · "
                                    f"Offer: <b style='{_coff_style}'>{_fmt_p(_off_c)}</b><br>"
                                    f"Last: <b>{_fmt_p(_rd.get('Call_Last'))}</b> · "
                                    f"Theor: <b>{_fmt_p(_theor_c)}</b></div>",
                                    unsafe_allow_html=True,
                                )
                                def _g_cell(name, active_buy, active_sell):
                                    _col = _greek_cls(name, "Call", active_buy, active_sell, _rd)
                                    _val = _rd.get(f"Call_{name.capitalize()}")
                                    _style = (f"background-color:{_col}; color:white; font-weight:700;"
                                              if _col else "")
                                    return f"<span style='{_style}'>{_fmt_g(_val)}</span>"
                                st.markdown(
                                    f"<div style='font-size:.78rem; margin-top:4px; line-height:1.7;'>"
                                    f"Δ: {_g_cell('delta', _buy_c, _sell_c)} "
                                    f"Γ: {_g_cell('gamma', _buy_c, _sell_c)} "
                                    f"ν: {_g_cell('vega', _buy_c, _sell_c)} "
                                    f"Θ: {_g_cell('theta', _buy_c, _sell_c)}</div>",
                                    unsafe_allow_html=True,
                                )
                            with _cp:
                                _p_bg = "#fee5cd" if _is_central else "#ffcdce"
                                st.markdown(
                                    f"<div style='background:{_p_bg}; padding:6px 10px; "
                                    f"border-radius:6px 6px 0 0; font-weight:700; "
                                    f"color:#d32f2f; font-size:.85rem;'>PUT</div>",
                                    unsafe_allow_html=True,
                                )
                                _pbid_col = _bid_offer_color(_bid_p, _theor_p, is_bid=True)
                                _poff_col = _bid_offer_color(_off_p, _theor_p, is_bid=False)
                                _pbid_style = (f"background-color:{_pbid_col}; color:white; font-weight:700;"
                                               if _pbid_col else "")
                                _poff_style = (f"background-color:{_poff_col}; color:white; font-weight:700;"
                                               if _poff_col else "")
                                st.markdown(
                                    f"<div style='font-size:.82rem; line-height:1.6;'>"
                                    f"Bid: <b style='{_pbid_style}'>{_fmt_p(_bid_p)}</b> · "
                                    f"Offer: <b style='{_poff_style}'>{_fmt_p(_off_p)}</b><br>"
                                    f"Last: <b>{_fmt_p(_rd.get('Put_Last'))}</b> · "
                                    f"Theor: <b>{_fmt_p(_theor_p)}</b></div>",
                                    unsafe_allow_html=True,
                                )
                                def _g_cell_p(name, active_buy, active_sell):
                                    _col = _greek_cls(name, "Put", active_buy, active_sell, _rd)
                                    _val = _rd.get(f"Put_{name.capitalize()}")
                                    _style = (f"background-color:{_col}; color:white; font-weight:700;"
                                              if _col else "")
                                    return f"<span style='{_style}'>{_fmt_g(_val)}</span>"
                                st.markdown(
                                    f"<div style='font-size:.78rem; margin-top:4px; line-height:1.7;'>"
                                    f"Δ: {_g_cell_p('delta', _buy_p, _sell_p)} "
                                    f"Γ: {_g_cell_p('gamma', _buy_p, _sell_p)} "
                                    f"ν: {_g_cell_p('vega', _buy_p, _sell_p)} "
                                    f"Θ: {_g_cell_p('theta', _buy_p, _sell_p)}</div>",
                                    unsafe_allow_html=True,
                                )
                else:
                    st.dataframe(
                        df.style.apply(style_row, axis=1).format(
                            _format_map, precision=2, na_rep="—"
                        ),
                        column_config=column_display,
                        use_container_width=True, height=600, hide_index=True,
                    )

                st.markdown("##### Улыбка волатильности")
                try: points = fetch_volatility_graph(_board_asset, _active_series_code, _board_cat)
                except Exception: points = []
                if points:
                    strikes_g = [p["strike"] for p in points]
                    vols_g = [p["volatility"] for p in points]
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=strikes_g, y=vols_g, mode="lines+markers",
                        line=dict(color="#2c7da0", width=2),
                        fill="tozeroy", fillcolor="rgba(44,125,160,0.1)",
                        name="IV, %",
                    ))
                    if _rvi_board_val is not None:
                        fig.add_hline(
                            y=_rvi_board_val,
                            line=dict(color="#d32f2f", width=2, dash="dash"),
                            annotation_text=f"RVI = {_rvi_board_val:.2f}%",
                            annotation_position="top right",
                            annotation_font_color="#d32f2f",
                        )
                    fig.update_layout(
                        title="Улыбка волатильности",
                        xaxis_title="Страйк", yaxis_title="IV, %",
                        height=380, margin=dict(l=20, r=20, t=50, b=20),
                        xaxis=dict(tickformat=".0f", hoverformat=".0f"),
                        yaxis=dict(tickformat=".2f", hoverformat=".2f"),
                    )
                    st.plotly_chart(fig, use_container_width=True,
                                    config={"staticPlot": True, "displayModeBar": False,
                                            "displaylogo": False, "scrollZoom": False,
                                            "doubleClick": False, "showTips": False,
                                            "responsive": True})
                else:
                    st.caption("Данные улыбки недоступны.")

# ============================ ВКЛАДКА 3: ПОЗИЦИЯ ============================
with tab_position:
    st.markdown("### Управление позицией")
    if "positions" not in st.session_state: st.session_state.positions = []
    _asset_now = ticker.upper()
    _atype_now = selected_category
    _series_now = st.session_state.get("board_series_code", "")
    _expiry_now = st.session_state.get("board_expiry", "")

    def _calc_comm(price, qty=1, instr_type="Опцион", atype=None):
        if atype is None: atype = instr_type
        return calc_commission(price, fixed=comm_fixed_opt, pct=comm_pct_opt, min_comm=comm_min_opt, qty=qty, atype=atype)

    def _get_board_price(_strike, _opt_type, _side, _c_map, _p_map):
        if _strike is None: return 0.0
        src = _c_map if _opt_type == "Call" else _p_map
        row = src.get(_strike, {})
        if not row: return 0.0
        v = row.get("offer") if _side == "Buy" else row.get("bid")
        if v is None or v <= 0: v = row.get("theorprice")
        if v is None or v <= 0: v = row.get("last")
        try: return float(v) if v and v > 0 else 0.0
        except Exception: return 0.0

    with st.container(border=True):
        st.markdown("**Добавить позицию**")
        if not (_asset_now and _atype_now):
            st.warning("Сначала выберите актив и серию на вкладке «Доска».")
        else:
            _all_series = fetch_all_series_for_asset(_asset_now, _atype_now) or st.session_state.get("board_series_list", [])
            _series_labels = [format_series_label(s["expiry"]) for s in _all_series]
            _series_by_label = {lab: s for lab, s in zip(_series_labels, _all_series)}
            _default_series_idx = 0
            for _i, _s in enumerate(_all_series):
                if _s.get("code") == _series_now: _default_series_idx = _i; break

            with st.form("add_position_form", clear_on_submit=False):
                _f0c1, _f0c2 = st.columns([2, 1])
                with _f0c1:
                    if _series_labels:
                        _selected_label = st.selectbox("Серия (экспирация)", _series_labels,
                                                       index=_default_series_idx, key="form_series_select")
                        _selected_series = _series_by_label[_selected_label]
                        _selected_series_code = _selected_series["code"]
                        _selected_expiry = _selected_series["expiry"]
                    else:
                        _selected_series_code = _series_now
                        _selected_expiry = _expiry_now
                        st.text_input("Серия (экспирация)", value=_selected_expiry or "—",
                                      disabled=True, key="form_series_disp")
                with _f0c2:
                    st.text_input("Тип", value="Опцион", disabled=True, key="form_instr_type_disp")

                try:
                    board = fetch_optionboard(_asset_now, _atype_now, _selected_series_code)
                except Exception as e:
                    st.error(f"Не удалось загрузить доску: {e}"); board = None
                if board:
                    calls = board.get("call") or []; puts = board.get("put") or []
                    central = board.get("central_strike")
                    c_map = {c["strike"]: c for c in calls if c.get("strike") is not None}
                    p_map = {p["strike"]: p for p in puts if p.get("strike") is not None}
                    all_strikes = sorted(set(c_map.keys()) | set(p_map.keys()))
                    _f1c1, _f1c2 = st.columns(2)
                    with _f1c1: opt_type = st.selectbox("Опцион", ["Call", "Put"], key="form_opt_type")
                    with _f1c2:
                        side_ui = st.selectbox("Направление", ["Покупка", "Продажа"], key="form_side")
                        side = "Buy" if side_ui == "Покупка" else "Sell"
                    _f2c1, _f2c2 = st.columns(2)
                    with _f2c1:
                        default_idx = 0
                        if central is not None and all_strikes:
                            try: default_idx = all_strikes.index(min(all_strikes, key=lambda s: abs(float(s) - float(central))))
                            except ValueError: default_idx = 0
                        chosen_strike = st.selectbox("Страйк", all_strikes, index=default_idx, key="form_strike")
                    with _f2c2: qty_input = st.number_input("Кол-во", min_value=1, value=1, step=1, key="form_qty")
                    ref_opt = (c_map.get(chosen_strike, {}) if opt_type == "Call" else p_map.get(chosen_strike, {}))
                    _auto_price = _get_board_price(chosen_strike, opt_type, side, c_map, p_map)
                    _f4c1, _f4c2 = st.columns(2)
                    with _f4c1:
                        price_input = st.number_input("Цена, ₽ (0 = авто)", min_value=0.0, value=0.0,
                                                      step=0.01, format="%.4f", key="form_price")
                    with _f4c2:
                        st.text_input("Тикер", value=ref_opt.get("secid", "—"), disabled=True, key="form_ticker_disp")
                    use_auto_price = False
                    if chosen_strike is not None and _auto_price > 0:
                        _sign = "+" if side == "Buy" else "-"
                        _letter = "C" if opt_type == "Call" else "P"
                        _k_str = str(int(chosen_strike)) if float(chosen_strike).is_integer() else f"{chosen_strike:.2f}"
                        _label = f"{_sign}{_letter}{_k_str} {_auto_price:.4f}".replace(".", ",")
                        st.markdown(
                            f"<div style='background:#E3E9FE;border-radius:8px;padding:5px 9px;"
                            f"font-size:.75rem;color:#1E3A8A;margin:4px 0;font-family:var(--mono);'>"
                            f"Цена из доски: <b>{_label} ₽</b> ({'покупка' if side=='Buy' else 'продажа'}) · "
                            f"серия <b>{_selected_expiry}</b></div>",
                            unsafe_allow_html=True)
                        use_auto_price = st.checkbox("Авто-цена", value=False, key="form_use_auto_price")
                    submitted = st.form_submit_button("Добавить", type="primary", use_container_width=True)
                    if submitted:
                        if chosen_strike is None:
                            st.error("Укажите страйк.")
                        else:
                            final_pos_price = None; _src_label = ""
                            if use_auto_price and _auto_price > 0:
                                final_pos_price = float(_auto_price); _src_label = " (из доски)"
                            if final_pos_price is None and price_input > 0:
                                final_pos_price = float(price_input); _src_label = " (ручная)"
                            if final_pos_price is None or final_pos_price <= 0:
                                st.error("Укажите цену > 0.")
                            else:
                                signed_qty = int(qty_input) if side == "Buy" else -int(qty_input)
                                st.session_state.positions.append({
                                    "_id": _new_position_id(), "Тип инструмента": "Опцион",
                                    "Опцион": opt_type, "Направление": side, "Страйк": chosen_strike,
                                    "Эксп.": _selected_expiry, "Тикер": ref_opt.get("secid", "—"),
                                    "Кол-во": signed_qty, "Цена": float(final_pos_price),
                                    "Теор.цена": float(ref_opt.get("theorprice") or 0),
                                    "Дельта": ref_opt.get("delta"), "Гамма": ref_opt.get("gamma"),
                                    "Вега": ref_opt.get("vega"), "Тета": ref_opt.get("theta"),
                                    "Ро": ref_opt.get("rho"), "visible": True,
                                    "_vol": float(ref_opt.get("volatility") or 20.0),
                                    "_r": 0.0, "_q": 0.0,
                                    "_series_code": _selected_series_code,
                                    "_asset": _asset_now, "_atype": _atype_now,
                                })
                                st.success(f"{side_ui} {opt_type} {chosen_strike} × {qty_input} "
                                           f"по {final_pos_price:.4f}₽{_src_label} · серия {_selected_expiry}")
                                st.rerun()

    st.markdown("**Текущие позиции**")
    if not st.session_state.positions:
        st.caption("Портфель пуст.")
    else:
        _pos_rows = []
        for _idx, p in enumerate(st.session_state.positions):
            _q = int(p.get("Кол-во", 0)); _pr = float(p.get("Цена", 0)); _th = float(p.get("Теор.цена", 0))
            _instr = p.get("Тип инструмента", "Опцион"); _atype_p = p.get("_atype", _atype_now)
            _isBA = (_instr == "БА" or p.get("Опцион") == "БА")
            if _isBA: _c = 0.0; _pl = (_th - _pr) * _q
            else:
                _c = _calc_comm(_pr, qty=_q, instr_type=_instr, atype=_atype_p)
                _pl = (_th - _pr) * _q - _c
            _exp_disp = p.get("Эксп.", "—")
            try: _exp_disp = datetime.strptime(_exp_disp, "%Y-%m-%d").strftime("%d.%m.%y")
            except Exception: pass
            _pos_rows.append({
                "_id": p.get("_id", f"legacy_{_idx}"), "_idx": _idx, "☑": False,
                "👁": "👁" if p.get("visible", True) else "🚫",
                "Тип": "Опц" if _instr == "Опцион" else ("Фьюч" if _instr == "Фьючерс" else _instr[:4]),
                "О": p.get("Опцион", "—"), "K": p.get("Страйк"), "Эксп.": _exp_disp,
                "Тикер": p.get("Тикер", "—"), "Кол-во": _q, "Цена": round(_pr, 4),
                "Теор": round(_th, 4), "P&L": round(_pl, 2),
                "Δ": p.get("Дельта"), "Γ": p.get("Гамма"), "ν": p.get("Вега"),
                "Θ": p.get("Тета"), "ρ": p.get("Ро"), "Ком.": round(_c, 4),
            })
        _df_pos = pd.DataFrame(_pos_rows)
        _edited = st.data_editor(
            _df_pos.drop(columns=["_id", "_idx"]), key="pos_data_editor",
            use_container_width=True, hide_index=True,
            height=min(120 + 32 * len(_df_pos), 380), num_rows="fixed",
            column_config={
                "☑": st.column_config.CheckboxColumn("☑", width="small"),
                "👁": st.column_config.TextColumn("👁", width="small"),
                "Тип": st.column_config.TextColumn("Тип", width="small"),
                "О": st.column_config.TextColumn("О", width="small"),
                "K": st.column_config.NumberColumn("K", width="small", format="%.0f"),
                "Эксп.": st.column_config.TextColumn("Эксп.", width="small"),
                "Тикер": st.column_config.TextColumn("Тикер", width="small"),
                "Кол-во": st.column_config.NumberColumn("Кол-во", width="small", step=1, format="%d"),
                "Цена": st.column_config.NumberColumn("Цена", width="small", step=0.01, format="%.4f"),
                "Теор": st.column_config.NumberColumn("Теор", width="small", format="%.2f"),
                "P&L": st.column_config.NumberColumn("P&L", width="small", format="%+.2f"),
                "Δ": st.column_config.NumberColumn("Δ", width="small", format="%.2f"),
                "Γ": st.column_config.NumberColumn("Γ", width="small", format="%.2f"),
                "ν": st.column_config.NumberColumn("ν", width="small", format="%.2f"),
                "Θ": st.column_config.NumberColumn("Θ", width="small", format="%.2f"),
                "ρ": st.column_config.NumberColumn("ρ", width="small", format="%.2f"),
                "Ком.": st.column_config.NumberColumn("Ком.", width="small", format="%.4f"),
            })

        _bc1, _bc2, _bc3 = st.columns([1, 1, 2])
        with _bc1:
            if st.button("Удалить выбранное", use_container_width=True, key="btn_del_pos"):
                _to_del = [i for i, row in _edited.iterrows() if row.get("☑")]
                if _to_del:
                    st.session_state.positions = [p for i, p in enumerate(st.session_state.positions) if i not in _to_del]
                    st.rerun()
        with _bc2:
            if st.button("Видимость", use_container_width=True, key="btn_toggle_vis"):
                _to_toggle = [i for i, row in _edited.iterrows() if row.get("☑")]
                if _to_toggle:
                    for i in _to_toggle:
                        if i < len(st.session_state.positions):
                            st.session_state.positions[i]["visible"] = not st.session_state.positions[i].get("visible", True)
                    st.rerun()
        with _bc3:
            if st.button("Очистить портфель", use_container_width=True, key="btn_clear_pos"):
                st.session_state.positions = []
                st.rerun()

        _tot_pl = sum(r["P&L"] for r in _pos_rows)
        _tot_comm = sum(r["Ком."] for r in _pos_rows)
        _tot_delta = sum((p.get("Дельта") or 0) * p.get("Кол-во", 0) for p in st.session_state.positions
                         if p.get("visible", True) and p.get("Дельта") is not None)
        _tot_vega = sum((p.get("Вега") or 0) * p.get("Кол-во", 0) for p in st.session_state.positions
                        if p.get("visible", True) and p.get("Вега") is not None)
        _m1, _m2, _m3, _m4 = st.columns(4)
        _m1.metric("Σ P&L", f"{_tot_pl:+.2f} ₽")
        _m2.metric("Σ Комиссия", f"{_tot_comm:.2f} ₽")
        _m3.metric("Σ Δ", f"{_tot_delta:+.2f}")
        _m4.metric("Σ ν", f"{_tot_vega:+.2f}")

        st.markdown("**Payoff (на экспирацию)**")
        _visible_positions = [p for p in st.session_state.positions if p.get("visible", True)]
        if _visible_positions:
            _strikes_all = [float(p["Страйк"]) for p in _visible_positions if p.get("Страйк") is not None]
            if cur_price: _base = float(cur_price)
            elif _strikes_all: _base = sum(_strikes_all) / len(_strikes_all)
            else: _base = 100.0
            _lo = _base * 0.7 - (max(_strikes_all) * 0.05 if _strikes_all else 0)
            _hi = _base * 1.3 + (max(_strikes_all) * 0.05 if _strikes_all else 0)
            if _strikes_all:
                _lo = min(_lo, min(_strikes_all) * 0.95)
                _hi = max(_hi, max(_strikes_all) * 1.05)
            _prices_arr = np.linspace(_lo, _hi, 300)
            _payoff = compute_payoff(_visible_positions, _prices_arr, comm_func=COMM_FUNC)
            _breakevens = find_breakevens(_visible_positions, _lo, _hi, comm_func=COMM_FUNC)
            _fig_pay = go.Figure()

            _pos_pnl = np.where(_payoff >= 0, _payoff, 0)
            _neg_pnl = np.where(_payoff <= 0, _payoff, 0)

            _fig_pay.add_trace(go.Scatter(x=_prices_arr, y=_pos_pnl, mode="lines",
                                          line=dict(color="#0E9F6E", width=1),
                                          fill="tozeroy", fillcolor="rgba(0,220,80,0.22)",
                                          name="Прибыль", hoverinfo="skip"))
            _fig_pay.add_trace(go.Scatter(x=_prices_arr, y=_neg_pnl, mode="lines",
                                          line=dict(color="#E02424", width=1),
                                          fill="tozeroy", fillcolor="rgba(255,40,40,0.18)",
                                          name="Убыток", hoverinfo="skip"))

            _fig_pay.add_trace(go.Scatter(x=_prices_arr, y=_payoff, mode="lines",
                                          line=dict(color="#1D4ED8", width=2), name="P&L"))
            _fig_pay.add_hline(y=0, line=dict(color="#444", width=1))

            if cur_price:
                _fig_pay.add_vline(x=cur_price, line=dict(color="#C2740A", width=1, dash="dot"),
                                   annotation_text=f"Цена {cur_price:.2f}", annotation_position="top")
            for _be in _breakevens:
                _fig_pay.add_vline(x=_be, line=dict(color="#0E9F6E", width=1, dash="dash"),
                                   annotation_text=f"БУ {_be:.2f}", annotation_position="bottom")
            for _k in sorted(set(_strikes_all)):
                _fig_pay.add_vline(x=_k, line=dict(color="rgba(156,0,255,0.4)", width=1, dash="dot"))

            _fig_pay.update_layout(title=dict(text="P&L на экспирацию", font=dict(size=11)),
                                   height=360, margin=dict(l=6, r=6, t=28, b=12),
                                   plot_bgcolor="white", paper_bgcolor="white",
                                   hovermode="x unified", showlegend=False,
                                   xaxis=dict(fixedrange=True), yaxis=dict(fixedrange=True))
            st.plotly_chart(_fig_pay, use_container_width=True, key=f"payoff_chart_{_asset_now}_{_atype_now}",
                            config={"staticPlot": True, "displayModeBar": False, "displaylogo": False,
                                    "scrollZoom": False, "doubleClick": False, "showTips": False,
                                    "responsive": True})
        else:
            st.caption("Нет видимых позиций.")

        st.markdown("**График цены с зонами P&L**")
        try:
            _secid_chart = resolve_underlying_secid(_asset_now, _atype_now)
            _eng_chart, _mkt_chart = _get_engine_market(_atype_now)
        except Exception:
            _secid_chart = None; _eng_chart, _mkt_chart = "futures", "forts"
        if _secid_chart:
            _strikes_chart = sorted({float(p["Страйк"]) for p in _visible_positions
                                     if p.get("Страйк") is not None})
            _buy_lvl_chart = active_setup.get("buy_level") if active_setup else None
            _sell_lvl_chart = active_setup.get("sell_level") if active_setup else None

            _tf_sel_pos = st.selectbox(
                "Таймфрейм", TF_CODES, index=1,
                format_func=lambda x: TF_LABELS_MAP.get(x, x),
                key="pos_tf_select"
            )
            _tf_int_p, _tf_days_p = TF_PARAMS_MAP[_tf_sel_pos]
            _df_pos_chart = fetch_bars(_secid_chart, interval=_tf_int_p, days=_tf_days_p,
                                        engine=_eng_chart, market=_mkt_chart)
            render_exchange_chart(
                _df_pos_chart, _visible_positions,
                _buy_lvl_chart, _sell_lvl_chart,
                _strikes_chart,
                title=f"{_asset_now} ({_atype_now}) · {TF_LABELS_MAP[_tf_sel_pos]}",
                key=f"pos_chart_{_asset_now}_{_atype_now}_{_tf_sel_pos}",
                current_price=cur_price,
                comm_func=COMM_FUNC,
                interval=_tf_int_p,
                tf_code=_tf_sel_pos,
            )
        else:
            st.info("Не удалось определить инструмент для графиков.")

# ============================ ВКЛАДКА 4: ГРАФИК ============================
with tab_chart:
    st.markdown("### Кластерный анализ")
    _asset_chart = ticker.upper()
    _atype_chart = selected_category
    try:
        _secid = resolve_underlying_secid(_asset_chart, _atype_chart)
        _eng, _mkt = _get_engine_market(_atype_chart)
    except Exception:
        _secid = None; _eng, _mkt = "futures", "forts"

    if not _secid:
        st.warning("Не удалось определить инструмент.")
    elif src_a is None or src_b is None:
        st.info("Задайте A и B в боковом меню или выберите пресет — кластеры строятся только в диапазоне A–B.")
    else:
        _range_lo = min(float(src_a), float(src_b))
        _range_hi = max(float(src_a), float(src_b))

        _sens_slider = st.slider(
            "Порог объёма (%)", min_value=10, max_value=100, value=50,
            key="cluster_sens_slider",
            help="Правее — только крупнейшие POC-зоны · Левее — больше уровней",
        )

        _zoom_slider = st.slider(
            "Масштаб графика (видимые бары)", min_value=10, max_value=100, value=100, step=5,
            key="cluster_zoom_slider",
            help="Правее — вся история · Левее — увеличение последних баров"
        )

        _tf_sel_chart = st.selectbox(
            "Таймфрейм", TF_CODES, index=1,
            format_func=lambda x: TF_LABELS_MAP.get(x, x),
            key="cluster_tf_select"
        )
        _tf_int_c, _tf_days_c = TF_PARAMS_MAP[_tf_sel_chart]

        _h1_int, _h1_days = TF_PARAMS_MAP["H1"]
        _df_h1 = fetch_bars(_secid, interval=_h1_int, days=_h1_days,
                             engine=_eng, market=_mkt)

        if _df_h1.empty:
            _clusters_h1 = []
        else:
            _df_h1_ab = _df_h1[
                (_df_h1["high"] >= _range_lo) & (_df_h1["low"] <= _range_hi)
            ].reset_index(drop=True)
            if _df_h1_ab.empty:
                _clusters_h1 = []
            else:
                _clusters_h1 = calculate_volume_profile(
                    _df_h1_ab, tf_name="H1",
                    threshold_pct=_sens_slider, sensitivity=3.0,
                )

        _df_display = fetch_bars(_secid, interval=_tf_int_c, days=_tf_days_c,
                                  engine=_eng, market=_mkt)
        if _df_display.empty:
            st.info("Нет данных для графика.")
        else:
            _fig_cl = build_cluster_chart(
                _df_display, _clusters_h1, _range_lo, _range_hi,
                cur_price, TF_LABELS_MAP[_tf_sel_chart],
                _sens_slider,
                tf_code=_tf_sel_chart,
                zoom_pct=_zoom_slider,
            )
            st.plotly_chart(_fig_cl, use_container_width=True,
                            key=f"cluster_chart_{_asset_chart}_{_atype_chart}_{_tf_sel_chart}_{_zoom_slider}",
                            config={"staticPlot": True, "displayModeBar": False, "displaylogo": False,
                                    "scrollZoom": False, "doubleClick": False, "showTips": False,
                                    "responsive": True})

            if _clusters_h1:
                _min_c = min(c['low'] for c in _clusters_h1)
                _max_c = max(c['high'] for c in _clusters_h1)
                st.markdown(
                    f"<div style='background:#f0f4f8; border-radius:8px; padding:8px 14px; margin-top:10px; font-size:.85rem; text-align:center;'>"
                    f"Ценовой диапазон POC-кластеров: <b style='color:#0E9F6E;'>{fmt_px(_min_c, dec)}</b> – "
                    f"<b style='color:#E02424;'>{fmt_px(_max_c, dec)}</b>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            else:
                st.caption("Кластеры не найдены (попробуйте снизить порог объёма).")

            st.caption(
                f"Тикер: **{_asset_chart}** ({_atype_chart}) · Диапазон A–B: **{fmt_px(_range_lo, dec)} – {fmt_px(_range_hi, dec)}** · "
                f"POC-зон: **{len(_clusters_h1)}** · threshold: **{_sens_slider}%** · "
                f"кластеры на H1 внутри A–B · оранжевые полосы = уровни максимального объёма · "
                f"аномальные объёмы: D=синий, H1=зелёный, M10=красный"
            )

# ============================ ВКЛАДКА 5: ОПОВЕЩЕНИЯ ============================
with tab_alerts:
    st.markdown("### Все оповещения")
    if not summary_all:
        st.info("Нет данных.")
    else:
        if "alerts_view_mode" not in st.session_state:
            st.session_state.alerts_view_mode = "Таблица"
        _alerts_view = st.radio(
            "Вид оповещений", ["Таблица", "Карточки (мобильный)"],
            index=(0 if st.session_state.alerts_view_mode == "Таблица" else 1),
            horizontal=True, key="alerts_view_mode_radio",
            label_visibility="collapsed",
        )
        st.session_state.alerts_view_mode = _alerts_view

        _alerts_rows = []
        for x in summary_all:
            _alerts_rows.append({
                "Тикер": x["ticker"],
                "Направление": x["dir"],
                "Зона": ZONE_LABEL[x["zone"]][0] if x["zone"] else "—",
                "Цена": fmt_px(x["price"], dec) if x["price"] else "—",
                "A": fmt_px(x["a"], dec),
                "B": fmt_px(x["b"], dec),
                "Ур.покупок": fmt_px(x["level"], dec) if x["level"] else "—",
                "Стратегия": x["act"],
                "Состояние": {"reached": f"{BELL} отработано",
                              "armed": "⏳ ожидает",
                              "expired": "⌛ снят",
                              "none": "—"}.get(x["state"], "—"),
                "Движение": x.get("move") or "—",
                "Комментарий": x.get("comment") or "",
            })
        _df_alerts = pd.DataFrame(_alerts_rows)

        if _alerts_view == "Таблица":
            st.dataframe(_df_alerts, use_container_width=True, hide_index=True, height=520)
        else:
            for x in summary_all:
                _zn = ZONE_LABEL[x["zone"]][0] if x["zone"] else "—"
                _dir_emoji = DIR_EMOJI.get(x["dir"], "")
                _mv = move_tag_html(x.get("move"))
                _state_icon = {"reached": f"{BELL}", "armed": "⏳", "expired": "⌛", "none": "—"}.get(x["state"], "—")
                _state_txt = {"reached": "отработано", "armed": "ожидает", "expired": "снят", "none": "—"}.get(x["state"], "—")
                _state_color = {"reached": "#C2740A", "armed": "#1D4ED8", "expired": "#5A6577", "none": "#5A6577"}.get(x["state"], "#5A6577")

                with st.container(border=True):
                    st.markdown(
                        f"<div style='display:flex; justify-content:space-between; align-items:center;'>"
                        f"<div style='font-weight:800; font-size:1.05rem;'>{_dir_emoji} {x['ticker']}</div>"
                        f"<div style='font-family:var(--mono); font-weight:700; color:{_state_color};'>{_state_icon} {_state_txt}</div>"
                        f"</div>"
                        f"<div style='font-size:0.8rem; color:var(--muted); margin-top:4px;'>"
                        f"<b>Направление:</b> {x['dir']} · <b>Зона:</b> {_zn}<br>"
                        f"<b>A:</b> {fmt_px(x['a'], dec)} · <b>B:</b> {fmt_px(x['b'], dec)}<br>"
                        f"<b>Ур. покупок:</b> {fmt_px(x['level'], dec) if x['level'] else '—'}<br>"
                        f"<b>Стратегия:</b> {x['act']}<br>"
                        f"<b>Комментарий:</b> {x.get('comment') or '—'} {_mv}</div>",
                        unsafe_allow_html=True
                    )
        st.caption(f"Всего: **{len(_df_alerts)}** записей · сработало: **{hot_count}**")
