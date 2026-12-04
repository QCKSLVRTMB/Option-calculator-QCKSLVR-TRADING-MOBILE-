# data_loaders.py — MOEX ISS + Google Sheets (импортирует всё из utils, без циклов)
from __future__ import annotations
import re
import time
from datetime import datetime, date, timedelta
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st

from utils import (
    iss_get, iss_get_json,
    parse_number, normalize_move, _norm, _get_engine_market,
    resolve_underlying_secid, resolve_option_calc_code, _asset_code_candidates,
    ASSET_TYPE_MAP, API_BASE_URL,
)

# Реэкспорт для tabs/*.py
__all__ = [
    "load_sheet_data", "load_option_commissions", "resolve_commission",
    "get_asset_code_and_type", "fetch_optionseries", "fetch_all_series_for_asset",
    "fetch_series_info", "fetch_optionboard", "fetch_volatility_graph",
    "fetch_series_overview", "fetch_bars", "get_last_close_price",
    "fetch_last_price_from_iss", "fetch_futures_contracts_list",
    "fetch_futures_info_iss", "fetch_stock_info_iss", "fetch_index_info_iss",
    "fetch_ba_iss_info", "resolve_underlying_secid",
    "get_risk_free_rate_for_expiry", "get_dividend_yield_for_ticker",
]

SHEET_ID = "1cHQnG1M7gQI5BpL9W0ijWgK-AI38NleQW_DOxccLDm0"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
COMMISSIONS_OPT_URL = (
    f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq"
    f"?tqx=out:csv&sheet={quote('Комиссии опционов')}"
)

# ── Google Sheets: основной лист ──
@st.cache_data(ttl=900, show_spinner=False)
def load_sheet_data() -> tuple[float, dict, dict, str]:
    deposit = 100_000.0
    tmap: dict[str, list[dict]] = {}
    meta = {"ok": False, "error": None, "rows": 0, "ts": time.time()}
    tariff_name = ""
    try:
        raw = pd.read_csv(SHEET_URL, header=None, dtype=str, keep_default_na=False, encoding="utf-8-sig")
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
    c_buy = find(lambda n: "покуп" in n and "уровень" in n, None)
    c_sell = find(lambda n: "продаж" in n and "уровень" in n, None)
    c_m = find(lambda n: ("движен" in n or "movement" in n or "move" in n
                          or n in {"тип", "type", "движ", "движ."}), None)
    c_comment = find(lambda n: "коммент" in n or "comment" in n or n in {"комм", "прим", "примечание"}, None)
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
        comment = str(cell(row, c_comment) or "").strip() if c_comment is not None else ""
        if move == "Зигзаг":
            continue
        if buy_level is None and sell_level is None:
            continue
        d = None
        if a is not None and b is not None and a != b:
            d = "BULL" if a < b else "BEAR"
        setup = {"category": cat, "a": a, "b": b, "buy_level": buy_level,
                 "sell_level": sell_level, "dir": d, "move": move, "comment": comment}
        bucket = tmap.setdefault(t, [])
        if setup not in bucket:
            bucket.append(setup)
        meta["rows"] += 1
    meta["ok"] = True
    return deposit, tmap, meta, tariff_name

# ── Google Sheets: комиссии опционов ──
@st.cache_data(ttl=3600, show_spinner=False)
def load_option_commissions() -> tuple[dict, dict]:
    book: dict[str, dict] = {}
    meta = {"ok": False, "error": None, "ts": time.time()}
    try:
        raw = pd.read_csv(COMMISSIONS_OPT_URL, header=0, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return book, meta
    if raw.empty or raw.shape[1] < 3:
        meta["error"] = "лист пуст"
        return book, meta
    cols = [str(c).strip().lower() for c in raw.columns]
    def find_col(*variants):
        for v in variants:
            for i, c in enumerate(cols):
                if v in c:
                    return i
        return None
    c_name = find_col("название", "тариф", "name")
    if c_name is None:
        c_name = 0
    c_broker = find_col("брокер", "broker")
    if c_broker is None:
        c_broker = 1
    c_pct = find_col("комиссия", "%", "pct", "rate", "прем")
    if c_pct is None:
        c_pct = 2
    c_min = find_col("мин", "min")
    if c_min is None:
        c_min = 3
    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}:
            continue
        broker = str(row.iloc[c_broker]).strip() if c_broker < raw.shape[1] else ""
        pct = parse_number(row.iloc[c_pct]) if c_pct < raw.shape[1] else None
        mn = parse_number(row.iloc[c_min]) if c_min < raw.shape[1] else None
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

# ── Опционные серии / доска ──
def get_asset_code_and_type(asset_input: str, asset_type_ui: str):
    return resolve_option_calc_code(asset_input, asset_type_ui)

