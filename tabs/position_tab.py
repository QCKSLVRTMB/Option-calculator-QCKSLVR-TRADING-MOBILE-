# tabs/position_tab.py — Вкладка «Позиция»
# ВАЖНО: все импорты в самом начале файла

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, date
from plotly.subplots import make_subplots

import streamlit as st

from data_loaders import (
    fetch_bars,
    get_last_close_price,
    fetch_optionboard,
    fetch_all_series_for_asset,
    fetch_futures_contracts_list,
    fetch_futures_info_iss,
    fetch_ba_iss_info,
    resolve_underlying_secid,
)
from utils import (
    format_series_label,
    _side_internal,
    _side_from_qty,
    _new_position_id,
    _bs_price_np,
    _months_between,
    compute_payoff,
    find_breakevens,
    _get_engine_market,
    calc_commission,
)

_PLOTLY_STATIC_CONFIG = {
    "staticPlot": True,
    "displayModeBar": False,
    "displaylogo": False,
    "scrollZoom": False,
    "doubleClick": False,
    "showTips": False,
    "responsive": True,
}
_PLOTLY_HOVER_CONFIG = {
    "staticPlot": False,
    "displayModeBar": False,
    "displaylogo": False,
    "scrollZoom": False,
    "doubleClick": False,
    "showTips": False,
    "responsive": True,
}


