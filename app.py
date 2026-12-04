# app.py — Калькулятор опционов QCKSLVR TRADING (точка входа)
import streamlit as st
from styles import APP_CSS
from utils import (fmt_px, fmt_n, build_summary, level_state, resolve_canonical_asset_code,
                   _get_engine_market, resolve_underlying_secid, sort_summary)
from data_loaders import (load_sheet_data, load_option_commissions,
                          resolve_commission, fetch_optionseries, fetch_optionboard,
                          fetch_series_overview, fetch_all_series_for_asset,
                          get_last_close_price, fetch_bars, get_asset_code_and_type)
from commissions import resolve_commission as resolve_comm, calc_option_commission
from ui_components import (render_sidebar, html_sum_row, html_levels_block,
                           html_strip, html_zone_card, html_lvl_line,
                           html_desk, html_hit_banner, html_app_title)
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
option_comm_book, option_comm_meta = load_option_commissions()

comm_pct_opt, comm_min_opt, resolved_tariff_opt, tariff_found_opt = resolve_commission(
    tariff_name_raw, option_comm_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)

level_cells = sum(1 for ss in sheet_map.values() for s in ss
                  if s.get("buy_level") is not None or s.get("sell_level") is not None)

# ── ВЫБОР АКТИВА (только из таблицы) ──
sheet_tickers = sorted(sheet_map.keys())
if not sheet_tickers:
    st.warning("Таблица оповещений пуста или недоступна.")
    st.stop()

ticker = st.selectbox("Тикер БА", sheet_tickers,
                      key="side_ticker", label_visibility="collapsed")
dec = 2
setups = sheet_map.get(ticker.upper(), [])

# ── ЦЕНЫ ТИКЕРОВ ──
@st.cache_data(ttl=30, show_spinner=False)
def _load_prices(tmap: dict) -> dict:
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
hot_count = sum(1 for x in summary_all if x["state"] == "reached")
cur_price = prices.get(ticker.upper())

# ── ОТЛОЖЕННОЕ ПРИМЕНЕНИЕ СЕТАПА (ДОЛЖНО БЫТЬ ДО САЙДБАРА!) ──
_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None:
        st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None:
        st.session_state["point_b_input"] = float(_pending["b"])