@st.cache_data(ttl=300, show_spinner=False)
def fetch_optionseries(asset: str, asset_type_ui: str):
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries"
        data = iss_get_json(url, params={"asset_type": moex_type}, timeout=15)
        if data is None:
            continue
        series = []
        if isinstance(data, list):
            for item in data:
                if "optionseries_code" in item and "expiration_date" in item:
                    series.append({"code": item["optionseries_code"], "expiry": item["expiration_date"]})
        elif isinstance(data, dict) and "data" in data:
            for item in data["data"]:
                if "optionseries_code" in item and "expiration_date" in item:
                    series.append({"code": item["optionseries_code"], "expiry": item["expiration_date"]})
        if series:
            return series
    return []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_all_series_for_asset(asset: str, asset_type_ui: str):
    return sorted(fetch_optionseries(asset, asset_type_ui), key=lambda x: x.get("expiry", ""))

@st.cache_data(ttl=300, show_spinner=False)
def fetch_series_info(asset: str, asset_type_ui: str, series_code: str):
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    data = None
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}"
        r = iss_get(url, params={"asset_type": moex_type}, timeout=15)
        if r is None or r.status_code != 200:
            r = iss_get(url, timeout=15)
        if r is None:
            continue
        try:
            data = r.json()
        except Exception:
            continue
        if data:
            break
    if not data:
        return {}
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
def fetch_optionboard(asset: str, asset_type_ui: str, series_code: str):
    board_data, used_type = None, None
    tried = []
    base_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        for at in [base_type, "share", "futures", "index", "currency", "commodity"]:
            key = (asset_code, at)
            if key in tried:
                continue
            tried.append(key)
            url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/optionboard"
            data = iss_get_json(url, params={"asset_type": at}, timeout=15)
            if data is not None:
                board_data, used_type = data, at
                break
        if board_data:
            break
    if not board_data:
        raise RuntimeError("Не удалось получить доску опционов")
    cs = None
    try:
        info = fetch_series_info(asset, asset_type_ui, series_code)
        raw_cs = info.get("Центральный страйк")
        if raw_cs not in (None, "—", ""):
            cs = float(raw_cs)
    except Exception:
        cs = None
    board_data["central_strike"] = cs
    board_data["series_code"] = series_code
    return board_data

@st.cache_data(ttl=300, show_spinner=False)
def fetch_volatility_graph(asset: str, series_code: str, asset_type_ui: str):
    asset_code, moex_type = get_asset_code_and_type(asset, asset_type_ui)
    url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/volatility_graph"
    data = iss_get_json(url, params={"asset_type": moex_type}, timeout=15)
    return data if data is not None else []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_series_overview(asset: str, asset_type_ui: str):
    series_list = fetch_optionseries(asset, asset_type_ui)
    if not series_list:
        return pd.DataFrame()
    rows = []
    today = date.today()
    for s in series_list:
        info = fetch_series_info(asset, asset_type_ui, s["code"])
        if not info:
            continue
        ci = info.get("Опционы Call", {}) or {}
        pi = info.get("Опционы Put", {}) or {}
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
        except Exception:
            disp = expiry
        rows.append({"Тип": stype_short, "Экспирация": disp, "_expiry_raw": expiry,
                     "Объём": vol_rub, "Контр": vol_contr, "OI": oi, "Δ OI": oi_ch,
                     "_series_code": s["code"]})
    return pd.DataFrame(rows)

# ── Бары (с удалением выходных) ──
@st.cache_data(ttl=300, show_spinner=False)
def fetch_bars(secid, interval=24, days=180, engine="futures", market="forts"):
    if not secid:
        return pd.DataFrame()
    end = datetime.now()
    start = end - timedelta(days=days)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}/candles.json"
    params = {"from": start.strftime("%Y-%m-%d"), "till": end.strftime("%Y-%m-%d"),
              "interval": interval, "iss.meta": "off"}
    data = iss_get_json(url, params=params, timeout=20)
    if data is None:
        return pd.DataFrame()
    cols = data.get("candles", {}).get("columns", [])
    rows = data.get("candles", {}).get("data", [])
    if not rows or not cols:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=cols)
    df["begin"] = pd.to_datetime(df["begin"], errors="coerce")
    df = df.dropna(subset=["begin", "open", "high", "low", "close"])
    df = df[df["begin"] >= pd.Timestamp("2000-01-01")]
    df = df[(df["high"] > 0) & (df["low"] > 0) & (df["close"] > 0)]
    df = df[df["begin"].dt.dayofweek < 5]  # Удаление выходных
    return df.sort_values("begin").reset_index(drop=True)

