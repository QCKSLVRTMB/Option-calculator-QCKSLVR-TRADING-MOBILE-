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

DIR_EMOJI = {"BULL": "🟩", "BEAR": "🟥"}
ZONE_EMOJI = {1: "1️⃣", 2: "2️⃣", 3: "3️⃣"}
BELL = "🔔"
ZONE_LABEL = {1: ("Зона 1", "оптимальная"), 2: ("Зона 2", "повышенный риск"),
              3: ("Зона 3", "высокий риск")}
MOVE_CLASSES = {"Зигзаг": "move-zigzag", "Тенденция": "move-trend", "Волна": "move-wave"}

OPTION_STRATEGY = {
    ("BULL", 1): ("+C / −P", "Покупка Call / Продажа Put"),
    ("BULL", 2): ("+C×0.5 / −P×0.5", "Покупка Call / Продажа Put (×0.5)"),
    ("BULL", 3): ("−C / +P", "Продажа Call / Покупка Put (фиксация)"),
    ("BEAR", 1): ("+P / −C", "Покупка Put / Продажа Call"),
    ("BEAR", 2): ("+P×0.5 / −C×0.5", "Покупка Put / Продажа Call (×0.5)"),
    ("BEAR", 3): ("−P / +C", "Продажа Put / Покупка Call (фиксация)"),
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

DEFAULT_COMM_PCT = 3.0
DEFAULT_COMM_MIN = 20.0
LOT_SIZES = {"Акция": 1, "Фьючерс": 1, "Валюта": 1, "Товар": 1, "Индекс": 1}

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

def _side_from_qty(qty):
    if qty > 0: return "Buy"
    if qty < 0: return "Sell"
    return "—"

def _side_internal(side_ui):
    return {"Покупка": "Buy", "Продажа": "Sell"}.get(side_ui, side_ui)

def _new_position_id():
    return uuid.uuid4().hex[:8]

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
            "dir": "BULL" if a < b else "BEAR"}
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
    if d == "BULL":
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

def compute_payoff(positions, S_values, comm_func=None, anchor_expiry=None):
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
        if p.get("Опцион") == "БА":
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
            vol_leg = float(p.get("_vol", 20.0) or 20.0)
            r_leg = float(p.get("_r", 0.0) or 0.0)
            q_leg = float(p.get("_q", 0.0) or 0.0)
            price_at_anchor = np.array([_bs_price_np(Si, K, T_remaining, r_leg, vol_leg, q_leg, opt_type) for Si in S])
            pnl += (price_at_anchor - entry) * qty
    return pnl

def find_breakevens(positions, price_min, price_max, n=500, comm_func=None, anchor_expiry=None):
    prices = np.linspace(price_min, price_max, n)
    pnl = compute_payoff(positions, prices, comm_func=None, anchor_expiry=anchor_expiry)
    be = []
    for i in range(1, len(prices)):
        if pnl[i - 1] * pnl[i] < 0:
            denom = pnl[i] - pnl[i - 1]
            if abs(denom) > 1e-12:
                be.append(float(prices[i - 1] + (prices[i] - prices[i - 1]) * (-pnl[i - 1]) / denom))
    return be

# ============================ КОМИССИИ ============================
def calc_commission(premium, pct=DEFAULT_COMM_PCT, min_comm=DEFAULT_COMM_MIN, qty=1, atype="Акция"):
    if premium is None or premium <= 0: return 0.0
    lot = LOT_SIZES.get(atype, 1)
    turnover = abs(premium) * abs(qty) * lot
    return max((pct / 100.0) * turnover, min_comm)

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
            d = "BULL" if a < b else "BEAR"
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
    c_name = find_col("название", "тариф", "name")
    if c_name is None: c_name = 0
    c_broker = find_col("брокер", "broker")
    if c_broker is None: c_broker = 1
    c_pct = find_col("комиссия", "%", "pct", "rate", "прем")
    if c_pct is None: c_pct = 2
    c_min = find_col("мин", "min")
    if c_min is None: c_min = 3
    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}: continue
        broker = str(row.iloc[c_broker]).strip() if c_broker < raw.shape[1] else ""
        pct = parse_number(row.iloc[c_pct]) if c_pct < raw.shape[1] else None
        mn = parse_number(row.iloc[c_min]) if c_min < raw.shape[1] else None
        if pct is None: continue
        book[name] = {"broker": broker, "pct": pct, "min": mn if mn is not None else 20.0}
    meta["ok"] = True; return book, meta

def resolve_commission(tariff_name, book, default_pct, default_min):
    if not tariff_name: return default_pct, default_min, "", False
    if tariff_name in book:
        rec = book[tariff_name]; return rec["pct"], rec["min"], tariff_name, True
    key = tariff_name.lower()
    for name, rec in book.items():
        if name.lower() == key: return rec["pct"], rec["min"], name, True
    return default_pct, default_min, tariff_name, False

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
    df = df[df["begin"].dt.dayofweek < 5]  # Удаление выходных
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

@st.cache_data(ttl=10, show_spinner=False)
def fetch_last_price_from_iss(secid, asset_type_ui):
    if not secid: return {"last": None}
    engine, market = _get_engine_market(asset_type_ui)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "marketdata"}, timeout=15)
    if data is None: return {"last": None}
    md = data.get("marketdata", {})
    cols, rows = md.get("columns", []), md.get("data", [])
    if not rows or not cols: return {"last": None}
    rd = dict(zip(cols, rows[0]))
    for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN", "SETTLEPRICE"):
        val = rd.get(key)
        if val and val > 0: return {"last": float(val)}
    return {"last": None}

# ============================ КЛАСТЕРНЫЙ АНАЛИЗ ============================
def compute_clusters(df, price_min, price_max, sensitivity_abs):
    """Группирует бары в ценовые кластеры по close-цене."""
    if df is None or df.empty: return []
    mask = (df["high"] >= price_min) & (df["low"] <= price_max)
    df_in = df[mask].copy()
    if df_in.empty: return []
    df_in = df_in.sort_values("close").reset_index(drop=True)

    clusters = []
    current = {
        "price_low": float(df_in.iloc[0]["low"]),
        "price_high": float(df_in.iloc[0]["high"]),
        "price_center": float(df_in.iloc[0]["close"]),
        "volume": float(df_in.iloc[0]["volume"]),
        "count": 1,
        "first_date": df_in.iloc[0]["begin"],
        "last_date": df_in.iloc[0]["begin"],
    }
    for _, row in df_in.iloc[1:].iterrows():
        close = float(row["close"])
        if abs(close - current["price_center"]) <= sensitivity_abs:
            current["price_low"] = min(current["price_low"], float(row["low"]))
            current["price_high"] = max(current["price_high"], float(row["high"]))
            current["price_center"] = (
                current["price_center"] * current["count"] + close
            ) / (current["count"] + 1)
            current["volume"] += float(row["volume"])
            current["count"] += 1
            current["last_date"] = row["begin"]
        else:
            clusters.append(current)
            current = {
                "price_low": float(row["low"]),
                "price_high": float(row["high"]),
                "price_center": close,
                "volume": float(row["volume"]),
                "count": 1,
                "first_date": row["begin"],
                "last_date": row["begin"],
            }
    clusters.append(current)
    clusters.sort(key=lambda c: c["price_center"])
    return clusters

