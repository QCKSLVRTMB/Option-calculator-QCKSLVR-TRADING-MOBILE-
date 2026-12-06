# app.py — Калькулятор опционов QCKSLVR TRADING (точка входа)
import time
import streamlit as st

from styles import APP_CSS

# Из utils — только то, что там реально определено
from utils import (
    fmt_px, fmt_n, fmt_clock,
    build_summary, sort_summary, level_state,
    determine_zone, zone_ladder_html, get_option_strategy,
    resolve_canonical_asset_code, resolve_underlying_secid,
    _get_engine_market,
    ZONE_EMOJI, ZONE_LABEL, BELL, DIR_EMOJI,
)

# HTML-хелперы и сайдбар живут в ui_components
from ui_components import (
    render_sidebar,
    html_app_title, html_strip, html_zone_card, html_lvl_line,
    html_desk, html_hit_banner, html_sum_row, html_levels_block,
    html_empty_ladder, html_empty_zone_card,
)

from data_loaders import (
    load_sheet_data, load_option_commissions, resolve_commission,
    fetch_optionseries, fetch_optionboard, fetch_series_overview,
    fetch_all_series_for_asset, get_last_close_price, fetch_bars,
    get_asset_code_and_type,
)

from tabs.calc_tab import render_calc_tab
from tabs.board_tab import render_board_tab
from tabs.position_tab import render_position_tab
from tabs.alerts_tab import render_alerts_tab

# ── Константы ──
DEFAULT_COMM_PCT = 0.05
DEFAULT_COMM_MIN = 20.0