@st.cache_data(ttl=10, show_spinner=False)
def get_last_close_price(secid: str, engine: str, market: str):
    if not secid:
        return None
    end = datetime.now()
    start = end - timedelta(days=7)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}/candles.json"
    params = {"from": start.strftime("%Y-%m-%d"), "till": end.strftime("%Y-%m-%d"),
              "interval": 24, "iss.meta": "off"}
    data = iss_get_json(url, params=params, timeout=15)
    if data is None:
        return None
    cols = data.get("candles", {}).get("columns", [])
    rows = data.get("candles", {}).get("data", [])
    if not rows or not cols:
        return None
    df = pd.DataFrame(rows, columns=cols)
    if "close" not in df.columns:
        return None
    df = df.dropna(subset=["close"])
    df = df[df["close"] > 0]
    if df.empty:
        return None
    try:
        return float(df.iloc[-1]["close"])
    except Exception:
        return None

@st.cache_data(ttl=10, show_spinner=False)
def fetch_last_price_from_iss(secid: str, asset_type_ui: str):
    if not secid:
        return {"last": None}
    engine, market = _get_engine_market(asset_type_ui)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "marketdata"}, timeout=15)
    if data is None:
        return {"last": None}
    md = data.get("marketdata", {})
    cols, rows = md.get("columns", []), md.get("data", [])
    if not rows or not cols:
        return {"last": None}
    rd = dict(zip(cols, rows[0]))
    for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN", "SETTLEPRICE"):
        val = rd.get(key)
        if val and val > 0:
            return {"last": float(val)}
    return {"last": None}

# ── Данные БА с ISS ──
@st.cache_data(ttl=600, show_spinner=False)
def fetch_futures_info_iss(secid: str):
    if not secid:
        return None
    url = f"https://iss.moex.com/iss/engines/futures/markets/forts/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities,marketdata"}, timeout=15)
    if data is None:
        return None
    result = {"last": None, "expiration": None, "secid": secid}
    sec = data.get("securities", {})
    if sec.get("data"):
        rd = dict(zip(sec["columns"], sec["data"][0]))
        for key in ("LASTTRADEDATE", "LASTDELDATE"):
            if rd.get(key):
                result["expiration"] = str(rd[key])
                break
    md = data.get("marketdata", {})
    if md.get("data"):
        rd = dict(zip(md["columns"], md["data"][0]))
        for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN", "SETTLEPRICE"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    return result

@st.cache_data(ttl=600, show_spinner=False)
def fetch_stock_info_iss(secid: str):
    if not secid:
        return None
    url = f"https://iss.moex.com/iss/engines/stock/markets/shares/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities,marketdata"}, timeout=15)
    if data is None:
        return None
    result = {"last": None, "shortname": None, "secid": secid}
    sec = data.get("securities", {})
    if sec.get("data"):
        rd = dict(zip(sec["columns"], sec["data"][0]))
        result["shortname"] = rd.get("SHORTNAME")
        for key in ("LAST", "PREVPRICE", "PREVLEGALCLOSEPRICE"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    md = data.get("marketdata", {})
    if md.get("data"):
        rd = dict(zip(md["columns"], md["data"][0]))
        for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    return result

@st.cache_data(ttl=300, show_spinner=False)
def fetch_index_info_iss(secid: str):
    if not secid:
        return None
    url = f"https://iss.moex.com/iss/engines/stock/markets/index/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities,marketdata"}, timeout=15)
    if data is None:
        return None
    result = {"last": None, "secid": secid, "expiration": None}
    md = data.get("marketdata", {})
    if md.get("data"):
        rd = dict(zip(md["columns"], md["data"][0]))
        for key in ("CURRENTVALUE", "LASTVALUE", "LAST", "LCLOSEPRICE", "OPEN"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    return result

@st.cache_data(ttl=300, show_spinner=False)
def fetch_ba_iss_info(secid: str, asset_type_ui: str):
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        return fetch_futures_info_iss(secid)
    if asset_type_ui == "Индекс":
        return fetch_index_info_iss(secid)
    return fetch_stock_info_iss(secid)

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_futures_contracts_list(asset_code: str):
    if not asset_code:
        return []
    url = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities"}, timeout=20)
    if data is None:
        return []
    try:
        cols = data["securities"]["columns"]
        rows = data["securities"]["data"]
        df = pd.DataFrame(rows, columns=cols)
        if "ASSETCODE" not in df.columns:
            return []
        df = df[df["ASSETCODE"] == asset_code.upper()]
        if df.empty:
            return []
        if "LASTTRADEDATE" in df.columns:
            df = df.dropna(subset=["LASTTRADEDATE"])
            today_str = date.today().isoformat()
            df = df[df["LASTTRADEDATE"] >= today_str].sort_values("LASTTRADEDATE")
        result = []
        for _, row in df.iterrows():
            secid = str(row.get("SECID", "")).strip()
            ltd = str(row.get("LASTTRADEDATE", "")).strip()
            if secid and ltd and ltd >= "2000-01-01":
                result.append({"secid": secid, "expiration": ltd,
                               "shortname": str(row.get("SHORTNAME", secid)).strip()})
        return result
    except Exception:
        return []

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
