# tabs/alerts_tab.py — Вкладка «Оповещения»: интерфейс как есть, источник — Google Sheets из "11"

from datetime import datetime

import pandas as pd
import streamlit as st

from data_loaders import (load_sheet_data, get_last_close_price,
                          resolve_underlying_secid, fetch_last_price_from_iss)
from utils import _get_engine_market, fmt_px

def render_alerts_tab():
    for _k, _v in (
        ("alerts_df", None), ("alerts_loaded_at", None),
        ("alerts_view_mode", "Карточки"),
    ):
        if _k not in st.session_state:
            st.session_state[_k] = _v

    _ctrl1, _ctrl2 = st.columns([1, 1])
    with _ctrl1:
        if st.button("🔄 Обновить", use_container_width=True, type="primary",
                     key="alerts_manual_refresh"):
            st.cache_data.clear()
            st.session_state.alerts_loaded_at = None
            st.session_state["_alert_levels_cache"] = {}
            st.rerun()
    with _ctrl2:
        _view_mode = st.radio("Вид", ["Карточки", "Таблица"],
                              index=0 if st.session_state.alerts_view_mode == "Карточки" else 1,
                              horizontal=True, label_visibility="collapsed",
                              key="alerts_view_mode_radio")
        st.session_state.alerts_view_mode = _view_mode

    # Источник — Google Sheets из "11" (Зигзаг уже отфильтрован в load_sheet_data)
    deposit, tmap, meta, tariff = load_sheet_data()
    if meta.get("error"):
        st.warning(f"⚠ {meta['error']}")
    rows = []
    for t, setups in tmap.items():
        for s in setups:
            a = s.get("a")
            b = s.get("b")
            lvl = s.get("level")
            d = s.get("dir")
            # Уровень покупок = A (LONG) или B (SHORT); продаж — наоборот
            if d == "LONG":
                buy_lvl, sell_lvl = a, b
            else:
                buy_lvl, sell_lvl = b, a
            rows.append({"Тикер БА": t, "Категория БА": s.get("category", ""),
                         "Уровень покупок": buy_lvl, "Уровень продаж": sell_lvl,
                         "Уровень": lvl, "Движение": s.get("move", "")})
    st.session_state.alerts_df = pd.DataFrame(rows) if rows else None
    st.session_state.alerts_loaded_at = datetime.now().strftime("%H:%M:%S")
    st.caption(f"Источник: **Google Sheets** · {st.session_state.alerts_loaded_at} · "
               f"«Зигзаг» исключён")

    if st.session_state.alerts_df is None or st.session_state.alerts_df.empty:
        st.info("Нет данных.")
        return

    @st.fragment(run_every="30s")
    def _render_alerts_live():
        _df_alerts = st.session_state.get("alerts_df")
        if _df_alerts is None or _df_alerts.empty:
            return
        _rows_out = []
        for _, _row in _df_alerts.iterrows():
            _ticker = str(_row["Тикер БА"]).strip()
            _category = str(_row["Категория БА"]).strip()
            _lvl_buy = float(_row["Уровень покупок"]) if pd.notna(_row["Уровень покупок"]) else None
            _lvl_sell = float(_row["Уровень продаж"]) if pd.notna(_row["Уровень продаж"]) else None
            _last = None
            try:
                _secid_alert = resolve_underlying_secid(_ticker.upper(), _category)
                if _secid_alert:
                    _eng_alert, _mkt_alert = _get_engine_market(_category)
                    _last = get_last_close_price(_secid_alert, _eng_alert, _mkt_alert)
            except Exception:
                pass
            if _last is None:
                try:
                    _secid_alert = resolve_underlying_secid(_ticker.upper(), _category)
                    if _secid_alert:
                        _info_fb = fetch_last_price_from_iss(_secid_alert, _category)
                        if _info_fb and _info_fb.get("last"):
                            _last = float(_info_fb["last"])
                except Exception:
                    pass
            if _last and _last > 0 and _lvl_buy and _lvl_sell:
                _buy_dev = (_lvl_buy - _last) / _last * 100.0
                _sell_dev = (_lvl_sell - _last) / _last * 100.0
                _buy_active = _last <= _lvl_buy
                _sell_active = _last >= _lvl_sell
            else:
                _buy_dev = _sell_dev = None
                _buy_active = _sell_active = False
            _rows_out.append({"ticker": _ticker, "category": _category,
                              "lvl_buy": _lvl_buy, "lvl_sell": _lvl_sell,
                              "buy_dev_pct": _buy_dev, "sell_dev_pct": _sell_dev,
                              "market_price": _last,
                              "buy_active": _buy_active, "sell_active": _sell_active})
        _n_total = len(_rows_out)
        _n_quotes = sum(1 for _r in _rows_out if _r["market_price"])
        _n_buy = sum(1 for _r in _rows_out if _r["buy_active"])
        _n_sell = sum(1 for _r in _rows_out if _r["sell_active"])
        _s1, _s2, _s3, _s4 = st.columns(4)
        with _s1:
            st.metric("Всего", _n_total)
        with _s2:
            st.metric("Цены", _n_quotes)
        with _s3:
            st.metric("Покупка", _n_buy)
        with _s4:
            st.metric("Продажа", _n_sell)
        st.caption("🔄 30 сек · CLOSE D1")
        if st.session_state.alerts_view_mode == "Карточки":
            for _r in _rows_out:
                st.markdown(_render_alert_card(_r), unsafe_allow_html=True)
        else:
            _tbl_rows = []
            for _r in _rows_out:
                _tbl_rows.append({"Тикер": _r["ticker"], "Кат.": _r["category"],
                                  "Покупка": _r["lvl_buy"], "ΔП%": _r["buy_dev_pct"],
                                  "Продажа": _r["lvl_sell"], "ΔПр%": _r["sell_dev_pct"],
                                  "Цена": _r["market_price"], "✓П": _r["buy_active"],
                                  "✓Пр": _r["sell_active"]})
            _df_out = pd.DataFrame(_tbl_rows)
            def _style_alert_row(_row):
                _styles = []
                for _col in _row.index:
                    _style = ""
                    if _col in ("✓П", "✓Пр"):
                        if _row[_col] is True:
                            _style = "background-color:#0E9F6E;color:#ffffff;font-weight:700;"
                    elif _col == "ΔП%" and _row[_col] is not None:
                        _style = "color:#046C4E;font-weight:700;" if _row[_col] <= 0 else "color:#B01B1B;"
                    elif _col == "ΔПр%" and _row[_col] is not None:
                        _style = "color:#046C4E;font-weight:700;" if _row[_col] >= 0 else "color:#B01B1B;"
                    _styles.append(_style)
                return _styles
            st.dataframe(
                _df_out.style.apply(_style_alert_row, axis=1).format({
                    "Покупка": "{:,.2f}", "Продажа": "{:,.2f}", "ΔП%": "{:+.2f}%",
                    "ΔПр%": "{:+.2f}%", "Цена": "{:,.2f}",
                    "✓П": lambda v: "✓" if v else "·", "✓Пр": lambda v: "✓" if v else "·",
                }, na_rep="—"),
                use_container_width=True, hide_index=True,
                height=min(120 + 30 * len(_df_out), 480))
    _render_alerts_live()