st.set_page_config(
    page_title="Калькулятор опционов QCKSLVR TRADING",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(APP_CSS, unsafe_allow_html=True)

if "cache_cleared_v1" not in st.session_state:
    st.cache_data.clear()
    st.session_state["cache_cleared_v1"] = True

# ── Загрузка данных ──
sheet_deposit, sheet_map, sheet_meta, tariff_name_raw = load_sheet_data()
option_comm_book, option_comm_meta = load_option_commissions()

comm_pct_opt, comm_min_opt, resolved_tariff_opt, tariff_found_opt = resolve_commission(
    tariff_name_raw, option_comm_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)

level_cells = sum(
    1 for ss in sheet_map.values() for s in ss
    if s.get("buy_level") is not None or s.get("sell_level") is not None
)

st.markdown(html_app_title(level_cells), unsafe_allow_html=True)

# ── Выбор актива (только из таблицы) ──
sheet_tickers = sorted(sheet_map.keys())
if not sheet_tickers:
    st.warning("Таблица оповещений пуста или недоступна.")
    st.stop()

ticker = st.selectbox("Тикер БА", sheet_tickers,
                      key="side_ticker", label_visibility="collapsed")
dec = 2
setups = sheet_map.get(ticker.upper(), [])
default_category = setups[0].get("category", "Фьючерс") if setups else "Фьючерс"

st.session_state["global_ticker"] = ticker.upper()
st.session_state["global_category"] = default_category


# ── Цены тикеров ──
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
                if p:
                    prices[t.upper()] = p
        except Exception:
            pass
    return prices


prices = _load_prices(sheet_map)
summary_all = build_summary(sheet_map, prices)
hot_count = sum(1 for x in summary_all if x.get("state") == "reached")
cur_price = prices.get(ticker.upper())

if cur_price is not None:
    st.session_state["_current_market_price"] = cur_price

# ── ОТЛОЖЕННОЕ ПРИМЕНЕНИЕ СЕТАПА — строго ДО сайдбара ──
_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None:
        st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None:
        st.session_state["point_b_input"] = float(_pending["b"])

# ── САЙДБАР ──
deposit, risk_pct, margin_util, point_a, point_b = render_sidebar(
    deposit=st.session_state.get("deposit_input", sheet_deposit),
    sheet_deposit=sheet_deposit,
    risk_pct=st.session_state.get("risk_pct_input", 1.0),
    margin_util=st.session_state.get("margin_util_input", 100),
    tariff_found=tariff_found_opt,
    resolved_tariff=resolved_tariff_opt,
    tariff_name_raw=tariff_name_raw,
    comm_pct_buy=comm_pct_opt,
    comm_min_buy=comm_min_opt,
    comm_pct_sell=comm_pct_opt,
    summary_all=summary_all,
    hot_count=hot_count,
    setups=setups,
    ticker=ticker,
    dec=dec,
    prices=prices,
    sheet_meta=sheet_meta,
    commission_meta=option_comm_meta,
    fut_ts=time.time(),
)

# ── Полоса цены ──
if cur_price is not None:
    st.markdown(html_strip(fmt_px(cur_price, dec), ticker.upper(), default_category),
                unsafe_allow_html=True)

# ── Определение источника A/B ──
manual_ab = point_a is not None and point_b is not None and point_a != point_b
active_setup = None
src_a = None
src_b = None
src_label = "A/B не заданы"

if manual_ab:
    src_a, src_b = float(point_a), float(point_b)
    src_label = "По введённым A/B"
else:
    for s in setups:
        if s.get("dir"):
            active_setup = s
            break
    if active_setup:
        src_a = active_setup.get("a")
        src_b = active_setup.get("b")
        src_label = "Таблица · " + str(active_setup.get("dir"))

cur_zone, cur_info = (determine_zone(cur_price, src_a, src_b)
                      if src_a is not None else (None, None))

cur_level = None
cur_lvl_state = "none"
if active_setup is not None:
    _dir = active_setup.get("dir")
    cur_level = (active_setup.get("buy_level") if _dir == "BULL"
                 else active_setup.get("sell_level"))
    cur_lvl_state = level_state(cur_price, {"level": cur_level, "a": src_a, "dir": _dir})
elif manual_ab:
    _d = "BULL" if src_a < src_b else "BEAR"
    for s in setups:
        if s.get("dir") == _d:
            cur_level = s.get("buy_level") if _d == "BULL" else s.get("sell_level")
            cur_lvl_state = level_state(cur_price, {"level": cur_level, "a": src_a, "dir": _d})
            break

# ── Лестница зон ──
if cur_info and cur_price is not None:
    ladder = zone_ladder_html(cur_info, cur_price, cur_level, cur_lvl_state, dec)
    zone_card = html_zone_card(cur_zone, cur_info.get("dir"), cur_price, dec)
    lvl_line = html_lvl_line(cur_level, cur_lvl_state, cur_info.get("dir"), cur_price, dec)
    st.markdown(html_desk(ladder, src_label, zone_card, lvl_line), unsafe_allow_html=True)
else:
    price_display = fmt_px(cur_price, dec) if cur_price is not None else "—"
    empty_lvl = '<div class="lvl-line off">цена ' + price_display + '</div>'
    st.markdown(html_desk(html_empty_ladder(), src_label,
                          html_empty_zone_card(), empty_lvl),
                unsafe_allow_html=True)

# ── Алерты по уровням ──
if cur_price is not None:
    for s in setups:
        _dir = s.get("dir")
        if _dir is None:
            continue
        buy_lvl = s.get("buy_level")
        sell_lvl = s.get("sell_level")
        if _dir == "BULL" and buy_lvl is not None and cur_price <= buy_lvl:
            st.markdown(html_hit_banner("BULL", cur_price, buy_lvl,
                                        s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)
        if _dir == "BEAR" and sell_lvl is not None and cur_price >= sell_lvl:
            st.markdown(html_hit_banner("BEAR", cur_price, sell_lvl,
                                        s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)


# ── Хелперы для вкладок ──
def get_alert_assets_list():
    items = []
    seen = set()
    for t, ss in sheet_map.items():
        for s in ss:
            cat = s.get("category", "")
            key = t + "|" + cat
            if key in seen:
                continue
            seen.add(key)
            items.append({"ticker": t, "category": cat or "Акция"})
    return sorted(items, key=lambda x: (x["ticker"], x["category"]))


def find_alert_levels(ticker_val, category=None):
    t = str(ticker_val).upper().strip()
    ss = sheet_map.get(t, [])
    if not ss:
        return {"buy": None, "sell": None, "found": False}
    if category:
        for s in ss:
            if s.get("category") == category:
                ss = [s]
                break
    s = ss[0]
    buy = s.get("buy_level")
    sell = s.get("sell_level")
    return {"buy": buy, "sell": sell,
            "found": buy is not None or sell is not None}


# ── ВКЛАДКИ ──
tab_calc, tab_board, tab_position, tab_alerts = st.tabs([
    "Калькулятор", "Доска", "Позиция", "Оповещения",
])

with tab_calc:
    render_calc_tab(get_alert_assets_list, find_alert_levels,
                    resolve_underlying_secid, comm_pct_opt, comm_min_opt)

with tab_board:
    render_board_tab(find_alert_levels, fetch_series_overview)

with tab_position:
    render_position_tab(comm_pct_opt, comm_min_opt)

with tab_alerts:
    render_alerts_tab()
