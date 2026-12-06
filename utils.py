# utils.py — самодостаточный модуль: HTTP, резолвер, форматы, зоны A/B, payoff, комиссии, HTML-хелперы
from __future__ import annotations
import math, re, time, uuid, urllib3
from datetime import datetime, date, timedelta

import numpy as np
import pandas as pd
import requests
import streamlit as st
from requests.adapters import HTTPAdapter, Retry

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── Константы ──
API_BASE_URL = "https://iss.moex.com/iss/apps/option-calc/v1"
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

DEFAULT_COMM_OPTIONS_PCT = 3.0
DEFAULT_COMM_OPTIONS_MIN = 20.0

# Лотность всегда = 1 (трейдер сам указывает кол-во контрактов)
LOT_SIZES = {"Акция": 1, "Фьючерс": 1, "Валюта": 1, "Товар": 1, "Индекс": 1}

# ── HTTP-клиент ISS ──
@st.cache_resource(show_spinner=False)
def _session() -> requests.Session:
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
            if attempt == 2:
                return None
            time.sleep(0.7 * (attempt + 1))
    return None

def iss_get_json(url, params=None, timeout=20):
    r = iss_get(url, params=params, timeout=timeout)
    if r is None:
        return None
    try:
        return r.json()
    except Exception:
        return None

# ── Резолвер кодов ──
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

def resolve_option_calc_code(asset_input: str, asset_type_ui: str):
    ticker = (asset_input or "").strip().upper()
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    if not ticker:
        return ticker, moex_type
    if asset_type_ui == "Индекс" and ticker == "RTSI":
        ticker = "RTS"
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(ticker)
        if alias:
            ticker = alias
    assets = _load_option_calc_assets()
    if assets:
        wanted = _UI_TO_ASSET_TYPES.get(asset_type_ui, [(moex_type, None)])
        supported = {(a.get("asset_code"), a.get("asset_type"), a.get("asset_subtype")) for a in assets}
        for atype, sub in wanted:
            if (ticker, atype, sub) in supported:
                return ticker, atype
        for atype, _sub in wanted:
            for a in assets:
                if a.get("asset_code") == ticker and a.get("asset_type") == atype:
                    return ticker, atype
    return ticker, moex_type

def _asset_code_candidates(asset: str, asset_type_ui: str):
    s_upper = (asset or "").strip().upper()
    code, _ = resolve_option_calc_code(asset, asset_type_ui)
    cands = [code] if code else []
    if s_upper and s_upper not in cands:
        cands.append(s_upper)
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(s_upper)
        if alias and alias not in cands:
            cands.append(alias)
    return cands or [s_upper]

# ── Форматы ──
def parse_number(val) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "—", "-"}:
        return None
    s = re.sub(r"[^\d,.\-+]", "", s)
    if not s or s in {"-", "+", ".", ","}:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None

def normalize_move(val) -> str | None:
    if val is None:
        return None
    s = str(val).strip().lower()
    if not s or s in {"nan", "none", "—", "-", "нет"}:
        return None
    if "зигзаг" in s or "zigzag" in s:
        return "Зигзаг"
    if "тенденц" in s or "trend" in s:
        return "Тенденция"
    if "волн" in s or "wave" in s:
        return "Волна"
    return None

def fmt_px(v, decimals: int = 2) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    d = max(0, min(int(decimals), 8))
    return f"{v:.{d}f}".replace(".", ",")

def fmt_n(v, decimals: int = 0) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    d = max(0, min(int(decimals), 6))
    s = f"{v:.{d}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")

def fmt_clock(ts: float | None) -> str:
    if not ts:
        return "—"
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")

def move_tag_html(move: str | None) -> str:
    if not move or move not in MOVE_CLASSES:
        return ""
    return f'<span class="move-tag {MOVE_CLASSES[move]}">{move}</span>'

def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())

def _get_engine_market(asset_type_ui: str):
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        return "futures", "forts"
    if asset_type_ui == "Индекс":
        return "stock", "index"
    return "stock", "shares"

def resolve_canonical_asset_code(user_input: str, asset_type_ui: str = None) -> str:
    if not user_input:
        return user_input
    s = user_input.strip()
    if not s:
        return s
    s_upper = s.upper()
    if asset_type_ui and asset_type_ui in MOEX_INSTRUMENTS:
        for code in MOEX_INSTRUMENTS[asset_type_ui].keys():
            if code.upper() == s_upper:
                return code
        return s_upper
    for cat_items in MOEX_INSTRUMENTS.values():
        for code in cat_items.keys():
            if code.upper() == s_upper:
                return code
    return s_upper

