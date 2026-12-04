# tabs/board_tab.py — Вкладка «Доска» (22 колонки, цвета/подсветка БЕЗ изменений)

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from data_loaders import fetch_optionseries, fetch_optionboard, fetch_volatility_graph
from utils import resolve_canonical_asset_code, format_series_label

_PLOTLY_STATIC_CONFIG = {
    'staticPlot': True, 'displayModeBar': False, 'displaylogo': False,
    'scrollZoom': False, 'doubleClick': False, 'showTips': False, 'responsive': True,
}

def push_strikes_to_calculator(strikes_iv: list, central_strike):
    """postMessage-мост к index.html (как в исходном app)."""
    import json
    import streamlit.components.v1 as components
    payload = {"type": "setStrikes", "strikes": strikes_iv, "central": central_strike}
    delays_js = "\n".join([f"setTimeout(send, {d});" for d in (300, 1500)])
    js = f"""
<script>
(function() {{
    const payload = {json.dumps(payload, ensure_ascii=False)};
    function send() {{
        try {{
            const frames = window.parent.document.querySelectorAll('iframe');
            frames.forEach(f => {{
                try {{ f.contentWindow.postMessage(payload, '*'); }} catch (e) {{}}
            }});
        }} catch (e) {{}}
    }}
    send(); {delays_js}
}})();
</script>
"""
    components.html(js, height=0)