def _render_alert_card(r: dict) -> str:
    _ticker, _category, _last = r["ticker"], r["category"], r["market_price"]
    _lvl_buy, _lvl_sell = r["lvl_buy"], r["lvl_sell"]
    _buy_dev, _sell_dev = r["buy_dev_pct"], r["sell_dev_pct"]
    _buy_active, _sell_active = r["buy_active"], r["sell_active"]
    _price_str = f"{_last:,.2f} ₽" if _last else "— ₽"
    _buy_dev_str = f"{_buy_dev:+.2f} %" if _buy_dev is not None else "—"
    _sell_dev_str = f"{_sell_dev:+.2f} %" if _sell_dev is not None else "—"
    _buy_bg = "#0E9F6E" if _buy_active else "#E9EEF6"
    _buy_fg = "#ffffff" if _buy_active else "#5A6577"
    _sell_bg = "#0E9F6E" if _sell_active else "#E9EEF6"
    _sell_fg = "#ffffff" if _sell_active else "#5A6577"
    _buy_mark = "✓" if _buy_active else "·"
    _sell_mark = "✓" if _sell_active else "·"
    _buy_txt = fmt_px(_lvl_buy, 2) if _lvl_buy is not None else "—"
    _sell_txt = fmt_px(_lvl_sell, 2) if _lvl_sell is not None else "—"
    return f"""
<div style="border:1px solid #D3DCEA; border-radius:9px; padding:8px 10px;
            background:#ffffff; margin-bottom:6px;">
    <div style="display:flex; justify-content:space-between; align-items:baseline;">
        <div style="font-size:1.05rem; font-weight:700; color:#0B1220; line-height:1.1;
                    font-family:ui-monospace,Menlo,monospace;">{_ticker}</div>
        <div style="font-size:.98rem; font-weight:700; color:#0B1220;
                    font-family:ui-monospace,Menlo,monospace;">{_price_str}</div>
    </div>
    <div style="font-size:.62rem; color:#5A6577; margin-top:2px;
                text-transform:uppercase; letter-spacing:.06em;">{_category}</div>
    <div style="display:flex; gap:5px; margin-top:8px;">
        <div style="flex:1; background:#F5F8FD; border:1px solid #D3DCEA;
                    border-radius:6px; padding:6px 8px;">
            <div style="font-size:.55rem; color:#333; font-weight:700;
                        text-transform:uppercase; letter-spacing:.06em;">Покупка</div>
            <div style="font-size:.95rem; font-weight:700; color:#0B1220;
                        line-height:1.2; margin-top:2px;">{_buy_txt}</div>
            <div style="font-size:.72rem; color:#333; margin-top:1px;">{_buy_dev_str}</div>
        </div>
        <div style="flex:1; background:#F5F8FD; border:1px solid #D3DCEA;
                    border-radius:6px; padding:6px 8px;">
            <div style="font-size:.55rem; color:#333; font-weight:700;
                        text-transform:uppercase; letter-spacing:.06em;">Продажа</div>
            <div style="font-size:.95rem; font-weight:700; color:#0B1220;
                        line-height:1.2; margin-top:2px;">{_sell_txt}</div>
            <div style="font-size:.72rem; color:#333; margin-top:1px;">{_sell_dev_str}</div>
        </div>
    </div>
    <div style="display:flex; gap:5px; margin-top:7px;">
        <div style="flex:1; text-align:center; padding:5px; border-radius:6px;
                    font-size:.78rem; font-weight:700; background:{_buy_bg};
                    color:{_buy_fg}; letter-spacing:.05em;">{_buy_mark} ПОКУПКА</div>
        <div style="flex:1; text-align:center; padding:5px; border-radius:6px;
                    font-size:.78rem; font-weight:700; background:{_sell_bg};
                    color:{_sell_fg}; letter-spacing:.05em;">{_sell_mark} ПРОДАЖА</div>
    </div>
</div>"""