@st.cache_data(ttl=86400, show_spinner=False)
def resolve_underlying_secid(asset_code: str, asset_type_ui: str):
    if asset_type_ui == "Акция":
        return asset_code.upper()
    if asset_type_ui == "Индекс":
        return {"RTS": "RTSI", "MIX": "IMOEX"}.get(asset_code.upper(), asset_code.upper())
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        url = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
        data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities"}, timeout=20)
        if data is None:
            return None
        try:
            cols = data["securities"]["columns"]
            rows = data["securities"]["data"]
            df = pd.DataFrame(rows, columns=cols)
            if "ASSETCODE" not in df.columns:
                return None
            df = df[df["ASSETCODE"] == asset_code.upper()]
            if df.empty:
                return None
            today_str = date.today().isoformat()
            if "LASTTRADEDATE" in df.columns:
                df_live = df[df["LASTTRADEDATE"] >= today_str]
                df = df_live if not df_live.empty else df
                df = df.dropna(subset=["LASTTRADEDATE"]).sort_values("LASTTRADEDATE")
            return df.iloc[0]["SECID"] if not df.empty else None
        except Exception:
            return None
    return asset_code.upper()

def expiry_marker(expiry_str: str) -> str:
    try:
        d = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    except Exception:
        return "⚪"
    today = date.today()
    mon = today - timedelta(days=today.weekday())
    if d <= mon + timedelta(days=13):
        return "🔴"
    if d <= mon + timedelta(days=20):
        return "🔵"
    return "🟢"

def format_series_label(expiry_str: str) -> str:
    try:
        d = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        return f"{expiry_marker(expiry_str)} {d.strftime('%d.%m.%Y')}"
    except Exception:
        return f"⚪ {expiry_str}"

def _side_from_qty(qty: int) -> str:
    if qty > 0:
        return "Buy"
    if qty < 0:
        return "Sell"
    return "—"

def _side_internal(side_ui: str) -> str:
    return {"Покупка": "Buy", "Продажа": "Sell"}.get(side_ui, side_ui)

def _new_position_id() -> str:
    return uuid.uuid4().hex[:8]

# ── Зоны A/B ──
def zone_bands(a: float, b: float) -> tuple[float, float]:
    p1 = a + (b - a) / 3.0
    p2 = a + 2.0 * (b - a) / 3.0
    return p1, p2

def determine_zone(price, a, b) -> tuple[int | None, dict | None]:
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

def get_option_strategy(zone: int, direction: str) -> tuple[str, str]:
    return OPTION_STRATEGY.get((direction, zone), ("—", "Не определено"))

def level_state(price, setup: dict) -> str:
    lvl, a, d = setup.get("level"), setup.get("a"), setup.get("dir")
    if price is None or lvl is None or a is None or d is None:
        return "none"
    if d == "BULL":
        if price < a:
            return "expired"
        return "reached" if price <= lvl else "armed"
    if price > a:
        return "expired"
    return "reached" if price >= lvl else "armed"

def zone_ladder_html(info: dict, price: float, level, lvl_state: str, decimals: int) -> str:
    lo, hi = info["lo"], info["hi"]
    span = hi - lo
    if span <= 0:
        return ""
    def y(v: float) -> float:
        return max(0.0, min(100.0, (hi - v) / span * 100.0))
    a, b, p1, p2 = info["a"], info["b"], info["p1"], info["p2"]
    bull = a < b
    def band(v_from, v_to, z):
        top = y(max(v_from, v_to))
        bot = y(min(v_from, v_to))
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

# ── Black-Scholes / payoff ──
def _months_between(d1: date, d2: date) -> float:
    return max((d2 - d1).days, 0) / 365.0

def _bs_price_np(S, K, T, r_pct, vol_pct, q_pct, opt_type):
    if T <= 0 or S <= 0 or K <= 0 or vol_pct <= 0:
        return max(0.0, S - K) if opt_type == "call" else max(0.0, K - S)
    r = r_pct / 100.0
    q = q_pct / 100.0
    sigma = vol_pct / 100.0
    sqrtT = math.sqrt(T)
    try:
        d1 = (math.log(S / K) + (r - q + sigma * sigma / 2) * T) / (sigma * sqrtT)
        d2 = d1 - sigma * sqrtT
        nd1 = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
        nd2 = 0.5 * (1.0 + math.erf(d2 / math.sqrt(2.0)))
        if opt_type == "call":
            return S * math.exp(-q * T) * nd1 - K * math.exp(-r * T) * nd2
        return K * math.exp(-r * T) * (1 - nd2) - S * math.exp(-q * T) * (1 - nd1)
    except Exception:
        return max(0.0, S - K) if opt_type == "call" else max(0.0, K - S)

