# app.py — Калькулятор опционов QCKSLVR TRADING (точка входа)

import streamlit as st

from styles import APP_CSS
from utils import (fmt_px, build_summary, level_state, resolve_canonical_asset_code)
from data_loaders import (load_sheet_data, load_option_commissions,
                          fetch_optionseries, fetch_optionboard,
                          fetch_series_overview, fetch_all_series_for_asset,
                          get_last_close_price, resolve_underlying_secid,
                          _get_engine_market_cached)
from commissions import resolve_option_commission
from ui_components import render_app_title, render_sidebar
from tabs.calc_tab import render_calc_tab
from tabs.board_tab import render_board_tab
from tabs.position_tab import render_position_tab
from tabs.alerts_tab import render_alerts_tab

st.set_page_config(page_title="Калькулятор опционов QCKSLVR TRADING",
                   layout="centered", initial_sidebar_state="collapsed")
st.markdown(APP_CSS, unsafe_allow_html=True)

if "cache_cleared_v1" not in st.session_state:
    st.cache_data.clear()
    st.session_state["cache_cleared_v1"] = True

# ── Данные ──
sheet_deposit, sheet_map, sheet_meta, tariff_name_raw = load_sheet_data()
commission_book, commission_meta = load_option_commissions()
comm_pct_buy, comm_min_buy, comm_pct_sell, resolved_tariff, tariff_found = \
    resolve_option_commission(tariff_name_raw, commission_book)

level_cells = sum(1 for ss in sheet_map.values() for s in ss if s.get("level") is not None)

# ── Цены тикеров (для зон и сводки) ──
@st.cache_data(ttl=30, show_spinner=False)
def _load_prices(tmap: dict) -> dict:
    prices = {}
    for t, setups in tmap.items():
        cat = setups[0].get("category", "Акция") if setups else "Акция"
        try:
            secid = resolve_underlying_secid(t.upper(), cat)
            if secid:
                eng, mkt = _get_engine_market_cached(cat)
                p = get_last_close_price(secid, eng, mkt)
                if p:
                    prices[t.upper()] = p
        except Exception:
            pass
    return prices

prices = _load_prices(sheet_map)
summary_all = build_summary(sheet_map, prices)
hot_count = sum(1 for x in summary_all if x["state"] == "reached")

render_app_title(level_cells, hot_count)

# ── Отложенное применение сетапа ──
_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None:
        st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None:
        st.session_state["point_b_input"] = float(_pending["b"])

# ── Выбор тикера для сайдбара ──
sheet_tickers = sorted(sheet_map.keys())
ticker = st.selectbox("Тикер для зон A/B", sheet_tickers or ["SBER"],
                      key="side_ticker", label_visibility="collapsed")
dec = 2
setups = sheet_map.get(ticker.upper(), [])

# ── Сайдбар ──
deposit, risk_pct, margin_util, point_a, point_b = render_sidebar(
    st.session_state.get("deposit_input", sheet_deposit), sheet_deposit,
    st.session_state.get("risk_pct_input", 1.0),
    st.session_state.get("margin_util_input", 100),
    tariff_found, resolved_tariff, tariff_name_raw,
    comm_pct_buy, comm_min_buy, comm_pct_sell,
    summary_all, hot_count, setups, ticker.upper(), dec,
    prices, sheet_meta, commission_meta, __import__("time").time())

# ── Вкладки ──
tab_calc, tab_board, tab_position, tab_alerts = st.tabs(
    ["Калькулятор", "Доска", "Позиция", "Оповещения"])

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
    if d == "LONG":
        return {"buy": a, "sell": b, "found": a is not None and b is not None}
    if d == "SHORT":
        return {"buy": b, "sell": a, "found": a is not None and b is not None}
    return {"buy": a, "sell": b, "found": a is not None and b is not None}

with tab_calc:
    render_calc_tab(get_alert_assets_list, find_alert_levels, resolve_underlying_secid)
with tab_board:
    render_board_tab(find_alert_levels, fetch_series_overview)
with tab_position:
    render_position_tab(comm_pct_buy, comm_min_buy, comm_pct_sell)
with tab_alerts:
    render_alerts_tab()