def build_cluster_chart(df, clusters, price_min, price_max,
                        current_price, tf_name, sensitivity):
    """Строит свечной график + объём + фиолетовые кластеры (прозрачность 25%)."""
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.05, row_heights=[0.75, 0.25],
        specs=[[{"secondary_y": True}], [{"secondary_y": False}]])

    fig.add_trace(go.Ohlc(
        x=df["begin"], open=df["open"], high=df["high"],
        low=df["low"], close=df["close"],
        increasing_line_color="black", decreasing_line_color="black",
        name="Цена", showlegend=False),
        row=1, col=1, secondary_y=False)

    fig.add_trace(go.Bar(
        x=df["begin"], y=df["volume"], marker_color="black",
        name="Объём", showlegend=False), row=2, col=1)

    # 🔧 Фиолетовые кластеры с фиксированной прозрачностью 25%
    for cl in clusters:
        fig.add_shape(
            type="rect",
            xref="x domain", x0=0, x1=1,
            yref="y", y0=cl["price_low"], y1=cl["price_high"],
            fillcolor="rgba(156, 0, 255, 0.25)",  # 25% прозрачность
            line=dict(color="rgba(156, 0, 255, 0.6)", width=1),
            layer="below", row=1, col=1)

    # Линии A и B
    fig.add_hline(y=price_min, line=dict(color="#0E9F6E", width=2, dash="dash"),
                  row=1, col=1,
                  annotation_text=f"A {price_min:.2f}",
                  annotation_position="bottom right",
                  annotation_font_color="#0E9F6E")
    fig.add_hline(y=price_max, line=dict(color="#E02424", width=2, dash="dash"),
                  row=1, col=1,
                  annotation_text=f"B {price_max:.2f}",
                  annotation_position="top right",
                  annotation_font_color="#E02424")

    # Текущая цена
    if current_price and current_price > 0:
        fig.add_hline(y=current_price,
                      line=dict(color="#1D4ED8", width=2, dash="dot"),
                      row=1, col=1)

    fig.update_layout(
        title=f"{tf_name} · кластеров: {len(clusters)} · чувств.: {sensitivity:.0f}/100",
        height=420,
        margin=dict(l=6, r=6, t=40, b=12),
        plot_bgcolor="white", paper_bgcolor="white",
        hovermode="x unified", showlegend=False)

    _x_min = df["begin"].min()
    _x_max = df["begin"].max()
    if pd.notna(_x_min) and pd.notna(_x_max):
        _step = df["begin"].diff().dropna().median() if len(df) >= 2 else pd.Timedelta(days=1)
        if pd.isna(_step) or _step <= pd.Timedelta(0):
            _step = pd.Timedelta(days=1)
        _x_ext = _x_max + _step * 5
        fig.update_xaxes(type="date", range=[_x_min, _x_ext],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                         rangeslider_visible=False, row=1, col=1)
        fig.update_xaxes(type="date", range=[_x_min, _x_ext],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)", row=2, col=1)

    return fig

# ============================ БИРЖЕВОЙ ГРАФИК ============================
def _render_chart(df, title, key, strikes, buy_level, sell_level, current_price):
    """Рисует свечной график + объём (без выходных)."""
    if df is None or df.empty:
        st.info(f"Нет данных для {title}"); return
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05,
                        row_heights=[0.75, 0.25], specs=[[{"secondary_y": True}], [{"secondary_y": False}]])
    fig.add_trace(go.Ohlc(x=df["begin"], open=df["open"], high=df["high"], low=df["low"],
                          close=df["close"], increasing_line_color="black",
                          decreasing_line_color="black", name="Цена", showlegend=False),
                  row=1, col=1, secondary_y=False)
    fig.add_trace(go.Bar(x=df["begin"], y=df["volume"], marker_color="black",
                         name="Объём", showlegend=False), row=2, col=1)
    fig.update_layout(title=dict(text=title, font=dict(size=11)), height=320,
                      margin=dict(l=6, r=6, t=28, b=12), plot_bgcolor="white",
                      paper_bgcolor="white", hovermode=False, showlegend=False)
    _x_min = df["begin"].min(); _x_max = df["begin"].max()
    if pd.notna(_x_min) and pd.notna(_x_max):
        _step = df["begin"].diff().dropna().median() if len(df) >= 2 else pd.Timedelta(days=1)
        if pd.isna(_step) or _step <= pd.Timedelta(0): _step = pd.Timedelta(days=1)
        _x_ext = _x_max + _step * 15
        fig.update_xaxes(type='date', range=[_x_min, _x_ext], showgrid=True,
                         gridcolor="rgba(0,0,0,0.05)", rangeslider_visible=False,
                         row=1, col=1, showspikes=False, fixedrange=True)
        fig.update_xaxes(type='date', range=[_x_min, _x_ext], showgrid=True,
                         gridcolor="rgba(0,0,0,0.05)", row=2, col=1, showspikes=False, fixedrange=True)
    if current_price:
        fig.add_hline(y=current_price, line=dict(color="#1D4ED8", width=2, dash="dash"), row=1, col=1)
    st.plotly_chart(fig, use_container_width=True, key=key,
                    config={"staticPlot": True, "displayModeBar": False, "displaylogo": False,
                            "scrollZoom": False, "doubleClick": False, "showTips": False, "responsive": True})