def compute_payoff(positions, S_values, comm_func=None, anchor_expiry: str = None):
    S = np.asarray(S_values, dtype=float)
    pnl = np.zeros_like(S)
    all_expiries = []
    for p in positions:
        exp_str = p.get("Эксп.", "—")
        if exp_str and exp_str != "—":
            try:
                all_expiries.append(datetime.strptime(exp_str, "%Y-%m-%d").date())
            except Exception:
                pass
    if anchor_expiry:
        try:
            anchor_date = datetime.strptime(anchor_expiry, "%Y-%m-%d").date()
        except Exception:
            anchor_date = max(all_expiries) if all_expiries else date.today()
    else:
        anchor_date = max(all_expiries) if all_expiries else date.today()
    for p in positions:
        if not p.get("visible", True):
            continue
        qty = int(p.get("Кол-во", 0))
        entry = float(p.get("Цена", 0))
        if p.get("Опцион") == "БА":
            pnl += (S - entry) * qty
            continue
        K = float(p["Страйк"]) if p.get("Страйк") is not None else 0
        if K == 0:
            continue
        leg_expiry = None
        leg_expiry_str = p.get("Эксп.", "—")
        if leg_expiry_str and leg_expiry_str != "—":
            try:
                leg_expiry = datetime.strptime(leg_expiry_str, "%Y-%m-%d").date()
            except Exception:
                leg_expiry = None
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

# ── Комиссии (от оборота) ──
def calc_commission(premium, pct=DEFAULT_COMM_OPTIONS_PCT, min_comm=DEFAULT_COMM_OPTIONS_MIN,
                    qty=1, atype="Акция"):
    if premium is None or premium <= 0:
        return 0.0
    lot = LOT_SIZES.get(atype, 1)
    turnover = abs(premium) * abs(qty) * lot
    return max((pct / 100.0) * turnover, min_comm)

# ── Дивиденды / G-кривая ──
@st.cache_data(ttl=21600, show_spinner=False)
def fetch_dividends_smartlab() -> pd.DataFrame:
    url = "https://smart-lab.ru/dividends/index/order_by_ticker/desc/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=20, verify=False)
        r.raise_for_status()
    except Exception:
        return pd.DataFrame(columns=["ticker", "dividend_rub", "record_date", "stock_price"])
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', r.text, flags=re.DOTALL | re.IGNORECASE)
    records = []
    for row_html in rows:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row_html, flags=re.DOTALL | re.IGNORECASE)
        if len(cells) < 10:
            continue
        clean = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
        ticker = clean[1].upper() if len(clean) > 1 else ""
        if not ticker or not re.match(r'^[A-Z0-9]+$', ticker):
            continue
        try:
            dividend = float(clean[3].replace(",", ".").replace(" ", ""))
        except Exception:
            continue
        date_str = None
        for idx in (7, 6, 8):
            if idx < len(clean) and re.match(r'\d{2}\.\d{2}\.\d{4}', clean[idx]):
                date_str = clean[idx]
                break
        if not date_str:
            continue
        try:
            record_date = datetime.strptime(date_str, "%d.%m.%Y").date()
        except Exception:
            continue
        stock_price = None
        try:
            stock_price = float(clean[9].replace(",", ".").replace(" ", "").replace("₽", ""))
        except Exception:
            pass
        records.append({"ticker": ticker, "dividend_rub": dividend,
                        "record_date": record_date, "stock_price": stock_price})
    return pd.DataFrame(records)

def get_dividend_yield_for_ticker(ticker: str, expiry_str: str):
    df = fetch_dividends_smartlab()
    if df.empty:
        return None, None, None
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    except Exception:
        return None, None, None
    candidates = df[(df["ticker"] == ticker.upper()) & (df["record_date"] <= exp_date)
                    & (df["record_date"] >= date.today())]
    if candidates.empty:
        return None, None, None
    row = candidates.sort_values("record_date").iloc[0]
    div = float(row["dividend_rub"])
    price = row["stock_price"]
    if price is None or price <= 0:
        return None, None, None
    return div / price, float(price), row["record_date"]

@st.cache_data(ttl=600, show_spinner=False)
def fetch_g_curve_params():
    url = "https://iss.moex.com/iss/engines/stock/zcyc/securities.json"
    data = iss_get_json(url, timeout=15)
    if data is None:
        return None
    params = data.get('params', {})
    columns, values = params.get('columns', []), params.get('data', [])
    if not columns or not values:
        return None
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
    if p is None or t_years <= 0:
        return None
    b0, b1, b2, tau = p['beta0'], p['beta1'], p['beta2'], p['tau']
    g = p['g']
    if tau <= 0:
        tau = 1.0
    exp_term = math.exp(-t_years / tau)
    frac = (1 - exp_term) * tau / t_years
    term4 = 0.0
    for i in range(9):
        if _GC_B[i] != 0:
            term4 += g[i] * math.exp(-((t_years - _GC_A[i]) ** 2) / (_GC_B[i] ** 2))
    raw = b0 + b1 * frac + b2 * (frac - exp_term) + term4
    rate_pct = raw / 10000.0
    if rate_pct < 0.5 or rate_pct > 50:
        rate_pct = raw / 100.0 if raw > 100 else raw
    return rate_pct