def render_position_tab(comm_pct, comm_min):
    """Главная функция вкладки «Позиция»."""
    # Берём текущий актив из session_state (устанавливается в app.py)
    _asset_now = st.session_state.get("global_ticker", "Si")
    _atype_now = st.session_state.get("global_category", "Фьючерс")

    if "positions" not in st.session_state:
        st.session_state.positions = []

    # Комиссия для опционов
    def _calc_comm(premium, instr_type="Опцион"):
        return calc_commission(premium, pct=comm_pct, min_comm=comm_min)

    def _get_board_price(_strike, _opt_type, _side, _c_map, _p_map):
        if _strike is None:
            return 0.0
        src = _c_map if _opt_type == "Call" else _p_map
        row = src.get(_strike, {})
        if not row:
            return 0.0
        v = row.get("offer") if _side == "Buy" else row.get("bid")
        if v is None or v <= 0:
            v = row.get("theorprice")
        if v is None or v <= 0:
            v = row.get("last")
        try:
            return float(v) if v and v > 0 else 0.0
        except Exception:
            return 0.0

    # ─────────────────────────────────────────────────────────────
    # БЛОК: ДОБАВИТЬ ПОЗИЦИЮ
    # ─────────────────────────────────────────────────────────────
    with st.container(border=True):
        st.markdown("**➕ Добавить позицию**")
        _series_now = st.session_state.get("board_series_code", "")
        _expiry_now = st.session_state.get("board_expiry", "")

        if not (_asset_now and _atype_now and _series_now):
            st.warning("Сначала выберите актив и серию на вкладке «Доска».")
        else:
            _all_series = fetch_all_series_for_asset(
                _asset_now, _atype_now
            ) or st.session_state.get("board_series_list", [])
            _series_labels = [
                format_series_label(s["expiry"]) for s in _all_series
            ]
            _series_by_label = {
                lab: s for lab, s in zip(_series_labels, _all_series)
            }
            _default_series_idx = 0
            for _i, _s in enumerate(_all_series):
                if _s.get("code") == _series_now:
                    _default_series_idx = _i
                    break
            try:
                board = fetch_optionboard(
                    _asset_now, _atype_now, _series_now
                )
            except Exception as e:
                st.error(f"Не удалось загрузить доску: {e}")
                board = None

            if board:
                calls = board.get("call") or []
                puts = board.get("put") or []
                central = board.get("central_strike")
                c_map = {
                    c["strike"]: c
                    for c in calls
                    if c.get("strike") is not None
                }
                p_map = {
                    p["strike"]: p
                    for p in puts
                    if p.get("strike") is not None
                }
                all_strikes = sorted(
                    set(c_map.keys()) | set(p_map.keys())
                )

                with st.form("add_position_form", clear_on_submit=False):
                    _f1c1, _f1c2 = st.columns(2)
                    with _f1c1:
                        opt_type = st.selectbox(
                            "Опцион", ["Call", "Put"],
                            key="form_opt_type",
                        )
                    with _f1c2:
                        side_ui = st.selectbox(
                            "Направление",
                            ["Покупка", "Продажа"],
                            key="form_side",
                        )
                        side = (
                            "Buy" if side_ui == "Покупка" else "Sell"
                        )

                    _f2c1, _f2c2 = st.columns(2)
                    with _f2c1:
                        default_idx = 0
                        if central is not None and all_strikes:
                            try:
                                default_idx = all_strikes.index(
                                    min(
                                        all_strikes,
                                        key=lambda s: abs(
                                            float(s) - float(central)
                                        ),
                                    )
                                )
                            except ValueError:
                                default_idx = 0
                        chosen_strike = st.selectbox(
                            "Страйк",
                            all_strikes,
                            index=default_idx,
                            key="form_strike",
                        )
                    with _f2c2:
                        qty_input = st.number_input(
                            "Кол-во",
                            min_value=1, value=1, step=1,
                            key="form_qty",
                        )

                    ref_opt = (
                        c_map.get(chosen_strike, {})
                        if opt_type == "Call"
                        else p_map.get(chosen_strike, {})
                    )
                    _auto_price = _get_board_price(
                        chosen_strike, opt_type, side, c_map, p_map
                    )
                    _f4c1, _f4c2 = st.columns(2)
                    with _f4c1:
                        price_input = st.number_input(
                            "Цена, ₽ (0 = авто)",
                            min_value=0.0, value=0.0,
                            step=0.01, format="%.4f",
                            key="form_price",
                        )
                    with _f4c2:
                        st.text_input(
                            "Тикер",
                            value=ref_opt.get("secid", "—"),
                            disabled=True,
                            key="form_ticker_disp",
                        )

                    use_auto_price = True
                    if (
                        chosen_strike is not None
                        and _auto_price > 0
                    ):
                        _sign = "+" if side == "Buy" else "-"
                        _letter = (
                            "C" if opt_type == "Call" else "P"
                        )
                        _k_str = (
                            str(int(chosen_strike))
                            if float(chosen_strike).is_integer()
                            else f"{chosen_strike:.2f}"
                        )
                        _label = (
                            f"{_sign}{_letter}{_k_str} "
                            f"{_auto_price:.4f}".replace(".", ",")
                        )
                        st.markdown(
                            f"<div style='background:#E3E9FE;"
                            f"border-radius:8px;padding:5px 9px;"
                            f"font-size:.75rem;color:#1E3A8A;"
                            f"margin:4px 0;font-family:var(--mono);'>"
                            f"Цена из доски: <b>{_label} ₽</b> "
                            f"({'покупка' if side=='Buy' else 'продажа'})"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                        use_auto_price = st.checkbox(
                            "🎯 Авто-цена",
                            value=True,
                            key="form_use_auto_price",
                        )

                    submitted = st.form_submit_button(
                        "➕ Добавить",
                        type="primary",
                        use_container_width=True,
                    )
                    if submitted:
                        if chosen_strike is None:
                            st.error("Укажите страйк.")
                        else:
                            final_pos_price = None
                            _src_label = ""
                            if (
                                use_auto_price
                                and _auto_price > 0
                            ):
                                final_pos_price = float(_auto_price)
                                _src_label = " (из доски)"
                            if (
                                final_pos_price is None
                                and price_input > 0
                            ):
                                final_pos_price = float(price_input)
                                _src_label = " (ручная)"
                            if (
                                final_pos_price is None
                                or final_pos_price <= 0
                            ):
                                st.error("Укажите цену > 0.")
                            else:
                                signed_qty = (
                                    int(qty_input)
                                    if side == "Buy"
                                    else -int(qty_input)
                                )
                                st.session_state.positions.append({
                                    "_id": _new_position_id(),
                                    "Тип инструмента": "Опцион",
                                    "Опцион": opt_type,
                                    "Направление": side,
                                    "Страйк": chosen_strike,
                                    "Эксп.": _expiry_now,
                                    "Тикер": ref_opt.get("secid", "—"),
                                    "Кол-во": signed_qty,
                                    "Цена": float(final_pos_price),
                                    "Теор.цена": float(
                                        ref_opt.get("theorprice") or 0
                                    ),
                                    "Дельта": ref_opt.get("delta"),
                                    "Гамма": ref_opt.get("gamma"),
                                    "Вега": ref_opt.get("vega"),
                                    "Тета": ref_opt.get("theta"),
                                    "Ро": ref_opt.get("rho"),
                                    "visible": True,
                                    "_vol": float(
                                        ref_opt.get("volatility") or 20.0
                                    ),
                                    "_r": 0.0,
                                    "_q": 0.0,
                                    "_series_code": _series_now,
                                    "_asset": _asset_now,
                                    "_atype": _atype_now,
                                })
                                st.success(
                                    f"✓ {side_ui} {opt_type} "
                                    f"{chosen_strike} × {qty_input} "
                                    f"по {final_pos_price:.4f}₽"
                                    f"{_src_label}"
                                )
                                st.rerun()

    # ─────────────────────────────────────────────────────────────
    # БЛОК: ТЕКУЩИЕ ПОЗИЦИИ
    # ─────────────────────────────────────────────────────────────
    st.markdown("**📋 Текущие позиции**")
    if not st.session_state.positions:
        st.caption("Портфель пуст.")
    else:
        _pos_rows = []
        for _idx, p in enumerate(st.session_state.positions):
            _q = int(p.get("Кол-во", 0))
            _pr = float(p.get("Цена", 0))
            _th = float(p.get("Теор.цена", 0))
            _instr = p.get("Тип инструмента", "Опцион")
            _isBA = (
                _instr == "БА" or p.get("Опцион") == "БА"
            )
            if _isBA:
                _c = 0.0
                _pl = (_th - _pr) * _q
            else:
                _c = _calc_comm(_pr)
                _pl = (_th - _pr - _c) * _q
            _exp_disp = p.get("Эксп.", "—")
            try:
                _exp_disp = datetime.strptime(
                    _exp_disp, "%Y-%m-%d"
                ).strftime("%d.%m.%y")
            except Exception:
                pass
            _pos_rows.append({
                "_id": p.get("_id", f"legacy_{_idx}"),
                "_idx": _idx,
                "☑": False,
                "👁": (
                    "👁" if p.get("visible", True) else "🚫"
                ),
                "О": p.get("Опцион", "—"),
                "K": p.get("Страйк"),
                "Эксп.": _exp_disp,
                "Тикер": p.get("Тикер", "—"),
                "Кол-во": _q,
                "Цена": round(_pr, 4),
                "Теор": round(_th, 4),
                "P&L": round(_pl, 2),
                "Δ": p.get("Дельта"),
                "Γ": p.get("Гамма"),
                "ν": p.get("Вега"),
                "Θ": p.get("Тета"),
                "ρ": p.get("Ро"),
                "Ком.": round(_c, 4),
            })
        _df_pos = pd.DataFrame(_pos_rows)
        _edited = st.data_editor(
            _df_pos.drop(columns=["_id", "_idx"]),
            key="pos_data_editor",
            use_container_width=True,
            hide_index=True,
            height=min(120 + 32 * len(_df_pos), 380),
            num_rows="fixed",
            column_config={
                "☑": st.column_config.CheckboxColumn(
                    "☑", width="small"
                ),
                "👁": st.column_config.TextColumn(
                    "👁", width="small"
                ),
                "О": st.column_config.TextColumn(
                    "О", width="small"
                ),
                "K": st.column_config.NumberColumn(
                    "K", width="small", format="%.0f"
                ),
                "Эксп.": st.column_config.TextColumn(
                    "Эксп.", width="small"
                ),
                "Тикер": st.column_config.TextColumn(
                    "Тикер", width="small"
                ),
                "Кол-во": st.column_config.NumberColumn(
                    "Кол-во", width="small",
                    step=1, format="%d",
                ),
                "Цена": st.column_config.NumberColumn(
                    "Цена", width="small",
                    step=0.01, format="%.4f",
                ),
                "Теор": st.column_config.NumberColumn(
                    "Теор", width="small", format="%.2f"
                ),
                "P&L": st.column_config.NumberColumn(
                    "P&L", width="small", format="%+.2f"
                ),
                "Δ": st.column_config.NumberColumn(
                    "Δ", width="small", format="%.2f"
                ),
                "Γ": st.column_config.NumberColumn(
                    "Γ", width="small", format="%.2f"
                ),
                "ν": st.column_config.NumberColumn(
                    "ν", width="small", format="%.2f"
                ),
                "Θ": st.column_config.NumberColumn(
                    "Θ", width="small", format="%.2f"
                ),
                "ρ": st.column_config.NumberColumn(
                    "ρ", width="small", format="%.2f"
                ),
                "Ком.": st.column_config.NumberColumn(
                    "Ком.", width="small", format="%.4f"
                ),
            },
            disabled=[
                "О", "K", "Эксп.", "Тикер",
                "Теор", "P&L", "Δ", "Γ", "ν", "Θ", "ρ",
                "Ком.", "👁",
            ],
        )
        _apply_changes = False
        if _edited is not None and len(_edited) == len(_pos_rows):
            _to_remove = []
            for _i, _row in _edited.iterrows():
                _orig = _pos_rows[_i]
                if (
                    _orig["Кол-во"] != _row["Кол-во"]
                    or _orig["Цена"] != _row["Цена"]
                ):
                    st.session_state.positions[_orig["_idx"]][
                        "Кол-во"
                    ] = int(_row["Кол-во"])
                    st.session_state.positions[_orig["_idx"]][
                        "Цена"
                    ] = float(_row["Цена"])
                    _apply_changes = True
                if bool(_row["☑"]):
                    _to_remove.append(_orig["_idx"])
                    _apply_changes = True
            if _to_remove:
                for _rm in sorted(_to_remove, reverse=True):
                    st.session_state.positions.pop(_rm)
            if _apply_changes:
                st.rerun()

        _btn_r1, _btn_r2 = st.columns(2)
        with _btn_r1:
            if st.button(
                "🔄 Обновить из доски",
                use_container_width=True,
                key="positions_refresh_btn",
            ):
                for _p in st.session_state.positions:
                    _instr_p = _p.get(
                        "Тип инструмента", "Опцион"
                    )
                    if _instr_p != "Опцион":
                        continue
                    _asset_p = (
                        _p.get("_asset") or _asset_now
                    )
                    _atype_p = (
                        _p.get("_atype") or _atype_now
                    )
                    _scode_p = (
                        _p.get("_series_code") or _series_now
                    )
                    if not (
                        _asset_p and _atype_p and _scode_p
                    ):
                        continue
                    try:
                        _board_p = fetch_optionboard(
                            _asset_p, _atype_p, _scode_p
                        )
                    except Exception:
                        continue
                    _side_p = (
                        "call"
                        if _p.get("Опцион") == "Call"
                        else "put"
                    )
                    _src_p = _board_p.get(_side_p) or []
                    _row_p = next(
                        (
                            x
                            for x in _src_p
                            if x.get("strike")
                            == _p.get("Страйк")
                        ),
                        None,
                    )
                    if _row_p is None:
                        continue
                    _p["Теор.цена"] = float(
                        _row_p.get("theorprice") or 0
                    )
                    _p["Дельта"] = _row_p.get("delta")
                    _p["Гамма"] = _row_p.get("gamma")
                    _p["Вега"] = _row_p.get("vega")
                    _p["Тета"] = _row_p.get("theta")
                    _p["Ро"] = _row_p.get("rho")
                    _p["_vol"] = float(
                        _row_p.get("volatility") or 20.0
                    )
                st.success("✅ Обновлено.")
                st.rerun()
        with _btn_r2:
            if st.button(
                "🗑 Очистить всё",
                use_container_width=True,
                key="positions_clear_all",
            ):
                st.session_state.positions = []
                st.rerun()

        _tot_pnl = _tot_delta = _tot_gamma = 0.0
        _tot_vega = _tot_theta = 0.0
        for p in st.session_state.positions:
            _q = int(p.get("Кол-во", 0))
            _pr = float(p.get("Цена", 0))
            _th = float(p.get("Теор.цена", 0))
            _c = _calc_comm(_pr)
            _tot_pnl += (_th - _pr - _c) * _q
            _tot_delta += (p.get("Дельта") or 0) * _q
            _tot_gamma += (p.get("Гамма") or 0) * _q
            _tot_vega += (p.get("Вега") or 0) * _q
            _tot_theta += (p.get("Тета") or 0) * _q
        _pnl_color = (
            "#00a651" if _tot_pnl > 0
            else ("#d32f2f" if _tot_pnl < 0 else "#333")
        )
        st.markdown(
            f"<div style='background:#f9fbfd;border-radius:8px;"
            f"padding:6px 8px;font-size:.78rem;"
            f"display:flex;gap:8px;flex-wrap:wrap;"
            f"justify-content:space-around;'>"
            f"<span>P&L: <b style='color:{_pnl_color};'>"
            f"{_tot_pnl:+,.2f}₽</b></span>"
            f"<span>Δ: <b>{_tot_delta:+.2f}</b></span>"
            f"<span>Γ: <b>{_tot_gamma:+.3f}</b></span>"
            f"<span>ν: <b>{_tot_vega:+.2f}</b></span>"
            f"<span>Θ: <b>{_tot_theta:+.2f}</b></span></div>",
            unsafe_allow_html=True,
        )

    # ─────────────────────────────────────────────────────────────
    # БЛОК: ПРОФИЛЬ ПОЗИЦИИ
    # ─────────────────────────────────────────────────────────────
    st.markdown("**📈 Профиль позиции**")
    payoff_positions = [
        p for p in st.session_state.positions
        if p.get("visible", True)
    ]
    if not payoff_positions:
        st.caption("Нет видимых позиций.")
    else:
        _all_exp = []
        for p in payoff_positions:
            _e = p.get("Эксп.", "—")
            if _e and _e != "—":
                try:
                    _all_exp.append(
                        datetime.strptime(_e, "%Y-%m-%d").date()
                    )
                except Exception:
                    pass
        _anchor_date = max(_all_exp) if _all_exp else None
        _anchor_str = (
            _anchor_date.strftime("%Y-%m-%d")
            if _anchor_date else None
        )
        F_current = st.session_state.get(
            "_current_market_price"
        )
        all_pos_strikes = sorted(
            {
                float(p["Страйк"])
                for p in payoff_positions
                if p.get("Страйк") is not None
            }
        )
        if not all_pos_strikes:
            _ba_prices = [
                float(p["Цена"])
                for p in payoff_positions
                if p.get("Опцион") == "БА"
            ]
            if _ba_prices:
                all_pos_strikes = _ba_prices
        if not all_pos_strikes:
            st.caption("Нет данных.")
        else:
            _range_pts = list(all_pos_strikes)
            if F_current:
                _range_pts.append(F_current)
            s_min = min(_range_pts) * 0.85
            s_max = max(_range_pts) * 1.15
            S_arr = np.linspace(s_min, s_max, 400)

            def _calc_comm_pos(premium, instr_type="Опцион"):
                return calc_commission(
                    premium, pct=comm_pct, min_comm=comm_min
                )

            pnl_arr = compute_payoff(
                payoff_positions,
                S_arr,
                comm_func=lambda pr: _calc_comm_pos(pr),
                anchor_expiry=_anchor_str,
            )
            be_points = find_breakevens(
                payoff_positions,
                s_min, s_max,
                comm_func=lambda pr: _calc_comm_pos(pr),
                anchor_expiry=_anchor_str,
            )
            fig_pf = go.Figure()
            fig_pf.add_trace(
                go.Scatter(
                    x=S_arr,
                    y=np.where(pnl_arr >= 0, pnl_arr, 0),
                    fill="tozeroy",
                    fillcolor="rgba(14,159,110,0.20)",
                    line=dict(width=0),
                    mode="lines",
                    name="Прибыль",
                    hoverinfo="skip",
                )
            )
            fig_pf.add_trace(
                go.Scatter(
                    x=S_arr,
                    y=np.where(pnl_arr <= 0, pnl_arr, 0),
                    fill="tozeroy",
                    fillcolor="rgba(224,36,36,0.20)",
                    line=dict(width=0),
                    mode="lines",
                    name="Убыток",
                    hoverinfo="skip",
                )
            )
            fig_pf.add_trace(
                go.Scatter(
                    x=S_arr,
                    y=pnl_arr,
                    mode="lines",
                    line=dict(color="#1D4ED8", width=2.5),
                    name="Экспирация",
                    hovertemplate=(
                        "БА: %{x:.2f} ₽<br>"
                        "P&L: %{y:+,.2f} ₽<extra></extra>"
                    ),
                )
            )
            fig_pf.add_hline(
                y=0, line_dash="dot",
                line_color="#5A6577", line_width=1,
            )
            for _k in all_pos_strikes:
                fig_pf.add_vline(
                    x=_k, line_dash="dash",
                    line_color="#9c00ff",
                    line_width=1, opacity=0.4,
                )
            if F_current:
                fig_pf.add_vline(
                    x=F_current, line_dash="dot",
                    line_color="#1D4ED8", line_width=1.8,
                )
            for be in be_points:
                fig_pf.add_vline(
                    x=be, line_dash="dot",
                    line_color="#0E9F6E",
                    line_width=1.2, opacity=0.7,
                )
            fig_pf.update_layout(
                title=dict(
                    text="Профиль позиции",
                    font=dict(size=11),
                ),
                xaxis_title="Цена БА, ₽",
                yaxis_title="P&L, ₽",
                height=340,
                margin=dict(l=6, r=6, t=28, b=12),
                xaxis=dict(
                    tickformat=".0f", fixedrange=True,
                    showspikes=True, spikemode="across",
                    spikesnap="cursor",
                    spikecolor="#1D4ED8",
                    spikethickness=2,
                    spikedash="solid",
                ),
                yaxis=dict(
                    tickformat=".2f", fixedrange=True,
                    showspikes=True, spikemode="across",
                    spikesnap="cursor",
                    spikecolor="#888888",
                    spikethickness=1,
                    spikedash="dot",
                ),
                legend=dict(
                    orientation="h", yanchor="bottom",
                    y=1.02, xanchor="left", x=0,
                    font=dict(size=9),
                ),
                hovermode="x unified",
                dragmode=False,
            )
            st.plotly_chart(
                fig_pf, use_container_width=True,
                config=_PLOTLY_HOVER_CONFIG,
            )
            _m1, _m2, _m3 = st.columns(3)
            with _m1:
                st.metric(
                    "Макс +",
                    f"{float(np.max(pnl_arr)):+,.0f} ₽",
                )
            with _m2:
                st.metric(
                    "Макс −",
                    f"{float(np.min(pnl_arr)):+,.0f} ₽",
                )
            with _m3:
                st.metric("ТБ", f"{len(be_points)} шт.")

    # ─────────────────────────────────────────────────────────────
    # БЛОК: БИРЖЕВЫЕ ГРАФИКИ D1/H1
    # ─────────────────────────────────────────────────────────────
    st.markdown("**📊 Биржевые графики**")
    if not _asset_now:
        st.caption("Выберите актив выше.")
        return
    try:
        _eng, _mkt = _get_engine_market(_atype_now)
        _secid_ch = (
            resolve_underlying_secid(_asset_now, _atype_now)
            or _asset_now
        )
        _df_d1 = fetch_bars(
            _secid_ch, interval=24, days=180,
            engine=_eng, market=_mkt,
        )
        _df_h1 = fetch_bars(
            _secid_ch, interval=60, days=25,
            engine=_eng, market=_mkt,
        )
        _current_price_ch = st.session_state.get(
            "_current_market_price"
        )
        for _df, _title, _key in (
            (_df_d1, f"D1 — {_asset_now}", "chart_d1_tab"),
            (_df_h1, f"H1 — {_asset_now}", "chart_h1_tab"),
        ):
            if _df is None or _df.empty:
                continue
            _render_chart(
                _df, _title, _key,
                [], 0.0, 0.0, _current_price_ch,
            )
    except Exception as e:
        st.warning(f"Не удалось построить графики: {e}")


def _render_chart(
    df, title, key, strikes,
    buy_level, sell_level, current_price,
):
    """Рисует свечной график + объём."""
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.75, 0.25],
        specs=[
            [{"secondary_y": True}],
            [{"secondary_y": False}],
        ],
    )
    fig.add_trace(
        go.Ohlc(
            x=df["begin"],
            open=df["open"], high=df["high"],
            low=df["low"], close=df["close"],
            increasing_line_color="black",
            decreasing_line_color="black",
            name="Цена", showlegend=False,
        ),
        row=1, col=1, secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=df["begin"], y=df["volume"],
            marker_color="black",
            name="Объём", showlegend=False,
        ),
        row=2, col=1,
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=11)),
        height=320,
        margin=dict(l=6, r=6, t=28, b=12),
        plot_bgcolor="white",
        paper_bgcolor="white",
        hovermode=False,
        showlegend=False,
    )
    _x_min = df["begin"].min()
    _x_max = df["begin"].max()
    if pd.notna(_x_min) and pd.notna(_x_max):
        _step = (
            df["begin"].diff().dropna().median()
            if len(df) >= 2 else pd.Timedelta(days=1)
        )
        if pd.isna(_step) or _step <= pd.Timedelta(0):
            _step = pd.Timedelta(days=1)
        _x_ext = _x_max + _step * 15
        fig.update_xaxes(
            type="date", range=[_x_min, _x_ext],
            showgrid=True,
            gridcolor="rgba(0,0,0,0.05)",
            rangeslider_visible=False,
            row=1, col=1,
            showspikes=False, fixedrange=True,
        )
        fig.update_xaxes(
            type="date", range=[_x_min, _x_ext],
            showgrid=True,
            gridcolor="rgba(0,0,0,0.05)",
            row=2, col=1,
            showspikes=False, fixedrange=True,
        )
    if current_price:
        fig.add_hline(
            y=current_price,
            line=dict(color="#1D4ED8", width=2, dash="dash"),
            row=1, col=1,
        )
    st.plotly_chart(
        fig, use_container_width=True, key=key,
        config=_PLOTLY_STATIC_CONFIG,
    )
