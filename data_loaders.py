# data_loaders.py — MOEX ISS + Google Sheets с умным резолвером кодов

from __future__ import annotations
import re
import time
from datetime import datetime, date, timedelta
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st
import urllib3
from requests.adapters import HTTPAdapter, Retry

from utils import parse_number, normalize_move, remove_weekend_bars, ASSET_TYPE_MAP

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = "https://iss.moex.com/iss/apps/option-calc/v1"
SHEET_ID = "1cHQnG1M7gQI5BpL9W0ijWgK-AI38NleQW_DOxccLDm0"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
COMMISSIONS_URL = (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq"
                   f"?tqx=out:csv&sheet={quote('Комиссии')}")
COMMISSIONS_OPT_URL = (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq"
                       f"?tqx=out:csv&sheet={quote('Комиссии опционов')}")

# 🔧 Маппинг акций на фьючерсы для опционов
_SHARE_TO_FUTURE_ALIAS = {
    "GAZP": "GAZR", "SBER": "SBRF", "SBERP": "SBPR",
    "MTSS": "MTSI", "SNGS": "SNGR", "SNGSP": "SNGP", "TRNFP": "TRNF",
}

# 🔧 Маппинг UI категорий к типам ISS
_UI_TO_ASSET_TYPES = {
    "Акция":   [("share",     None)],
    "Фьючерс": [("futures",   None)],
    "Индекс":  [("index",     None), ("futures", "index")],
    "Валюта":  [("currency",  None), ("futures", "currency")],
    "Товар":   [("commodity", None), ("futures", "commodity")],
}