def get_risk_free_rate_for_expiry(expiry_str: str, current_str: str = None):
    params = fetch_g_curve_params()
    if params is None:
        return None
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        cur_date = (datetime.strptime(current_str, "%Y-%m-%d").date()
                    if current_str else date.today())
        days = (exp_date - cur_date).days
        if days <= 0:
            return None
        return round(g_curve_yield(days / 365.0, params), 4)
    except Exception:
        return None

# ── Сводка ──
def build_summary(tmap: dict, prices: dict) -> list[dict]:
    out = []
    for t, setups in tmap.items():
        price = prices.get(t)
        for s in setups:
            if s.get("dir") is None:
                continue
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

def sort_summary(items: list[dict], mode: str) -> list[dict]:
    rank = {"reached": 0, "armed": 1, "none": 2, "expired": 3}
    if mode == "По тикеру":
        return sorted(items, key=lambda x: (x["ticker"], x["dir"]))
    if mode == "По уровню":
        def _lvl_key(x):
            if x["state"] == "reached":
                return (0, 0.0, x["ticker"])
            if x["state"] == "armed" and x.get("level") is not None and x.get("price"):
                return (1, abs(x["price"] - x["level"]), x["ticker"])
            return (2, float("inf"), x["ticker"])
        return sorted(items, key=_lvl_key)
    return sorted(items, key=lambda x: (rank.get(x["state"], 9), x["ticker"], x["dir"]))


# ==================================================================
# ============================ HTML ХЕЛПЕРЫ ============================
# ==================================================================
# Эти функции нужны app.py для отрисовки интерфейса

def html_app_title(level_cells: int) -> str:
    return (
        '<div class="app-title"><div style="flex:1;min-width:0;">'
        '<h1>Калькулятор опционов QCKSLVR TRADING</h1>'
        '<div class="sub">MOEX OPTIONS · RISK DESK · ZONES A/B</div></div>'
        f'<div class="pulse">уровни <b>{level_cells}</b></div></div>'
    )

def html_strip(price: str, ticker: str, category: str) -> str:
    return (
        '<div class="strip">'
        f'<div class="cell"><span class="k">Цена</span><span class="v">{price}</span></div>'
        f'<div class="cell"><span class="k">Тикер</span><span class="v">{ticker}</span></div>'
        f'<div class="cell"><span class="k">Категория</span><span class="v">{category}</span></div>'
        '</div>'
    )

def html_zone_card(zone, direction, price, decimals) -> str:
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

def html_lvl_line(level, lvl_state, direction, price, decimals) -> str:
    if level is None:
        return f'<div class="lvl-line off">цена {fmt_px(price, decimals)}</div>'
    op = "≤" if direction == "BULL" else "≥"
    if lvl_state == "reached":
        return f'<div class="lvl-line hit">{BELL} уровень {fmt_px(level, decimals)} отработан ({op})</div>'
    if lvl_state == "expired":
        return f'<div class="lvl-line off">уровень {fmt_px(level, decimals)} снят — цена за A</div>'
    return f'<div class="lvl-line">уровень {fmt_px(level, decimals)} · ждать {fmt_px(abs(price - level), decimals)}</div>'

def html_desk(ladder, src_label, zone_card, lvl_line) -> str:
    return (
        '<div class="desk">' + ladder +
        '<div class="desk-side"><span class="src-tag">' + src_label + '</span>' +
        zone_card + lvl_line + '</div></div>'
    )

def html_hit_banner(direction, price, level, move, comment, decimals) -> str:
    mv = move_tag_html(move)
    cmt = f' · 💬 <i>{comment}</i>' if comment else ""
    if direction == "BULL":
        txt = f"BULL: цена {fmt_px(price, decimals)} ≤ уровень покупок {fmt_px(level, decimals)}{mv}{cmt} — сигнал (покупка Call / продажа Put)"
    else:
        txt = f"BEAR: цена {fmt_px(price, decimals)} ≥ уровень продаж {fmt_px(level, decimals)}{mv}{cmt} — сигнал (покупка Put / продажа Call)"
    return f'<div class="hit-banner"><span class="b">{BELL}</span><span>{txt}</span></div>'

def html_sum_row(x) -> str:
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

def html_levels_block(setups, decimals) -> str:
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