# ============================ СВОДКА ============================
def build_summary(tmap, prices):
    out = []
    for t, setups in tmap.items():
        price = prices.get(t)
        for s in setups:
            if s.get("dir") is None: continue
            z, info = determine_zone(price, s["a"], s["b"])
            direction = s["dir"]
            level = s.get("buy_level") if direction == "BULL" else s.get("sell_level")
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
.block-container{padding-top:1.4rem;padding-bottom:1.1rem;max-width:760px;}
#MainMenu,footer{visibility:hidden;}
header[data-testid="stHeader"]{display:none;}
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
.sum-row{display:flex;align-items:center;gap:5px;padding:4px;border-bottom:1px dashed var(--line);font-size:.7rem;line-height:1.15;}
.sum-row:last-child{border-bottom:none;}
.sum-row.hot{background:linear-gradient(96deg,var(--warn-soft),rgba(253,241,216,0));border-radius:5px;border-bottom-color:#EBC98A;}
.sum-row .tk{font-family:var(--mono);font-weight:700;color:var(--ink);}
.sum-row .cat{font-family:var(--mono);font-size:.6rem;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0;}
.sum-row .zn{font-size:.72rem;}
.sum-row .act{font-family:var(--mono);font-size:.62rem;font-weight:700;color:#1E3A8A;}
.sum-row .bell{font-family:var(--mono);font-size:.6rem;font-weight:700;color:#7A4B06;background:#FBE3B4;border:1px solid #E3B96B;border-radius:4px;padding:0 4px;white-space:nowrap;}
.sum-row .off{font-family:var(--mono);font-size:.58rem;color:var(--muted);background:var(--surface2);border-radius:4px;padding:0 4px;}
.sum-empty{font-size:.68rem;color:var(--muted);padding:6px 4px;font-family:var(--mono);}
.meta-note{font-family:var(--mono);font-size:.6rem;color:var(--warm);margin-top:4px;}
.move-tag{display:inline-block;font-family:var(--mono);font-size:.58rem;font-weight:700;padding:1px 5px;border-radius:3px;margin-left:3px;white-space:nowrap;}
.move-zigzag{background:var(--short-soft);color:var(--short-deep);border:1px solid #EFB3B3;}
.move-trend{background:var(--long-soft);color:var(--long-deep);border:1px solid #A9DFCB;}
.move-wave{background:var(--info-soft);color:#1E3A8A;border:1px solid #B9C6F7;}
@media (max-width:640px){
.block-container{padding-top:1.2rem!important;padding-bottom:.6rem!important;}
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
@media (max-width:360px){
.desk{grid-template-columns:118px 1fr;}
.lad-tick{font-size:.52rem;}
.app-title h1{font-size:.72rem;}
.app-title .sub{font-size:.5rem;}
.app-title .pulse{font-size:.52rem;padding:1px 6px;}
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
    op = "≤" if direction == "BULL" else "≥"
    if lvl_state == "reached":
        return f'<div class="lvl-line hit">{BELL} уровень {fmt_px(level, decimals)} отработан ({op})</div>'
    if lvl_state == "expired":
        return f'<div class="lvl-line off">уровень {fmt_px(level, decimals)} снят — цена за A</div>'
    return f'<div class="lvl-line">уровень {fmt_px(level, decimals)} · ждать {fmt_px(abs(price - level), decimals)}</div>'

def html_desk(ladder, src_label, zone_card, lvl_line):
    return (
        '<div class="desk">' + ladder +
        '<div class="desk-side"><span class="src-tag">' + src_label + '</span>' +
        zone_card + lvl_line + '</div></div>'
    )

def html_hit_banner(direction, price, level, move, comment, decimals):
    mv = move_tag_html(move)
    cmt = f' · 💬 <i>{comment}</i>' if comment else ""
    if direction == "BULL":
        txt = f"BULL: цена {fmt_px(price, decimals)} ≤ уровень покупок {fmt_px(level, decimals)}{mv}{cmt} — сигнал (покупка Call / продажа Put)"
    else:
        txt = f"BEAR: цена {fmt_px(price, decimals)} ≥ уровень продаж {fmt_px(level, decimals)}{mv}{cmt} — сигнал (покупка Put / продажа Call)"
    return f'<div class="hit-banner"><span class="b">{BELL}</span><span>{txt}</span></div>'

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
        f'<span class="tk">{em} {x["ticker"]}</span>'
        f'<span class="cat">{x["category"]}</span>{mv}'
        f'<span class="zn">{zn}</span>'
        f'<span class="act">{act}</span>{mark}</div>'
    )

def html_levels_block(setups, decimals):
    if not setups:
        return '<div class="ref"><div class="ref-row">Тикера нет в таблице</div></div>'
    rows = []
    for s in setups:
        cls = "🟩" if s.get("dir") == "BULL" else "🟥"
        a_t = fmt_px(s.get("a"), decimals)
        b_t = fmt_px(s.get("b"), decimals)
        bl = fmt_px(s.get("buy_level"), decimals) if s.get("buy_level") is not None else "—"
        sl = fmt_px(s.get("sell_level"), decimals) if s.get("sell_level") is not None else "—"
        mv = move_tag_html(s.get("move"))
        cmt = f' · 💬 <i>{s["comment"]}</i>' if s.get("comment") else ""
        dir_val = s.get("dir") or "—"
        rows.append(
            f'<div class="ref-row"><b>{cls} {dir_val}</b> '
            f'A {a_t} · B {b_t} · ур.п {bl} · ур.с {sl}{mv}{cmt}</div>'
        )
    return '<div class="ref">' + "".join(rows) + '</div>'

# ============================ СТРАНИЦА ============================
st.set_page_config(page_title="Калькулятор опционов QCKSLVR TRADING",
                   layout="centered", initial_sidebar_state="expanded")
st.markdown(APP_CSS, unsafe_allow_html=True)

if "cache_cleared_v1" not in st.session_state:
    st.cache_data.clear()
    st.session_state["cache_cleared_v1"] = True

# Загрузка данных
sheet_deposit, sheet_map, sheet_meta, tariff_name_raw = load_sheet_data()
option_comm_book, option_comm_meta = load_option_commissions()
comm_pct_opt, comm_min_opt, resolved_tariff_opt, tariff_found_opt = resolve_commission(
    tariff_name_raw, option_comm_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)

level_cells = sum(1 for ss in sheet_map.values() for s in ss
                  if s.get("buy_level") is not None or s.get("sell_level") is not None)
st.markdown(html_app_title(level_cells), unsafe_allow_html=True)

# ── ВЫБОР АКТИВА ──
sheet_tickers = sorted(sheet_map.keys())
if not sheet_tickers:
    st.warning("Таблица оповещений пуста или недоступна.")
    st.stop()

if "only_sheet_tickers" not in st.session_state:
    st.session_state["only_sheet_tickers"] = True
only_from_sheet = st.checkbox("Только тикеры из таблицы",
                              value=st.session_state["only_sheet_tickers"],
                              key="only_sheet_tickers_checkbox",
                              help="Если снято — показываются все тикеры MOEX")
st.session_state["only_sheet_tickers"] = only_from_sheet

if only_from_sheet:
    ticker_options = sheet_tickers
else:
    all_iss_tickers = []
    for cat_name, instruments in MOEX_INSTRUMENTS.items():
        for ticker_code, (cat, name) in instruments.items():
            all_iss_tickers.append(ticker_code)
    ticker_options = sorted(set(all_iss_tickers))

if not ticker_options:
    st.warning("Нет доступных тикеров.")
    st.stop()

ticker = st.selectbox("Тикер БА", ticker_options,
                      key="side_ticker", label_visibility="collapsed")
dec = 2
setups = sheet_map.get(ticker.upper(), [])

# ── ЦЕНЫ ТИКЕРОВ ──
@st.cache_data(ttl=30, show_spinner=False)
def _load_prices(tmap):
    prices = {}
    for t, ss in tmap.items():
        cat = ss[0].get("category", "Акция") if ss else "Акция"
        try:
            secid = resolve_underlying_secid(t.upper(), cat)
            if secid:
                eng, mkt = _get_engine_market(cat)
                p = get_last_close_price(secid, eng, mkt)
                if p: prices[t.upper()] = p
        except Exception: pass
    return prices

prices = _load_prices(sheet_map)
summary_all = build_summary(sheet_map, prices)
hot_count = sum(1 for x in summary_all if x["state"] == "reached")
cur_price = prices.get(ticker.upper())

# ── ОТЛОЖЕННОЕ ПРИМЕНЕНИЕ СЕТАПА (ДО сайдбара!) ──
_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None: st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None: st.session_state["point_b_input"] = float(_pending["b"])

# ── САЙДБАР ──
with st.sidebar:
    st.header("Депозит и риск на сделку")
    deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(sheet_deposit),
                              step=1000.0, format="%.2f", key="deposit_input")
    st.markdown(f'<div class="ref"><div class="ref-row">Таблица&nbsp;B1: <b>{fmt_n(sheet_deposit, 2)}</b> руб.</div></div>',
                unsafe_allow_html=True)
    risk_pct = st.number_input("Риск на сделку, %", min_value=0.1, max_value=100.0,
                               value=1.0, step=0.1, key="risk_pct_input")
    st.divider()
    st.header("Торговый тариф")
    if tariff_found_opt:
        st.markdown(f'<div class="ref"><div class="ref-row"><b>{resolved_tariff_opt}</b></div>'
                    f'<div class="ref-row">комиссия: {fmt_n(comm_pct_opt, 3)}% · мин. {fmt_n(comm_min_opt, 2)} ₽</div></div>',
                    unsafe_allow_html=True)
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
        acols = st.columns(min(3, len(setups)), gap="small")
        for i, s in enumerate(setups[:3]):
            dir_label = "🟩 BULL" if s.get("dir") == "BULL" else "🟥 BEAR"
            a_val = s.get("a")
            label = dir_label + " " + fmt_px(a_val, dec)
            if acols[i].button(label, key=f"apply_ab_{ticker}_{i}", use_container_width=True):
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
    cat_display = setups[0].get("category", "—") if setups else "—"
    st.markdown(html_strip(fmt_px(cur_price, dec), ticker.upper(), cat_display),
                unsafe_allow_html=True)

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
    direction = active_setup.get("dir")
    cur_level = active_setup.get("buy_level") if direction == "BULL" else active_setup.get("sell_level")
    cur_lvl_state = level_state(cur_price, {"level": cur_level, "a": src_a, "dir": direction})
elif manual_ab:
    d = "BULL" if src_a < src_b else "BEAR"
    for s in setups:
        if s.get("dir") == d:
            cur_level = s.get("buy_level") if d == "BULL" else s.get("sell_level")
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
        direction = s.get("dir")
        if direction is None: continue
        buy_lvl = s.get("buy_level"); sell_lvl = s.get("sell_level")
        if direction == "BULL" and buy_lvl is not None and cur_price <= buy_lvl:
            st.markdown(html_hit_banner("BULL", cur_price, buy_lvl, s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)
        if direction == "BEAR" and sell_lvl is not None and cur_price >= sell_lvl:
            st.markdown(html_hit_banner("BEAR", cur_price, sell_lvl, s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)

# ── ВКЛАДКИ (5 штук) ──
tab_calc, tab_board, tab_position, tab_chart, tab_alerts = st.tabs([
    "Калькулятор", "Доска", "Позиция", "График", "Оповещения",
])

# ============================ ВКЛАДКА 1: КАЛЬКУЛЯТОР ============================
with tab_calc:
    st.markdown("### Калькулятор опционов")
    _asset_canon = ticker.upper()
    _asset_type_ui = setups[0].get("category", "Фьючерс") if setups else "Фьючерс"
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
                    st.warning(f"⚠ Нет серий для **{_asset_canon}**.")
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
        _dir_emoji = "🟩" if active_setup.get("dir") == "BULL" else "🟥"
        st.markdown(
            f"<div style='background:#E3E9FE;border-radius:8px;padding:8px 12px;"
            f"font-size:.85rem;color:#1E3A8A;margin-bottom:8px;font-family:var(--mono);'>"
            f"<b>{_dir_emoji} {_asset_canon}</b> · {active_setup.get('dir')}<br>"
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
    _calc_html_path = Path("index.html")
    if not _calc_html_path.exists():
        st.error("Файл `index.html` не найден.")
    else:
        try:
            calc_html = _calc_html_path.read_text(encoding="utf-8")
            placeholder_pattern = r"/\*\s*__INJECT_PLACEHOLDER__\s*\*/\s*\{\s*\}"
            if not re.search(placeholder_pattern, calc_html):
                st.warning("⚠ В index.html не найден плейсхолдер.")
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
    _board_cat = setups[0].get("category", "Фьючерс") if setups else "Фьючерс"
    _board_loaded_for = st.session_state.get("board_autoloaded_for", (None, None))
    _need_reload = _board_asset and (_board_asset, _board_cat) != _board_loaded_for
    if _need_reload and _board_asset:
        with st.spinner(f"Загрузка серий {_board_asset}…"):
            try:
                _new_series = fetch_optionseries(_board_asset, _board_cat)
                st.session_state.board_series_list = _new_series or []
                st.session_state.board_autoloaded_for = (_board_asset, _board_cat)
                if _new_series and not st.session_state.board_series_code:
                    _s_first = sorted(_new_series, key=lambda x: x.get("expiry", ""))[0]
                    st.session_state.board_series_code = _s_first["code"]
                    st.session_state.board_expiry = _s_first["expiry"]
                if not _new_series:
                    st.warning(f"⚠ Нет серий для **{_board_asset}**.")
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
            st.markdown(f"##### Доска: **{_board_asset}** · {format_series_label(_active_expiry)}")
            highlight_on = st.toggle("🎨 Подсветка", value=True, key="board_highlight")
            try: board = fetch_optionboard(_board_asset, _board_cat, _active_series_code)
            except Exception as e: st.error(f"Не удалось загрузить доску: {e}"); board = None
            if board:
                calls = board.get("call") or []; puts = board.get("put") or []
                central = board.get("central_strike")
                strikes = sorted({c["strike"] for c in calls} | {p["strike"] for p in puts})
                c_map = {c["strike"]: c for c in calls}; p_map = {p["strike"]: p for p in puts}
                rows = []
                for _k in strikes:
                    _c = c_map.get(_k, {}); _p = p_map.get(_k, {})
                    _iv = _c.get("volatility") or _p.get("volatility")
                    rows.append({
                        "C_Tk": _c.get("secid", "—"), "C_ρ": _c.get("rho"), "C_Θ": _c.get("theta"),
                        "C_ν": _c.get("vega"), "C_Γ": _c.get("gamma"), "C_Δ": _c.get("delta"),
                        "C_Теор": _c.get("theorprice"), "C_Посл": _c.get("last"),
                        "C_Оф": _c.get("offer"), "C_Бид": _c.get("bid"),
                        "K": _k, "IV%": _iv,
                        "P_Бид": _p.get("bid"), "P_Оф": _p.get("offer"), "P_Посл": _p.get("last"),
                        "P_Теор": _p.get("theorprice"), "P_Δ": _p.get("delta"), "P_Γ": _p.get("gamma"),
                        "P_ν": _p.get("vega"), "P_Θ": _p.get("theta"), "P_ρ": _p.get("rho"),
                        "P_Tk": _p.get("secid", "—"),
                    })
                df = pd.DataFrame(rows)
                def _delta_color(delta):
                    if not isinstance(delta, (int, float)): return None
                    d = abs(delta)
                    if 0.25 <= d <= 0.45: return "#00c73c"
                    if (0.15 <= d < 0.25) or (0.45 < d <= 0.55): return "#f5c100"
                    return "#e63946"
                def _bid_offer_color(price, theor, is_bid):
                    if not isinstance(price, (int, float)) or not isinstance(theor, (int, float)): return None
                    if price <= 0 or theor <= 0: return None
                    if is_bid and price > theor: return "#fb92f0"
                    if (not is_bid) and price < theor: return "#9c00ff"
                    return None
                def style_row(row):
                    _strike = float(row["K"])
                    is_central = central is not None and abs(_strike - float(central)) < 0.01
                    styles = []
                    for col in row.index:
                        style = ""
                        if col.startswith("C_"): style = "background-color: #dbf3df"
                        elif col.startswith("P_"): style = "background-color: #ffcdce"
                        if col == "K" and is_central: style = "background-color:#e3e7ec;font-weight:700"
                        elif col == "IV%" and is_central: style = "background-color:#e3e7ec;font-weight:700"
                        if highlight_on:
                            if col in ("C_Δ", "P_Δ"):
                                c = _delta_color(row[col])
                                if c: style = f"background-color:{c};color:white;font-weight:600"
                            elif col in ("C_Бид", "P_Бид", "C_Оф", "P_Оф"):
                                _opt = c_map.get(_strike, {}) if col.startswith("C_") else p_map.get(_strike, {})
                                _theor = _opt.get("theorprice")
                                _is_bid = col.endswith("_Бид")
                                c = _bid_offer_color(row[col], _theor, _is_bid)
                                if c: style = f"background-color:{c};color:white;font-weight:700"
                        styles.append(style)
                    return styles
                column_display = {
                    "C_Tk": st.column_config.TextColumn("Тк", width=60),
                    "C_ρ": st.column_config.NumberColumn("ρ", width=55, format="%.2f"),
                    "C_Θ": st.column_config.NumberColumn("Θ", width=55, format="%.2f"),
                    "C_ν": st.column_config.NumberColumn("ν", width=55, format="%.2f"),
                    "C_Γ": st.column_config.NumberColumn("Γ", width=55, format="%.2f"),
                    "C_Δ": st.column_config.NumberColumn("Δ", width=55, format="%.2f"),
                    "C_Теор": st.column_config.NumberColumn("Теор", width=60, format="%.2f"),
                    "C_Посл": st.column_config.NumberColumn("Посл", width=60, format="%.2f"),
                    "C_Оф": st.column_config.NumberColumn("Оф", width=55, format="%.2f"),
                    "C_Бид": st.column_config.NumberColumn("Бид", width=55, format="%.2f"),
                    "K": st.column_config.NumberColumn("K", width=60, format="%.0f"),
                    "IV%": st.column_config.NumberColumn("IV%", width=55, format="%.1f"),
                    "P_Бид": st.column_config.NumberColumn("Бид", width=55, format="%.2f"),
                    "P_Оф": st.column_config.NumberColumn("Оф", width=55, format="%.2f"),
                    "P_Посл": st.column_config.NumberColumn("Посл", width=60, format="%.2f"),
                    "P_Теор": st.column_config.NumberColumn("Теор", width=60, format="%.2f"),
                    "P_Δ": st.column_config.NumberColumn("Δ", width=55, format="%.2f"),
                    "P_Γ": st.column_config.NumberColumn("Γ", width=55, format="%.2f"),
                    "P_ν": st.column_config.NumberColumn("ν", width=55, format="%.2f"),
                    "P_Θ": st.column_config.NumberColumn("Θ", width=55, format="%.2f"),
                    "P_ρ": st.column_config.NumberColumn("ρ", width=55, format="%.2f"),
                    "P_Tk": st.column_config.TextColumn("Тк", width=60),
                }
                st.markdown(
                    "<style>"
                    "div[data-testid='stDataFrame'] div[role='gridcell']{font-size:10px!important;padding:1px 2px!important;}"
                    "div[data-testid='stDataFrame'] div[role='columnheader']{font-size:10px!important;padding:1px 2px!important;}"
                    "</style>", unsafe_allow_html=True)
                st.dataframe(
                    df.style.apply(style_row, axis=1).format({"K": "{:.0f}", "IV%": "{:.1f}"}, precision=2, na_rep="—"),
                    column_config=column_display, use_container_width=True, height=520, hide_index=True)
                st.caption(f"Центр: **{central if central is not None else '—'}** · {len(df)} страйков · 👉 тяните таблицу влево")
                st.markdown("##### Улыбка волатильности")
                try: points = fetch_volatility_graph(_board_asset, _active_series_code, _board_cat)
                except Exception: points = []
                if points:
                    strikes_g = [p["strike"] for p in points]; vols_g = [p["volatility"] for p in points]
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(x=strikes_g, y=vols_g, mode="lines+markers",
                                             line=dict(color="#2c7da0", width=2),
                                             fill="tozeroy", fillcolor="rgba(44,125,160,0.1)", name="IV, %"))
                    fig.update_layout(title=dict(text="Улыбка IV", font=dict(size=11)),
                                      xaxis_title="Страйк", yaxis_title="IV, %", height=280,
                                      margin=dict(l=6, r=6, t=28, b=12),
                                      xaxis=dict(tickformat=".0f", fixedrange=True),
                                      yaxis=dict(tickformat=".2f", fixedrange=True), hovermode=False)
                    st.plotly_chart(fig, use_container_width=True,
                                    config={"staticPlot": True, "displayModeBar": False, "displaylogo": False,
                                            "scrollZoom": False, "doubleClick": False, "showTips": False, "responsive": True})
                else:
                    st.caption("Данные улыбки недоступны.")

# ============================ ВКЛАДКА 3: ПОЗИЦИЯ ============================
with tab_position:
    st.markdown("### Управление позицией")
    if "positions" not in st.session_state: st.session_state.positions = []
    _asset_now = ticker.upper()
    _atype_now = setups[0].get("category", "Фьючерс") if setups else "Фьючерс"

    def _calc_comm(price, qty=1, instr_type="Опцион", atype=None):
        if atype is None: atype = instr_type if instr_type in LOT_SIZES else "Акция"
        return calc_commission(price, pct=comm_pct_opt, min_comm=comm_min_opt, qty=qty, atype=atype)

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

    # 🔧 ВЫБОР СЕРИИ ДЛЯ КАЛЕНДАРНОГО СПРЕДА
    st.markdown("#### 📅 Выбор опционной серии")
    _all_series_pos = fetch_all_series_for_asset(_asset_now, _atype_now) or []
    if not _all_series_pos:
        st.warning(f"Нет доступных серий для {_asset_now} ({_atype_now}). Сначала загрузите серии на вкладке «Доска».")
    else:
        _series_labels_pos = [format_series_label(s["expiry"]) for s in _all_series_pos]
        _series_by_label_pos = {lab: s for lab, s in zip(_series_labels_pos, _all_series_pos)}
        _current_series_pos = st.session_state.get("board_series_code", "")
        _current_idx_pos = 0
        for _i, _s in enumerate(_all_series_pos):
            if _s.get("code") == _current_series_pos:
                _current_idx_pos = _i; break
        _selected_series_label = st.selectbox(
            "Серия опциона (для календарного спреда можно выбирать разные серии)",
            _series_labels_pos,
            index=_current_idx_pos,
            key="position_series_select",
            help="Выберите серию для этой ноги. Для календарного спреда добавьте вторую ногу с другой серией."
        )
        _selected_series_pos = _series_by_label_pos[_selected_series_label]
        _series_now = _selected_series_pos["code"]
        _expiry_now = _selected_series_pos["expiry"]
        st.session_state["board_series_code"] = _series_now
        st.session_state["board_expiry"] = _expiry_now
        try:
            _exp_d = datetime.strptime(_expiry_now, "%Y-%m-%d").date()
            _days_to = (_exp_d - date.today()).days
            _days_color = "#d32f2f" if _days_to < 14 else ("#e6a500" if _days_to < 30 else "#00a651")
            st.caption(f"Выбрана серия: **{_selected_series_label}** (код: {_series_now}) · "
                       f"до экспирации: <b style='color:{_days_color};'>{_days_to} дн.</b>")
        except Exception:
            st.caption(f"Выбрана серия: **{_selected_series_label}** (код: {_series_now})")

        with st.container(border=True):
            st.markdown("**➕ Добавить позицию**")
            try: board = fetch_optionboard(_asset_now, _atype_now, _series_now)
            except Exception as e: st.error(f"Не удалось загрузить доску: {e}"); board = None
            if board:
                calls = board.get("call") or []; puts = board.get("put") or []
                central = board.get("central_strike")
                c_map = {c["strike"]: c for c in calls if c.get("strike") is not None}
                p_map = {p["strike"]: p for p in puts if p.get("strike") is not None}
                all_strikes = sorted(set(c_map.keys()) | set(p_map.keys()))
                with st.form("add_position_form", clear_on_submit=False):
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
                    use_auto_price = True
                    if chosen_strike is not None and _auto_price > 0:
                        _sign = "+" if side == "Buy" else "-"
                        _letter = "C" if opt_type == "Call" else "P"
                        _k_str = str(int(chosen_strike)) if float(chosen_strike).is_integer() else f"{chosen_strike:.2f}"
                        _label = f"{_sign}{_letter}{_k_str} {_auto_price:.4f}".replace(".", ",")
                        st.markdown(
                            f"<div style='background:#E3E9FE;border-radius:8px;padding:5px 9px;"
                            f"font-size:.75rem;color:#1E3A8A;margin:4px 0;font-family:var(--mono);'>"
                            f"Цена из доски: <b>{_label} ₽</b> ({'покупка' if side=='Buy' else 'продажа'})</div>",
                            unsafe_allow_html=True)
                        use_auto_price = st.checkbox("🎯 Авто-цена", value=True, key="form_use_auto_price")
                    submitted = st.form_submit_button("➕ Добавить", type="primary", use_container_width=True)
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
                                    "Эксп.": _expiry_now, "Тикер": ref_opt.get("secid", "—"),
                                    "Кол-во": signed_qty, "Цена": float(final_pos_price),
                                    "Теор.цена": float(ref_opt.get("theorprice") or 0),
                                    "Дельта": ref_opt.get("delta"), "Гамма": ref_opt.get("gamma"),
                                    "Вега": ref_opt.get("vega"), "Тета": ref_opt.get("theta"),
                                    "Ро": ref_opt.get("rho"), "visible": True,
                                    "_vol": float(ref_opt.get("volatility") or 20.0),
                                    "_r": 0.0, "_q": 0.0,
                                    "_series_code": _series_now, "_asset": _asset_now, "_atype": _atype_now,
                                })
                                st.success(f"✓ {side_ui} {opt_type} {chosen_strike} × {qty_input} по {final_pos_price:.4f}₽{_src_label}")
                                st.rerun()

    st.markdown("**📋 Текущие позиции**")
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
            },
            disabled=["Тип", "О", "K", "Эксп.", "Тикер", "Теор", "P&L", "Δ", "Γ", "ν", "Θ", "ρ", "Ком.", "👁"])
        _apply_changes = False
        if _edited is not None and len(_edited) == len(_pos_rows):
            _to_remove = []
            for _i, _row in _edited.iterrows():
                _orig = _pos_rows[_i]
                if _orig["Кол-во"] != _row["Кол-во"] or _orig["Цена"] != _row["Цена"]:
                    st.session_state.positions[_orig["_idx"]]["Кол-во"] = int(_row["Кол-во"])
                    st.session_state.positions[_orig["_idx"]]["Цена"] = float(_row["Цена"])
                    st.session_state.positions[_orig["_idx"]]["Направление"] = _side_from_qty(int(_row["Кол-во"]))
                    _apply_changes = True
                if bool(_row["☑"]):
                    _to_remove.append(_orig["_idx"]); _apply_changes = True
            if _to_remove:
                for _rm in sorted(_to_remove, reverse=True): st.session_state.positions.pop(_rm)
            if _apply_changes: st.rerun()
        _btn_r1, _btn_r2 = st.columns(2)
        with _btn_r1:
            if st.button("🔄 Обновить из доски", use_container_width=True, key="positions_refresh_btn"):
                for _p in st.session_state.positions:
                    _instr_p = _p.get("Тип инструмента", "Опцион")
                    if _instr_p != "Опцион": continue
                    _asset_p = _p.get("_asset") or _asset_now
                    _atype_p = _p.get("_atype") or _atype_now
                    _scode_p = _p.get("_series_code") or _series_now
                    if not (_asset_p and _atype_p and _scode_p): continue
                    try: _board_p = fetch_optionboard(_asset_p, _atype_p, _scode_p)
                    except Exception: continue
                    _side_p = "Call" if _p.get("Опцион") == "Call" else "Put"
                    _src_p = _board_p.get("call") if _side_p == "Call" else _board_p.get("put")
                    _row_p = next((x for x in (_src_p or []) if x.get("strike") == _p.get("Страйк")), None)
                    if _row_p is None: continue
                    _p["Теор.цена"] = float(_row_p.get("theorprice") or 0)
                    _p["Дельта"] = _row_p.get("delta"); _p["Гамма"] = _row_p.get("gamma")
                    _p["Вега"] = _row_p.get("vega"); _p["Тета"] = _row_p.get("theta")
                    _p["Ро"] = _row_p.get("rho"); _p["_vol"] = float(_row_p.get("volatility") or 20.0)
                st.success("✅ Обновлено."); st.rerun()
        with _btn_r2:
            if st.button("🗑 Очистить всё", use_container_width=True, key="positions_clear_all"):
                st.session_state.positions = []; st.rerun()
        _tot_pnl = _tot_delta = _tot_gamma = 0.0; _tot_vega = _tot_theta = 0.0
        for p in st.session_state.positions:
            _q = int(p.get("Кол-во", 0)); _pr = float(p.get("Цена", 0)); _th = float(p.get("Теор.цена", 0))
            _instr = p.get("Тип инструмента", "Опцион"); _atype_p = p.get("_atype", _atype_now)
            _isBA = (_instr == "БА" or p.get("Опцион") == "БА")
            if _isBA: _pl = (_th - _pr) * _q
            else:
                _c = _calc_comm(_pr, qty=_q, instr_type=_instr, atype=_atype_p)
                _pl = (_th - _pr) * _q - _c
            _tot_pnl += _pl
            _tot_delta += (p.get("Дельта") or 0) * _q; _tot_gamma += (p.get("Гамма") or 0) * _q
            _tot_vega += (p.get("Вега") or 0) * _q; _tot_theta += (p.get("Тета") or 0) * _q
        _pnl_color = "#00a651" if _tot_pnl > 0 else ("#d32f2f" if _tot_pnl < 0 else "#333")
        st.markdown(
            f"<div style='background:#f9fbfd;border-radius:8px;padding:6px 8px;font-size:.78rem;"
            f"display:flex;gap:8px;flex-wrap:wrap;justify-content:space-around;'>"
            f"<span>P&L: <b style='color:{_pnl_color};'>{_tot_pnl:+,.2f}₽</b></span>"
            f"<span>Δ: <b>{_tot_delta:+.2f}</b></span><span>Γ: <b>{_tot_gamma:+.3f}</b></span>"
            f"<span>ν: <b>{_tot_vega:+.2f}</b></span><span>Θ: <b>{_tot_theta:+.2f}</b></span></div>",
            unsafe_allow_html=True)
    st.markdown("**📈 Профиль позиции**")
    payoff_positions = [p for p in st.session_state.positions if p.get("visible", True)]
    if not payoff_positions:
        st.caption("Нет видимых позиций.")
    else:
        _all_exp = []
        for p in payoff_positions:
            _e = p.get("Эксп.", "—")
            if _e and _e != "—":
                try: _all_exp.append(datetime.strptime(_e, "%Y-%m-%d").date())
                except Exception: pass
        _anchor_date = max(_all_exp) if _all_exp else None
        _anchor_str = _anchor_date.strftime("%Y-%m-%d") if _anchor_date else None
        F_current = st.session_state.get("_current_market_price")
        all_pos_strikes = sorted({float(p["Страйк"]) for p in payoff_positions if p.get("Страйк") is not None})
        if not all_pos_strikes:
            _ba_prices = [float(p["Цена"]) for p in payoff_positions if p.get("Опцион") == "БА"]
            if _ba_prices: all_pos_strikes = _ba_prices
        if not all_pos_strikes: st.caption("Нет данных.")
        else:
            _range_pts = list(all_pos_strikes)
            if F_current: _range_pts.append(F_current)
            s_min = min(_range_pts) * 0.85; s_max = max(_range_pts) * 1.15
            S_arr = np.linspace(s_min, s_max, 400)
            pnl_arr = compute_payoff(payoff_positions, S_arr, comm_func=None, anchor_expiry=_anchor_str)
            be_points = find_breakevens(payoff_positions, s_min, s_max, comm_func=None, anchor_expiry=_anchor_str)
            fig_pf = go.Figure()
            fig_pf.add_trace(go.Scatter(x=S_arr, y=np.where(pnl_arr >= 0, pnl_arr, 0),
                                        fill="tozeroy", fillcolor="rgba(14,159,110,0.20)",
                                        line=dict(width=0), mode="lines", name="Прибыль", hoverinfo="skip"))
            fig_pf.add_trace(go.Scatter(x=S_arr, y=np.where(pnl_arr <= 0, pnl_arr, 0),
                                        fill="tozeroy", fillcolor="rgba(224,36,36,0.20)",
                                        line=dict(width=0), mode="lines", name="Убыток", hoverinfo="skip"))
            fig_pf.add_trace(go.Scatter(x=S_arr, y=pnl_arr, mode="lines",
                                        line=dict(color="#1D4ED8", width=2.5), name="Экспирация",
                                        hovertemplate="БА: %{x:.2f} ₽<br>P&L: %{y:+,.2f} ₽<extra></extra>"))
            fig_pf.add_hline(y=0, line_dash="dot", line_color="#5A6577", line_width=1)
            for _k in all_pos_strikes:
                fig_pf.add_vline(x=_k, line_dash="dash", line_color="#9c00ff", line_width=1, opacity=0.4)
            if F_current:
                fig_pf.add_vline(x=F_current, line_dash="dot", line_color="#1D4ED8", line_width=1.8)
            for be in be_points:
                fig_pf.add_vline(x=be, line_dash="dot", line_color="#0E9F6E", line_width=1.2, opacity=0.7)
            fig_pf.update_layout(
                title=dict(text="Профиль позиции (без комиссии)", font=dict(size=11)),
                xaxis_title="Цена БА, ₽", yaxis_title="P&L, ₽", height=340,
                margin=dict(l=6, r=6, t=28, b=12),
                xaxis=dict(tickformat=".0f", fixedrange=True, showspikes=True, spikemode="across",
                           spikesnap="cursor", spikecolor="#1D4ED8", spikethickness=2, spikedash="solid"),
                yaxis=dict(tickformat=".2f", fixedrange=True, showspikes=True, spikemode="across",
                           spikesnap="cursor", spikecolor="#888888", spikethickness=1, spikedash="dot"),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=9)),
                hovermode="x unified", dragmode=False)
            st.plotly_chart(fig_pf, use_container_width=True,
                            config={"staticPlot": False, "displayModeBar": False, "displaylogo": False,
                                    "scrollZoom": False, "doubleClick": False, "showTips": False, "responsive": True})
            _m1, _m2, _m3 = st.columns(3)
            with _m1: st.metric("Макс +", f"{float(np.max(pnl_arr)):+,.0f} ₽")
            with _m2: st.metric("Макс −", f"{float(np.min(pnl_arr)):+,.0f} ₽")
            with _m3: st.metric("ТБ", f"{len(be_points)} шт.")

    # 🔧 БИРЖЕВЫЕ ГРАФИКИ ПОД СПОЙЛЕРАМИ
    st.markdown("**📊 Биржевые графики**")
    try:
        _eng, _mkt = _get_engine_market(_atype_now)
        _secid_ch = resolve_underlying_secid(_asset_now, _atype_now) or _asset_now
        _df_d1 = fetch_bars(_secid_ch, interval=24, days=180, engine=_eng, market=_mkt)
        _df_h1 = fetch_bars(_secid_ch, interval=60, days=25, engine=_eng, market=_mkt)
        _current_price_ch = st.session_state.get("_current_market_price")
        for _df, _title, _key in ((_df_d1, f"D1 — {_asset_now}", "chart_d1_tab"),
                                  (_df_h1, f"H1 — {_asset_now}", "chart_h1_tab")):
            if _df is None or _df.empty: continue
            with st.expander(f"📈 {_title}", expanded=False):
                _render_chart(_df, _title, _key, [], 0.0, 0.0, _current_price_ch)
    except Exception as e:
        st.warning(f"Не удалось построить графики: {e}")

# ============================ ВКЛАДКА 4: ГРАФИК С КЛАСТЕРАМИ ============================
with tab_chart:
    st.markdown("### 📊 График с кластерным анализом")
    st.caption(
        "Кластеры строятся по диапазону точек A и B из таблицы оповещений (или из ручного ввода в сайдбаре). "
        "Бегунок чувствительности общий для всех таймфреймов."
    )

    _chart_asset = ticker.upper()
    _chart_cat = setups[0].get("category", "Фьючерс") if setups else "Фьючерс"

    # Определяем диапазон A-B (только из пресета таблицы или ручного ввода)
    if active_setup:
        a_val = active_setup.get("a")
        b_val = active_setup.get("b")
    elif manual_ab:
        a_val, b_val = src_a, src_b
    else:
        a_val = b_val = None

    if a_val is None or b_val is None or a_val == b_val:
        st.warning(
            "Задайте точки A и B в сайдбаре (или выберите актив из таблицы с уровнями). "
            "Без диапазона кластеры не строятся."
        )
    else:
        price_min = min(a_val, b_val)
        price_max = max(a_val, b_val)
        price_range = price_max - price_min

        st.markdown(
            f"<div style='background:#eef6fb; border-radius:8px; "
            f"padding:8px 14px; font-size:.85rem; color:#1c5a7a; "
            f"border-left:4px solid #1e88e5; margin-bottom:12px;'>"
            f"<b>Диапазон анализа:</b> {price_min:.2f} — {price_max:.2f} "
            f"(размах {price_range:.2f} п.)</div>",
            unsafe_allow_html=True)

        # 🔧 Бегунок чувствительности: 0-100, по умолчанию 50 (посередине)
        # Вправо (100) → POC режим (один крупный кластер)
        # Влево (0) → высокая детализация (много мелких кластеров)
        sensitivity = st.slider(
            "🎚️ Чувствительность кластеров",
            min_value=0, max_value=100, value=50, step=1,
            key="chart_cluster_sensitivity",
            help="Влево (0) — высокая детализация (много мелких кластеров). "
                 "Вправо (100) — POC режим (один крупный кластер)."
        )
        # Преобразование: sensitivity_abs = price_range * sensitivity / 100 * 0.2
        # При sensitivity=50: 10% от диапазона
        # При sensitivity=100: 20% от диапазона (POC)
        # При sensitivity=0: 0% (каждый бар отдельный кластер)
        sensitivity_abs = price_range * sensitivity / 100.0 * 0.2

        # Загрузка баров (выходные уже удалены в fetch_bars)
        try:
            _eng, _mkt = _get_engine_market(_chart_cat)
            _secid = resolve_underlying_secid(_chart_asset, _chart_cat) or _chart_asset
            _df_d = fetch_bars(_secid, interval=24, days=365, engine=_eng, market=_mkt)
            _df_h1 = fetch_bars(_secid, interval=60, days=180, engine=_eng, market=_mkt)
            _df_m10 = fetch_bars(_secid, interval=10, days=30, engine=_eng, market=_mkt)
            _current_price = get_last_close_price(_secid, _eng, _mkt)
        except Exception as e:
            st.error(f"Не удалось загрузить данные: {e}")
            _df_d = _df_h1 = _df_m10 = pd.DataFrame()
            _current_price = None

        _tf_configs = [
            ("D1", _df_d, "Дневной (D)", 420),
            ("H1", _df_h1, "Часовой (H1)", 380),
            ("M10", _df_m10, "10 минут (M10)", 340),
        ]

        for tf_key, df, tf_name, height in _tf_configs:
            st.markdown(f"#### {tf_name}")
            if df is None or df.empty:
                st.caption(f"Нет данных для {tf_name}")
                continue

            clusters = compute_clusters(df, price_min, price_max, sensitivity_abs)

            if not clusters:
                st.caption(
                    f"В диапазоне {price_min:.2f}–{price_max:.2f} "
                    f"нет баров для {tf_name}")
                continue

            fig = build_cluster_chart(df, clusters, price_min, price_max,
                                      _current_price, tf_name, sensitivity)
            st.plotly_chart(fig, use_container_width=True, key=f"chart_{tf_key}")

            with st.expander(f"📋 Кластеры {tf_name} ({len(clusters)} шт.)", expanded=False):
                _cl_data = []
                for i, cl in enumerate(clusters):
                    _cl_data.append({
                        "#": i + 1,
                        "Цена min": f"{cl['price_low']:.2f}",
                        "Цена max": f"{cl['price_high']:.2f}",
                        "Центр": f"{cl['price_center']:.2f}",
                        "Объём": f"{cl['volume']:,.0f}",
                        "Баров": cl["count"],
                        "Первый": cl["first_date"].strftime("%d.%m %H:%M") if hasattr(cl["first_date"], "strftime") else str(cl["first_date"]),
                        "Последний": cl["last_date"].strftime("%d.%m %H:%M") if hasattr(cl["last_date"], "strftime") else str(cl["last_date"]),
                    })
                st.dataframe(pd.DataFrame(_cl_data), use_container_width=True, hide_index=True)

        st.markdown(
            "<div style='background:#f6f9fc; border:1px solid #dce8f1; "
            "border-radius:8px; padding:10px 14px; margin-top:12px; "
            "font-size:.82rem;'>"
            "<b style='color:#9c00ff;'>■</b> Фиолетовые зоны — кластеры "
            "ценового диапазона A-B (прозрачность 25%).<br>"
            "<b style='color:#0E9F6E;'>— —</b> Точка A (нижняя граница)<br>"
            "<b style='color:#E02424;'>— —</b> Точка B (верхняя граница)<br>"
            "<b style='color:#1D4ED8;'>· ·</b> Текущая цена БА"
            "</div>",
            unsafe_allow_html=True)

# ============================ ВКЛАДКА 5: ОПОВЕЩЕНИЯ ============================
with tab_alerts:
    st.markdown("### Оповещения по уровням")
    if "alerts_view_mode" not in st.session_state:
        st.session_state["alerts_view_mode"] = "Карточки"
    _ctrl1, _ctrl2 = st.columns([1, 1])
    with _ctrl1:
        if st.button("🔄 Обновить", use_container_width=True, type="primary", key="alerts_manual_refresh"):
            st.cache_data.clear(); st.rerun()
    with _ctrl2:
        _view_mode = st.radio("Вид", ["Карточки", "Таблица"],
                              index=0 if st.session_state.alerts_view_mode == "Карточки" else 1,
                              horizontal=True, label_visibility="collapsed", key="alerts_view_mode_radio")
        st.session_state.alerts_view_mode = _view_mode
    deposit, tmap, meta, tariff = load_sheet_data()
    if meta.get("error"): st.warning(f"⚠ {meta['error']}")
    rows = []
    for t, ss in tmap.items():
        for s in ss:
            rows.append({"Тикер БА": t, "Категория БА": s.get("category", ""),
                         "A": s.get("a"), "B": s.get("b"),
                         "Уровень покупок": s.get("buy_level"),
                         "Уровень продаж": s.get("sell_level"),
                         "Движение": s.get("move", ""), "Направление": s.get("dir", ""),
                         "Комментарий": s.get("comment", "")})
    alerts_df = pd.DataFrame(rows) if rows else None
    st.caption("Источник: **Google Sheets** · «Зигзаг» исключён")
    if alerts_df is None or alerts_df.empty:
        st.info("Нет данных.")
    else:
        @st.fragment(run_every="30s")
        def _render_alerts_live():
            _rows_out = []
            for _, _row in alerts_df.iterrows():
                _ticker = str(_row["Тикер БА"]).strip()
                _category = str(_row["Категория БА"]).strip()
                _lvl_buy = float(_row["Уровень покупок"]) if pd.notna(_row["Уровень покупок"]) else None
                _lvl_sell = float(_row["Уровень продаж"]) if pd.notna(_row["Уровень продаж"]) else None
                _move = str(_row.get("Движение", "")).strip()
                _dir = str(_row.get("Направление", "")).strip()
                _comment = str(_row.get("Комментарий", "")).strip()
                _last = None
                try:
                    _secid_alert = resolve_underlying_secid(_ticker.upper(), _category)
                    if _secid_alert:
                        _eng_alert, _mkt_alert = _get_engine_market(_category)
                        _last = get_last_close_price(_secid_alert, _eng_alert, _mkt_alert)
                except Exception: pass
                if _last is None:
                    try:
                        _secid_alert = resolve_underlying_secid(_ticker.upper(), _category)
                        if _secid_alert:
                            _info_fb = fetch_last_price_from_iss(_secid_alert, _category)
                            if _info_fb and _info_fb.get("last"): _last = float(_info_fb["last"])
                    except Exception: pass
                if _last and _last > 0 and _lvl_buy is not None and _lvl_sell is not None:
                    _buy_dev = (_lvl_buy - _last) / _last * 100.0
                    _sell_dev = (_lvl_sell - _last) / _last * 100.0
                    _buy_active = _last <= _lvl_buy
                    _sell_active = _last >= _lvl_sell
                else:
                    _buy_dev = _sell_dev = None; _buy_active = _sell_active = False
                _rows_out.append({
                    "ticker": _ticker, "category": _category,
                    "lvl_buy": _lvl_buy, "lvl_sell": _lvl_sell,
                    "buy_dev_pct": _buy_dev, "sell_dev_pct": _sell_dev,
                    "market_price": _last, "move": _move, "dir": _dir,
                    "comment": _comment, "buy_active": _buy_active, "sell_active": _sell_active,
                })
            _n_total = len(_rows_out)
            _n_quotes = sum(1 for _r in _rows_out if _r["market_price"])
            _n_buy = sum(1 for _r in _rows_out if _r["buy_active"])
            _n_sell = sum(1 for _r in _rows_out if _r["sell_active"])
            _s1, _s2, _s3, _s4 = st.columns(4)
            with _s1: st.metric("Всего", _n_total)
            with _s2: st.metric("Цены", _n_quotes)
            with _s3: st.metric("Покупка", _n_buy)
            with _s4: st.metric("Продажа", _n_sell)
            st.caption("🔄 30 сек · CLOSE D1")
            if st.session_state.alerts_view_mode == "Карточки":
                for _r in _rows_out:
                    _dir_html = f'<span style="font-size:.6rem;color:#5a6b78;">{"🟩 BULL" if _r.get("dir")=="BULL" else "🟥 BEAR" if _r.get("dir")=="BEAR" else ""}</span>'
                    _move_html = f'<span style="font-size:.6rem;color:#5a6b78;">{_r["move"]}</span>' if _r.get("move") else ""
                    _comment_html = f'<div style="font-size:.65rem;color:#5a6b78;margin-top:4px;font-style:italic;">💬 {_r["comment"]}</div>' if _r.get("comment") else ""
                    _price_str = f"{_r['market_price']:,.2f} ₽" if _r["market_price"] else "— ₽"
                    _buy_dev_str = f"{_r['buy_dev_pct']:+.2f} %" if _r["buy_dev_pct"] is not None else "—"
                    _sell_dev_str = f"{_r['sell_dev_pct']:+.2f} %" if _r["sell_dev_pct"] is not None else "—"
                    _buy_bg = "#0a8f3c" if _r["buy_active"] else "#e6e9ec"
                    _buy_fg = "#ffffff" if _r["buy_active"] else "#5a6b78"
                    _sell_bg = "#0a8f3c" if _r["sell_active"] else "#e6e9ec"
                    _sell_fg = "#ffffff" if _r["sell_active"] else "#5a6b78"
                    _buy_mark = "✓" if _r["buy_active"] else "·"
                    _sell_mark = "✓" if _r["sell_active"] else "·"
                    _lvl_buy_str = fmt_px(_r["lvl_buy"], 2) if _r["lvl_buy"] else "—"
                    _lvl_sell_str = fmt_px(_r["lvl_sell"], 2) if _r["lvl_sell"] else "—"
                    st.markdown(
                        '<div style="border:1px solid #cfd6dc;border-radius:8px;padding:8px 10px;background:#ffffff;margin-bottom:6px;">'
                        '<div style="display:flex;justify-content:space-between;align-items:baseline;">'
                        f'<div style="font-size:1.05rem;font-weight:700;color:#111;">{_r["ticker"]} {_dir_html} {_move_html}</div>'
                        f'<div style="font-size:.98rem;font-weight:700;color:#111;">{_price_str}</div></div>'
                        f'<div style="font-size:.62rem;color:#5a6b78;margin-top:2px;text-transform:uppercase;">{_r["category"]}</div>'
                        f'{_comment_html}'
                        '<div style="display:flex;gap:5px;margin-top:8px;">'
                        f'<div style="flex:1;background:#f2f4f6;border:1px solid #d8dee3;border-radius:6px;padding:6px 8px;">'
                        f'<div style="font-size:.55rem;color:#333;font-weight:700;text-transform:uppercase;">Покупка</div>'
                        f'<div style="font-size:.95rem;font-weight:700;color:#111;margin-top:2px;">{_lvl_buy_str}</div>'
                        f'<div style="font-size:.72rem;color:#333;margin-top:1px;">{_buy_dev_str}</div></div>'
                        f'<div style="flex:1;background:#f2f4f6;border:1px solid #d8dee3;border-radius:6px;padding:6px 8px;">'
                        f'<div style="font-size:.55rem;color:#333;font-weight:700;text-transform:uppercase;">Продажа</div>'
                        f'<div style="font-size:.95rem;font-weight:700;color:#111;margin-top:2px;">{_lvl_sell_str}</div>'
                        f'<div style="font-size:.72rem;color:#333;margin-top:1px;">{_sell_dev_str}</div></div></div>'
                        '<div style="display:flex;gap:5px;margin-top:7px;">'
                        f'<div style="flex:1;text-align:center;padding:5px;border-radius:6px;font-size:.78rem;font-weight:700;background:{_buy_bg};color:{_buy_fg};">{_buy_mark} ПОКУПКА</div>'
                        f'<div style="flex:1;text-align:center;padding:5px;border-radius:6px;font-size:.78rem;font-weight:700;background:{_sell_bg};color:{_sell_fg};">{_sell_mark} ПРОДАЖА</div></div></div>',
                        unsafe_allow_html=True)
            else:
                _tbl_rows = []
                for _r in _rows_out:
                    _tbl_rows.append({"Тикер": _r["ticker"], "Кат.": _r["category"],
                                      "Напр.": "🟩" if _r.get("dir")=="BULL" else "🟥" if _r.get("dir")=="BEAR" else "—",
                                      "Движ.": _r.get("move", ""), "Покупка": _r["lvl_buy"],
                                      "ΔП%": _r["buy_dev_pct"], "Продажа": _r["lvl_sell"],
                                      "ΔПр%": _r["sell_dev_pct"], "Цена": _r["market_price"],
                                      "✓П": _r["buy_active"], "✓Пр": _r["sell_active"],
                                      "Коммент.": _r.get("comment", "")})
                _df_out = pd.DataFrame(_tbl_rows)
                def _style_alert_row(_row):
                    _styles = []
                    for _col in _row.index:
                        _style = ""
                        if _col in ("✓П", "✓Пр"):
                            if _row[_col] is True: _style = "background-color:#0a8f3c;color:#ffffff;font-weight:700;"
                        elif _col == "ΔП%" and _row[_col] is not None:
                            _style = "color:#00a651;font-weight:700;" if _row[_col] <= 0 else "color:#d32f2f;"
                        elif _col == "ΔПр%" and _row[_col] is not None:
                            _style = "color:#00a651;font-weight:700;" if _row[_col] >= 0 else "color:#d32f2f;"
                        _styles.append(_style)
                    return _styles
                st.dataframe(
                    _df_out.style.apply(_style_alert_row, axis=1).format({
                        "Покупка": "{:,.2f}", "Продажа": "{:,.2f}", "ΔП%": "{:+.2f}%",
                        "ΔПр%": "{:+.2f}%", "Цена": "{:,.2f}",
                        "✓П": lambda v: "✓" if v else "·", "✓Пр": lambda v: "✓" if v else "·",
                    }, na_rep="—"),
                    use_container_width=True, hide_index=True, height=min(120 + 30 * len(_df_out), 480))
        _render_alerts_live()