# ── САЙДБАР ──
with st.sidebar:
    st.header("Депозит и риск на сделку")
    st.markdown("База для расчёта объёма позиции и денежного риска.")
    deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(sheet_deposit),
                              step=1000.0, format="%.2f", key="deposit_input")
    st.markdown(f'<div class="ref"><div class="ref-row">Таблица&nbsp;B1: <b>{fmt_n(sheet_deposit, 2)}</b> руб.</div></div>',
                unsafe_allow_html=True)
    risk_pct = st.number_input("Риск на сделку, %", min_value=0.1, max_value=100.0,
                               value=1.0, step=0.1, key="risk_pct_input")
    st.divider()

    st.header("Лимиты загрузки")
    st.markdown("Контроль нагрузки на депозит (премия × кол-во).")
    margin_util = st.number_input("Макс. загрузка, %", min_value=10, max_value=100,
                                  value=100, step=10, key="margin_util_input")
    st.divider()

    st.header("Торговый тариф")
    if tariff_found_opt:
        st.markdown(
            f'<div class="ref"><div class="ref-row"><b>{resolved_tariff_opt}</b></div>'
            f'<div class="ref-row">комиссия: {fmt_n(comm_pct_opt, 3)}% · мин. {fmt_n(comm_min_opt, 2)} ₽</div></div>',
            unsafe_allow_html=True)
    elif tariff_name_raw:
        st.markdown(
            f'<div class="ref"><div class="ref-row" style="color:#B01B1B;">Тариф «{tariff_name_raw}» не найден</div>'
            f'<div class="ref-row">используется дефолт</div></div>',
            unsafe_allow_html=True)
    else:
        st.markdown('<div class="ref"><div class="ref-row" style="color:#5A6577;">E1 не заполнен — дефолт</div></div>',
                    unsafe_allow_html=True)
    st.divider()

    st.header("Сводка по активам")
    st.markdown("🟩 BULL · 🟥 BEAR · зона · вид сделки · 🔔 сигнал.")
    badge_class = "badge hot" if hot_count else "badge"
    st.markdown(
        f'<div class="sum-head"><span class="badge">{len({x["ticker"] for x in summary_all})} активов</span>'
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
    st.markdown("Зона 1 у A — вход, зона 2 — объём ×0.5, зона 3 у B — запрет.")
    if setups:
        st.markdown('<div class="lbl">Загрузить сетап (A/B)</div>', unsafe_allow_html=True)
        acols = st.columns(min(3, len(setups)), gap="small")
        for i, s in enumerate(setups[:3]):
            dir_label = "🟩 BULL" if s.get("dir") == "BULL" else "🟥 BEAR"
            label = f"{dir_label} {fmt_px(s['a'], dec)}"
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
        st.cache_data.clear()
        st.rerun()
    sheet_note = "таблица OK" if sheet_meta.get("ok") else "таблица недоступна"
    comm_note = "тарифы OK" if option_comm_meta.get("ok") else "тарифы недоступны"
    st.markdown(
        f'<div class="meta-note">котировки {fmt_clock(time.time())} · {sheet_note} · {comm_note}</div>',
        unsafe_allow_html=True)
    if sheet_meta.get("error"):
        st.caption(f"Таблица: {sheet_meta['error']}")

# ── ЛЕСТНИЦА ЗОН + АЛЕРТЫ ──
if cur_price:
    cat_display = setups[0].get("category", "—") if setups else "—"
    st.markdown(html_strip(fmt_px(cur_price, dec), ticker.upper(), cat_display),
                unsafe_allow_html=True)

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
        src_a, src_b = active_setup["a"], active_setup["b"]
        src_label = f"Таблица · {active_setup['dir']}"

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
    empty_zc = '<div class="zone-card z0"><span class="zn">—</span><span class="zl">зона не определена</span></div>'
    price_display = fmt_px(cur_price, dec) if cur_price else "—"
    empty_lvl = f'<div class="lvl-line off">цена {price_display}</div>'
    st.markdown(html_desk(empty_ladder, src_label, empty_zc, empty_lvl),
                unsafe_allow_html=True)

if cur_price:
    for s in setups:
        direction = s.get("dir")
        if direction is None:
            continue
        buy_lvl = s.get("buy_level")
        sell_lvl = s.get("sell_level")
        if direction == "BULL" and buy_lvl is not None and cur_price <= buy_lvl:
            st.markdown(html_hit_banner("BULL", cur_price, buy_lvl, s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)
        if direction == "BEAR" and sell_lvl is not None and cur_price >= sell_lvl:
            st.markdown(html_hit_banner("BEAR", cur_price, sell_lvl, s.get("move"), s.get("comment"), dec),
                        unsafe_allow_html=True)

# ── ВКЛАДКИ ──
tab_calc, tab_board, tab_position, tab_alerts = st.tabs([
    "Калькулятор", "Доска", "Позиция", "Оповещения",
])

# ── ВКЛАДКА 1: КАЛЬКУЛЯТОР ──
with tab_calc:
    _asset_canon = ticker.upper()
    _asset_type_ui = setups[0].get("category", "Фьючерс") if setups else "Фьючерс"

    for _k, _v in (("calc_series_list", []), ("calc_selected_series", ""),
                   ("calc_selected_expiry", ""), ("calc_autoloaded_for", (None, None))):
        if _k not in st.session_state:
            st.session_state[_k] = _v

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
        except Exception:
            _board_calc = None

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
                try:
                    _inject["central_strike"] = float(_central_inj)
                except (TypeError, ValueError):
                    pass
            _strikes_set = set()
            for _c in _calls_inj:
                if _c.get("strike") is not None:
                    _strikes_set.add(_c["strike"])
            for _p in _puts_inj:
                if _p.get("strike") is not None:
                    _strikes_set.add(_p["strike"])
            _strikes_iv_inj = []
            for _k in sorted(_strikes_set):
                _c_iv = next((c.get("volatility") for c in _calls_inj if c.get("strike") == _k), None)
                _p_iv = next((p.get("volatility") for p in _puts_inj if p.get("strike") == _k), None)
                _iv = _c_iv or _p_iv
                _k_val = float(_k)
                _strikes_iv_inj.append({"strike": int(_k_val) if _k_val.is_integer() else _k_val,
                                        "iv": float(_iv) if _iv is not None else None})
            _inject["strikes"] = _strikes_iv_inj
        except Exception:
            pass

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

# ── ВКЛАДКА 2: ДОСКА ──
with tab_board:
    render_board_tab(find_alert_levels, fetch_series_overview)

# ── ВКЛАДКА 3: ПОЗИЦИЯ ──
with tab_position:
    render_position_tab(comm_pct_opt, comm_min_opt)

# ── ВКЛАДКА 4: ОПОВЕЩЕНИЯ ──
with tab_alerts:
    render_alerts_tab()