@st.cache_resource(show_spinner=False)
def _session() -> requests.Session:
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": "moex-options-desk/1.0",
                      "Accept": "application/json, */*"})
    s.mount("https://", HTTPAdapter(
        max_retries=Retry(total=3, backoff_factor=0.5,
                          status_forcelist=(429, 500, 502, 503, 504)),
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

# ==================================================================
# 🔧 УМНЫЙ РЕЗОЛВЕР КОДОВ АКТИВОВ (из присланного кода)
# ==================================================================
_OPTION_CALC_ASSETS = None
_OPTION_CALC_ASSETS_TS = 0.0

def _load_option_calc_assets():
    """Загрузка списка доступных активов с ISS MOEX."""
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
    """
    Умный резолвер кода актива для API опционов.
    Возвращает (code, moex_type).
    """
    ticker = (asset_input or "").strip().upper()
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    if not ticker:
        return ticker, moex_type
    
    # Для индексов: RTSI → RTS
    if asset_type_ui == "Индекс" and ticker == "RTSI":
        ticker = "RTS"
    
    # Для фьючерсов: проверяем alias
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(ticker)
        if alias:
            ticker = alias
    
    # Загружаем список доступных активов
    assets = _load_option_calc_assets()
    if assets:
        wanted = _UI_TO_ASSET_TYPES.get(asset_type_ui, [(moex_type, None)])
        supported = {
            (a.get("asset_code"), a.get("asset_type"), a.get("asset_subtype"))
            for a in assets
        }
        # Пробуем точное совпадение
        for atype, sub in wanted:
            if (ticker, atype, sub) in supported:
                return ticker, atype
        # Пробуем только по коду и типу
        for atype, _sub in wanted:
            for a in assets:
                if a.get("asset_code") == ticker and a.get("asset_type") == atype:
                    return ticker, atype
    
    return ticker, moex_type

def _asset_code_candidates(asset: str, asset_type_ui: str):
    """Генерирует несколько кандидатов кода для поиска."""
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

# ==================================================================
# GOOGLE SHEETS: основной лист (оповещения)
# ==================================================================
def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())

@st.cache_data(ttl=900, show_spinner=False)
def load_sheet_data() -> tuple[float, dict, dict, str]:
    """
    Источник — Google Sheets из "11".
    Для опционов: используются столбцы Тикер, Категория, A, B, 
    Уровень покупок, Уровень продаж, Движение.
    Строки с движением «Зигзаг» ИГНОРИРУЮТСЯ.
    """
    deposit = 100_000.0
    tmap: dict[str, list[dict]] = {}
    meta = {"ok": False, "error": None, "rows": 0, "ts": time.time(),
            "level_col": False, "move_col": False}
    tariff_name = ""
    try:
        raw = pd.read_csv(SHEET_URL, header=None, dtype=str,
                          keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return deposit, tmap, meta, tariff_name
    if raw.empty:
        meta["error"] = "таблица пуста"
        return deposit, tmap, meta, tariff_name

    if raw.shape[1] > 1:
        v = parse_number(raw.iloc[0, 1])
        if v is not None and v > 0:
            deposit = v
    if raw.shape[1] > 4:
        tariff_name = str(raw.iloc[0, 4]).strip()
        if tariff_name.lower() in {"nan", "none", ""}:
            tariff_name = ""

    hdr = None
    for i in range(min(30, len(raw))):
        if _norm(raw.iloc[i, 0]) in {"тикер", "ticker", "secid"}:
            hdr = i
            break
    if hdr is None:
        meta["error"] = "не найдена строка заголовков «Тикер»"
        meta["ok"] = True
        return deposit, tmap, meta, tariff_name

    names = [_norm(x) for x in raw.iloc[hdr].tolist()]
    def find(pred, default):
        for i, n in enumerate(names):
            if pred(n):
                return i
        return default
    c_t = find(lambda n: n in {"тикер", "ticker", "secid"}, 0)
    c_cat = find(lambda n: "категор" in n or "category" in n, 1)
    c_a = find(lambda n: n in {"a", "точка a", "а"}, 2)
    c_b = find(lambda n: n in {"b", "точка b", "в"}, 3)
    # 🔑 Для опционов: "Уровень покупок" и "Уровень продаж"
    c_buy = find(lambda n: "покуп" in n and "уровень" in n, None)
    c_sell = find(lambda n: "продаж" in n and "уровень" in n, None)
    c_m = find(lambda n: ("движен" in n or "movement" in n or "move" in n
                          or n in {"тип", "type", "движ", "движ."}), None)
    meta["level_col"] = c_buy is not None and c_sell is not None
    meta["move_col"] = c_m is not None

    def cell(row, idx):
        if idx is None or idx >= len(row):
            return None
        return row.iloc[idx]

    for i in range(hdr + 1, len(raw)):
        row = raw.iloc[i]
        t = str(cell(row, c_t) or "").strip().upper()
        if not t or _norm(t) in {"тикер", "ticker", "nan", "итого"}:
            continue
        cat = str(cell(row, c_cat) or "").strip()
        a = parse_number(cell(row, c_a))
        b = parse_number(cell(row, c_b))
        buy_level = parse_number(cell(row, c_buy))
        sell_level = parse_number(cell(row, c_sell))
        move = normalize_move(cell(row, c_m))
        
        # 🔑 Игнор «Зигзаг» для опционов
        if move == "Зигзаг":
            continue
        
        # 🔑 Если нет уровней покупок/продаж — пропускаем строку
        if buy_level is None or sell_level is None:
            continue
        
        # Для опционов: BULL если A<B, BEAR если A>B
        d = None
        if a is not None and b is not None and a != b:
            d = "BULL" if a < b else "BEAR"
        
        setup = {"category": cat, "a": a, "b": b, 
                 "buy_level": buy_level, "sell_level": sell_level,
                 "dir": d, "move": move}
        bucket = tmap.setdefault(t, [])
        if setup not in bucket:
            bucket.append(setup)
        meta["rows"] += 1
    meta["ok"] = True
    return deposit, tmap, meta, tariff_name

# ==================================================================
# GOOGLE SHEETS: лист «Комиссии» (фьючерсы)
# ==================================================================
@st.cache_data(ttl=3600, show_spinner=False)
def load_commissions() -> tuple[dict, dict]:
    book: dict[str, dict] = {}
    meta = {"ok": False, "error": None, "ts": time.time()}
    try:
        raw = pd.read_csv(COMMISSIONS_URL, header=0, dtype=str,
                          keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return book, meta
    if raw.empty or raw.shape[1] < 3:
        meta["error"] = "лист «Комиссии» пуст или < 3 колонок"
        return book, meta
    cols = [str(c).strip().lower() for c in raw.columns]
    def find_col(*variants):
        for v in variants:
            for i, c in enumerate(cols):
                if v in c:
                    return i
        return None
    c_name = find_col("название", "тариф", "name") or 0
    c_broker = find_col("брокер", "broker") or 1
    c_pct = find_col("комиссия", "%", "pct", "rate")
    c_min = find_col("мин", "min")
    if c_pct is None:
        c_pct = 2 if raw.shape[1] > 2 else None
    if c_min is None and raw.shape[1] > 3:
        c_min = 3
    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}:
            continue
        broker = str(row.iloc[c_broker]).strip() if c_broker is not None else ""
        pct = parse_number(row.iloc[c_pct]) if c_pct is not None else None
        mn = parse_number(row.iloc[c_min]) if c_min is not None else None
        if pct is None:
            continue
        book[name] = {"broker": broker, "pct": pct, "min": mn if mn is not None else 0.0}
    meta["ok"] = True
    return book, meta

# ==================================================================
# GOOGLE SHEETS: лист «Комиссии опционов»
# ==================================================================
@st.cache_data(ttl=3600, show_spinner=False)
def load_option_commissions() -> tuple[dict, dict]:
    book: dict[str, dict] = {}
    meta = {"ok": False, "error": None, "ts": time.time()}
    try:
        raw = pd.read_csv(COMMISSIONS_OPT_URL, header=0, dtype=str,
                          keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return book, meta
    if raw.empty or raw.shape[1] < 3:
        meta["error"] = "лист «Комиссии опционов» пуст или < 3 колонок"
        return book, meta
    cols = [str(c).strip().lower() for c in raw.columns]
    def find_col(*variants):
        for v in variants:
            for i, c in enumerate(cols):
                if v in c:
                    return i
        return None
    c_name = find_col("название", "тариф", "name") or 0
    c_broker = find_col("брокер", "broker") or 1
    c_pct = find_col("комиссия", "%", "pct", "rate", "прем")
    c_min = find_col("мин", "min")
    if c_pct is None:
        c_pct = 2 if raw.shape[1] > 2 else None
    if c_min is None and raw.shape[1] > 3:
        c_min = 3
    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}:
            continue
        broker = str(row.iloc[c_broker]).strip() if c_broker is not None else ""
        pct = parse_number(row.iloc[c_pct]) if c_pct is not None else None
        mn = parse_number(row.iloc[c_min]) if c_min is not None else None
        if pct is None:
            continue
        book[name] = {"broker": broker, "pct": pct, "min": mn if mn is not None else 20.0}
    meta["ok"] = True
    return book, meta

def resolve_commission(tariff_name: str, book: dict, default_pct: float, default_min: float) -> tuple[float, float, str, bool]:
    if not tariff_name:
        return default_pct, default_min, "", False
    if tariff_name in book:
        rec = book[tariff_name]
        return rec["pct"], rec["min"], tariff_name, True
    key = tariff_name.lower()
    for name, rec in book.items():
        if name.lower() == key:
            return rec["pct"], rec["min"], name, True
    return default_pct, default_min, tariff_name, False

# ==================================================================
# ОПЦИОННЫЕ СЕРИИ / ДОСКА (с перебором кандидатов)
# ==================================================================
def get_asset_code_and_type(asset_input: str, asset_type_ui: str):
    return resolve_option_calc_code(asset_input, asset_type_ui)

@st.cache_data(ttl=300, show_spinner=False)
def fetch_optionseries(asset: str, asset_type_ui: str):
    """Загрузка опционных серий с перебором кандидатов."""
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, 'futures')
    
    # 🔧 Перебираем несколько кандидатов кода
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries"
        data = iss_get_json(url, params={'asset_type': moex_type}, timeout=15)
        if data is None:
            continue
        
        series = []
        if isinstance(data, list):
            for item in data:
                if 'optionseries_code' in item and 'expiration_date' in item:
                    series.append({'code': item['optionseries_code'],
                                   'expiry': item['expiration_date']})
        elif isinstance(data, dict) and 'data' in data:
            for item in data['data']:
                if 'optionseries_code' in item and 'expiration_date' in item:
                    series.append({'code': item['optionseries_code'],
                                   'expiry': item['expiration_date']})
        
        if series:
            return series
    
    return []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_all_series_for_asset(asset: str, asset_type_ui: str):
    series = fetch_optionseries(asset, asset_type_ui)
    if not series:
        return []
    return sorted(series, key=lambda x: x.get("expiry", ""))

@st.cache_data(ttl=300, show_spinner=False)
def fetch