def render_board_tab(find_alert_levels, fetch_series_overview):
    for _k, _v in (
        ("board_asset", "SBER"), ("board_category", "Акция"),
        ("board_series_list", []), ("board_series_code", ""),
        ("board_expiry", ""), ("board_autoloaded_for", (None, None)),
    ):
        if _k not in st.session_state:
            st.session_state[_k] = _v

    _bc1, _bc2 = st.columns([3, 2])
    with _bc1:
        _board_raw_asset = st.text_input("Тикер", value=st.session_state.board_asset,
                                         key="board_asset_input", placeholder="SBER, GAZP…").strip()
    with _bc2:
        _cat_opts = ["Акция", "Фьючерс", "Валюта", "Товар", "Индекс"]
        _cat_idx = (_cat_opts.index(st.session_state.board_category)
                    if st.session_state.board_category in _cat_opts else 0)
        _board_cat = st.selectbox("Категория", _cat_opts, index=_cat_idx, key="board_category_select")

    _btn_reload = st.button("🔄 Обновить серии", use_container_width=True, key="board_reload_btn")
    _board_asset = resolve_canonical_asset_code(_board_raw_asset, _board_cat)
    if (_board_asset != st.session_state.board_asset
            or _board_cat != st.session_state.board_category):
        st.session_state.board_asset = _board_asset
        st.session_state.board_category = _board_cat
        st.session_state.board_series_list = []
        st.session_state.board_series_code = ""
        st.session_state.board_expiry = ""
        st.session_state.board_autoloaded_for = (None, None)

    _board_loaded_for = st.session_state.get("board_autoloaded_for", (None, None))
    _need_reload = (_board_asset and (_board_asset, _board_cat) != _board_loaded_for) or _btn_reload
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
        return

    st.markdown("##### Все серии")
    try:
        _df_overview = fetch_series_overview(_board_asset, _board_cat)
    except Exception:
        _df_overview = pd.DataFrame()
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
        try:
            _sel_rows = list(getattr(_sel_event.selection, "rows", []) or [])
        except Exception:
            _sel_rows = []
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
        return

    st.markdown(f"##### Доска: **{_board_asset}** · {format_series_label(_active_expiry)}")
    _board_levels = find_alert_levels(_board_asset, category=_board_cat)
    _board_buy_level = float(_board_levels["buy"] or 0) if _board_levels["found"] else 0.0
    _board_sell_level = float(_board_levels["sell"] or 0) if _board_levels["found"] else 0.0

    highlight_on = st.toggle("🎨 Подсветка", value=True, key="board_highlight")
    try:
        board = fetch_optionboard(_board_asset, _board_cat, _active_series_code)
    except Exception as e:
        st.error(f"Не удалось загрузить доску: {e}")
        return
    if not board:
        return

    calls = board.get('call') or []
    puts = board.get('put') or []
    central = board.get('central_strike')
    strikes = sorted({c['strike'] for c in calls} | {p['strike'] for p in puts})
    c_map = {c['strike']: c for c in calls}
    p_map = {p['strike']: p for p in puts}

    def nearest_strike(level, strikes_list):
        if level is None or level <= 0 or not strikes_list:
            return None
        return min(strikes_list, key=lambda s: abs(float(s) - float(level)))

    buy_strike_match = nearest_strike(_board_buy_level, strikes)
    sell_strike_match = nearest_strike(_board_sell_level, strikes)

    strikes_iv = []
    for _k in strikes:
        _c = c_map.get(_k, {}); _p = p_map.get(_k, {})
        _iv = _c.get('volatility') or _p.get('volatility')
        strikes_iv.append({"strike": int(_k) if float(_k).is_integer() else _k,
                           "iv": float(_iv) if _iv is not None else None})
    push_strikes_to_calculator(strikes_iv, central)

    # ── 22 колонки: цвета и правила выделения — БЕЗ ИЗМЕНЕНИЙ ──
    rows = []
    for _k in strikes:
        _c = c_map.get(_k, {}); _p = p_map.get(_k, {})
        _iv = _c.get('volatility') or _p.get('volatility')
        rows.append({
            "C_Tk": _c.get('secid', '—'), "C_ρ": _c.get('rho'), "C_Θ": _c.get('theta'),
            "C_ν": _c.get('vega'), "C_Γ": _c.get('gamma'), "C_Δ": _c.get('delta'),
            "C_Теор": _c.get('theorprice'), "C_Посл": _c.get('last'),
            "C_Оф": _c.get('offer'), "C_Бид": _c.get('bid'),
            "K": _k, "IV%": _iv,
            "P_Бид": _p.get('bid'), "P_Оф": _p.get('offer'), "P_Посл": _p.get('last'),
            "P_Теор": _p.get('theorprice'), "P_Δ": _p.get('delta'), "P_Γ": _p.get('gamma'),
            "P_ν": _p.get('vega'), "P_Θ": _p.get('theta'), "P_ρ": _p.get('rho'),
            "P_Tk": _p.get('secid', '—'),
        })
    df = pd.DataFrame(rows)

    def _delta_color(delta):
        if not isinstance(delta, (int, float)):
            return None
        d = abs(delta)
        if 0.25 <= d <= 0.45:
            return "#00c73c"
        if (0.15 <= d < 0.25) or (0.45 < d <= 0.55):
            return "#f5c100"
        return "#e63946"

    def _bid_offer_color(price, theor, is_bid):
        if not isinstance(price, (int, float)) or not isinstance(theor, (int, float)):
            return None
        if price <= 0 or theor <= 0:
            return None
        if is_bid and price > theor:
            return "#fb92f0"
        if (not is_bid) and price < theor:
            return "#9c00ff"
        return None

    def style_row(row):
        _strike = float(row["K"])
        is_central = central is not None and abs(_strike - float(central)) < 0.01
        is_buy_strike = (buy_strike_match is not None
                         and abs(_strike - float(buy_strike_match)) < 0.01)
        is_sell_strike = (sell_strike_match is not None
                          and abs(_strike - float(sell_strike_match)) < 0.01)
        styles = []
        for col in row.index:
            style = ""
            if col.startswith("C_"):
                style = "background-color: #dbf3df"
            elif col.startswith("P_"):
                style = "background-color: #ffcdce"
            if col == "K":
                if is_sell_strike:
                    style = "background-color:#fb92f0;color:white;font-weight:700"
                elif is_buy_strike:
                    style = "background-color:#9c00ff;color:white;font-weight:700"
                elif is_central:
                    style = "background-color:#e3e7ec;font-weight:700"
            elif col == "IV%" and is_central:
                style = "background-color:#e3e7ec;font-weight:700"
            if highlight_on:
                if col in ("C_Δ", "P_Δ"):
                    c = _delta_color(row[col])
                    if c:
                        style = f"background-color:{c};color:white;font-weight:600"
                elif col in ("C_Бид", "P_Бид", "C_Оф", "P_Оф"):
                    _opt = c_map.get(_strike, {}) if col.startswith("C_") else p_map.get(_strike, {})
                    _theor = _opt.get('theorprice')
                    _is_bid = col.endswith("_Бид")
                    c = _bid_offer_color(row[col], _theor, _is_bid)
                    if c:
                        style = f"background-color:{c};color:white;font-weight:700"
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
    _board_container = st.container()
    with _board_container:
        st.markdown(
            "<style>"
            "div[data-testid='stDataFrame'] div[role='gridcell'] {"
            "  font-size: 10px !important; padding: 1px 2px !important;}"
            "div[data-testid='stDataFrame'] div[role='columnheader'] {"
            "  font-size: 10px !important; padding: 1px 2px !important;}"
            "</style>", unsafe_allow_html=True)
        st.dataframe(
            df.style.apply(style_row, axis=1).format(
                {"K": "{:.0f}", "IV%": "{:.1f}"}, precision=2, na_rep="—"),
            column_config=column_display, use_container_width=True,
            height=520, hide_index=True)

    _caption_extra = ""
    if buy_strike_match is not None:
        _caption_extra += f" · покупка ≈ **{buy_strike_match}**"
    if sell_strike_match is not None:
        _caption_extra += f" · продажа ≈ **{sell_strike_match}**"
    st.caption(f"Центр: **{central if central is not None else '—'}** · "
               f"{len(df)} страйков{_caption_extra} · 👉 тяните таблицу влево")

    st.markdown("##### Улыбка волатильности")
    try:
        points = fetch_volatility_graph(_board_asset, _active_series_code, _board_cat)
    except Exception:
        points = []
    if points:
        strikes_g = [p['strike'] for p in points]
        vols_g = [p['volatility'] for p in points]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=strikes_g, y=vols_g, mode='lines+markers',
                                 line=dict(color='#2c7da0', width=2),
                                 fill='tozeroy', fillcolor='rgba(44,125,160,0.1)',
                                 name='IV, %'))
        fig.update_layout(title=dict(text="Улыбка IV", font=dict(size=11)),
                          xaxis_title="Страйк", yaxis_title="IV, %", height=280,
                          margin=dict(l=6, r=6, t=28, b=12),
                          xaxis=dict(tickformat=".0f", fixedrange=True),
                          yaxis=dict(tickformat=".2f", fixedrange=True), hovermode=False)
        st.plotly_chart(fig, use_container_width=True, config=_PLOTLY_STATIC_CONFIG)
    else:
        st.caption("Данные улыбки недоступны.")
