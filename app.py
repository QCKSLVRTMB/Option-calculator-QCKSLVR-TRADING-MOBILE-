# app.py — Калькулятор опционов QCKSLVR TRADING (главный файл)

import streamlit as st
from styles import APP_CSS
from utils import (fmt_px, fmt_n, build_summary, level_state, resolve_canonical_asset_code,
                   _get_engine_market, resolve_underlying_secid)
from data_loaders import (load_sheet_data, load_commissions, load_option_commissions,
                          resolve_commission, fetch_optionseries, fetch_optionboard,
                          fetch_series_overview, fetch_all_series_for_asset,
                          get_last_close_price, fetch_bars, get_asset_code_and_type)
from commissions import resolve_commission as resolve_comm, calc_option_commission
from ui_components import render_sidebar
from tabs.calc_tab import render_calc_tab
from tabs.board_tab import render_board_tab
from tabs.position_tab import render_position_tab
from tabs.alerts_tab import render_alerts_tab
import time

# Константы
SHEET_ID = "1cHQnG1M7gQI5BpL9W0ijWgK-AI38NleQW_DOxccLDm0"
DEFAULT_COMM_PCT = 0.05
DEFAULT_COMM_MIN = 20.0

# Настройка страницы
st.set_page_config(
    page_title="Калькулятор опционов QCKSLVR TRADING",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Применение CSS
st.markdown(APP_CSS, unsafe_allow_html=True)

# Очистка кэша при первом запуске
if "cache_cleared_v1" not in st.session_state:
    st.cache_data.clear()
    st.session_state["cache_cleared_v1"] = True

# Загрузка данных
sheet_deposit, sheet_map, sheet_meta, tariff_name_raw = load_sheet_data()
commission_book, commission_meta = load_commissions()
option_comm_book, option_comm_meta = load_option_commissions()

# Разрешение тарифа фьючерсов
comm_pct_fut, comm_min_fut, resolved_tariff_fut, tariff_found_fut = resolve_commission(
    tariff_name_raw, commission_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)

# Разрешение тарифа опционов (используем тот же тариф_name_raw)
comm_pct_opt, comm_min_opt, resolved_tariff_opt, tariff_found_opt = resolve_commission(
    tariff_name_raw, option_comm_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)

level_cells = sum(1 for ss in sheet_map.values() for s in ss if s.get("level") is not None)

# ── ОБЩИЕ ПОЛЯ ТИКЕРА И КАТЕГОРИИ (для всех вкладок) ──
st.markdown("**📊 Выбор актива**")
_pc1, _pc2 = st.columns([3, 2])
with _pc1:
    _raw_asset = st.text_input(
        "Тикер", value=st.session_state.get("global_ticker", "SBER"),
        key="global_ticker_input", placeholder="SBER, GAZP…").strip()
with _pc2:
    _cat_opts = ["Акция", "Фьючерс", "Валюта", "Товар", "Индекс"]
    _cat_idx = _cat_opts.index(st.session_state.get("global_category", "Акция")) if st.session_state.get("global_category") in _cat_opts else 0
    _asset_type_ui = st.selectbox("Категория", _cat_opts, index=_cat_idx,
                                  key="global_category_select")

# Сохраняем в session_state для всех вкладок
st.session_state["global_ticker"] = resolve_canonical_asset_code(_raw_asset, _asset_type_ui)
st.session_state["global_category"] = _asset_type_ui

# Вкладки
tab_calc, tab_board, tab_position, tab_alerts = st.tabs([
    "Калькулятор", "Доска", "Позиция", "Оповещения",
])

# Функции для передачи в модули
def get_alert_assets_list():
    items = []
    seen = set()
    for t, setups in sheet_map.items():
        for s in setups:
            key = f"{t}|{s.get('category','')}"
            if key in seen:
                continue
            seen.add(key)
            items.append({"ticker": t, "category": s.get("category", "Акция")})
    return sorted(items, key=lambda x: (x["ticker"], x["category"]))

def find_alert_levels(ticker: str, category: str = None):
    t = ticker.upper().strip()
    setups = sheet_map.get(t, [])
    if not setups:
        return {"buy": None, "sell": None, "found": False}
    if category:
        for s in setups:
            if s.get("category") == category:
                setups = [s]
                break
    s = setups[0]
    a, b, d = s.get("a"), s.get("b"), s.get("dir")
    if d == "BULL":
        return {"buy": a, "sell": b, "found": a is not None and b is not None}
    if d == "BEAR":
        return {"buy": b, "sell": a, "found": a is not None and b is not None}
    return {"buy": a, "sell": b, "found": a is not None and b is not None}

# Цены тикеров
@st.cache_data(ttl=30, show_spinner=False)
def _load_prices(tmap: dict) -> dict:
    prices = {}
    for t, setups in tmap.items():
        cat = setups[0].get("category", "Акция") if setups else "Акция"
        try:
            secid = resolve_underlying_secid(t.upper(), cat)
            if secid:
                eng, mkt = _get_engine_market(cat)
                p = get_last_close_price(secid, eng, mkt)
                if p:
                    prices[t.upper()] = p
        except Exception:
            pass
    return prices

prices = _load_prices(sheet_map)
summary_all = build_summary(sheet_map, prices)
hot_count = sum(1 for x in summary_all if x["state"] == "reached")

# Сайдбар
deposit, risk_pct, margin_util, point_a, point_b = render_sidebar(
    st.session_state.get("deposit_input", sheet_deposit), sheet_deposit,
    st.session_state.get("risk_pct_input", 1.0),
    st.session_state.get("margin_util_input", 100),
    tariff_found_opt, resolved_tariff_opt, tariff_name_raw,
    comm_pct_opt, comm_min_opt, comm_pct_opt,
    summary_all, hot_count, sheet_map.get(st.session_state.get("global_ticker", "").upper(), []),
    st.session_state.get("global_ticker", "").upper(), 2,
    prices, sheet_meta, option_comm_meta, time.time())

# Отложенное применение сетапа
_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None:
        st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None:
        st.session_state["point_b_input"] = float(_pending["b"])

# Отрисовка вкладок
with tab_calc:
    render_calc_tab(get_alert_assets_list, find_alert_levels, resolve_underlying_secid,
                    comm_pct_opt, comm_min_opt)
with tab_board:
    render_board_tab(find_alert_levels, fetch_series_overview)
with tab_position:
    render_position_tab(comm_pct_opt, comm_min_opt)
with tab_alerts:
    render_alerts_tab()
