# tabs/position_tab.py — Вкладка «Позиция»

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, date
from plotly.subplots import make_subplots

import streamlit as st

from data_loaders import (fetch_bars, get_last_close_price, fetch_optionboard,
                          fetch_all_series_for_asset, fetch_futures_contracts_list,
                          fetch_futures_info_iss, fetch_ba_iss_info,
                          resolve_underlying_secid)
from utils import (format_series_label, _side_internal, _side_from_qty,
                   _new_position_id, _bs_price_np, _months_between,
                   compute_payoff, find_breakevens, _get_engine_market,
                   calc_commission)

_PLOTLY_STATIC_CONFIG = {
    'staticPlot': True, 'displayModeBar': False, 'displaylogo': False,
    'scrollZoom': False, 'doubleClick': False, 'showTips': False, 'responsive': True,
}
_PLOTLY_HOVER_CONFIG = {
    'staticPlot': False, 'displayModeBar': False, 'displaylogo': False,
    'scrollZoom': False, 'doubleClick': False, 'showTips': False, 'responsive': True,
}


def render_position_tab(comm_pct, comm_min):
    # Используем глобальные значения
    _asset_now = st.session_state.get("global_ticker", "Si")
    _atype_now = st.session_state.get("global_category", "Фьючерс")

    if "positions" not in st.session_state:
        st.session_state.positions = []

    def _calc_comm(premium, side="Buy"):
        return calc_commission(premium, min_comm_options=comm_min,
                               comm_options_pct=comm_pct)

    def _get_board_price(_strike, _opt_type, _side, _c_map, _p_map):
        if _strike is None:
            return 0.0
        src = _c_map if _opt_type == "Call" else _p_map
        row = src.get(_strike, {})
        if not row:
            return 0.0
        v = row.get('offer') if _side == "Buy" else row.get('bid')
        if v is None or v <= 0:
            v = row.get('theorprice')
        if v is None or v <= 0:
            v = row.get('last')
        try:
            return float(v) if v and v > 0 else 0.0
        except Exception:
            return 0.0

    # ── Добавить позицию ──
    with st.container(border=True):
        st.markdown("**➕ Добавить позицию**")
        _series_now = st.session_state.get("board_series_code", "")
        _expiry_now = st.session_state.get("board_expiry", "")
        if not (_asset_now and _atype_now and _series_now):
            st.warning("Сначала выберите актив и серию на вкладке «Доска».")
        else:
            _all_series = fetch_all_series_for_asset(_asset_now, _atype_now) or st.session_state.get("board_series_list", [])
            _series_labels = [format_series_label(s["expiry"]) for s in _all_series]
            _series_by_label = {lab: s for lab, s in zip(_series_labels, _all_series)}
            _default_series_idx = 0
            for _i, _s in enumerate(_all_series):
                if _s.get("code") == _series_now:
                    _default_series_idx = _i
                    break
            try:
                board = fetch_optionboard(_asset_now, _atype_now, _series_now)
            except Exception as e:
                st.error(f"Не удалось загрузить доску: {e}")
                board = None
            if board:
                calls = board.get('call') or []
                puts = board.get('put') or []
                central = board.get('central_strike')
                c_map = {c['strike']: c for c in calls if c.get('strike') is not None}
                p_map = {p['strike']: p for p in puts if p.get('strike') is not None}
                all_strikes = sorted(set(c_map.keys()) | set(p_map.keys()))

                with st.form("add_position_form", clear_on_submit=False):
                    _f1c1, _f1c2 = st.columns(2)
                    with _f1c1:
                        _instr_options = ["Опцион"]
                        if _atype_now in ("Фьючерс", "Валюта", "Товар"):
                            _instr_options.append("Фьючерс")
                        elif _atype_now == "Акция":
                            _instr_options.append("Акция")
                        else:
                            _instr_options.append("Индекс")
                        instrument_type = st.selectbox("Тип", _instr_options, key="form_instrument_type")
                    with _f1c2:
                        if instrument_type == "Опцион":
                            opt_type = st.selectbox("Опцион", ["Call", "Put"], key="form_opt_type")
                        else:
                            opt_type = "—"
                            st.text_input("Опцион", value="—", disabled=True, key="form_opt_type_disabled")

                    _f2c1, _f2c2 = st.columns(2)
                    with _f2c1:
                        if instrument_type == "Опцион" and all_strikes:
                            default_idx = 0
                            if central is not None:
                                try:
                                    default_idx = all_strikes.index(min(all_strikes, key=lambda s: abs(float(s) - float(central))))
                                except ValueError:
                                    default_idx = 0
                            chosen_strike = st.selectbox("Страйк", all_strikes, index=default_idx, key="form_strike")
                        else:
                            chosen_strike = None
                            st.text_input("Страйк", value="—", disabled=True, key="form_strike_disabled")
                    with _f2c2:
                        if instrument_type == "Опцион":
                            chosen_series_label = st.selectbox("Дата исп.", _series_labels,
                                                               index=_default_series_idx, key="form_series")
                            expiry_now_form = _series_by_label[chosen_series_label]["expiry"]
                            chosen_series_code = _series_by_label[chosen_series_label]["code"]
                        else:
                            chosen_series_code = None
                            if instrument_type == "Фьючерс":
                                _contracts = fetch_futures_contracts_list(_asset_now)
                                if _contracts:
                                    _contract_labels = [f"{c['expiration']} — {c['secid']}" for c in _contracts]
                                    _chosen = st.selectbox("Дата исп.", _contract_labels, index=0, key="form_futures_contract")
                                    _chosen_contract = _contracts[_contract_labels.index(_chosen)]
                                    expiry_now_form = _chosen_contract["expiration"]
                                    _futures_secid_form = _chosen_contract["secid"]
                                else:
                                    expiry_now_form = _expiry_now
                                    _futures_secid_form = _asset_now
                                    st.text_input("Дата исп.", value=_expiry_now, disabled=True, key="form_fut_exp_disp")
                            else:
                                expiry_now_form = "—"
                                _futures_secid_form = None
                                st.text_input("Дата исп.", value="—", disabled=True, key="form_no_exp_disp")

                    _f3c1, _f3c2 = st.columns(2)
                    with _f3c1:
                        side_ui = st.selectbox("Направление", ["Покупка", "Продажа"], key="form_side")
                        side = _side_internal(side_ui)
                    with _f3c2:
                        qty_input = st.number_input("Кол-во", min_value=1, value=1, step=1, key="form_qty")

                    _f4c1, _f4c2 = st.columns(2)
                    with _f4c1:
                        ref_opt = (c_map.get(chosen_strike, {}) if opt_type == "Call"
                                   else p_map.get(chosen_strike, {})) if chosen_strike is not None else {}
                        _auto_price = 0.0
                        if instrument_type == "Опцион" and chosen_strike is not None:
                            _auto_price = _get_board_price(chosen_strike, opt_type, side, c_map, p_map)
                        price_input = st.number_input("Цена, ₽", min_value=0.0, value=0.0, step=0.01,
                                                      format="%.4f", key="form_price", help="0 = авто")
                    with _f4c2:
                        if instrument_type == "Опцион" and chosen_strike is not None:
                            ticker_val = ref_opt.get('secid', '—')
                        elif instrument_type == "Фьючерс" and _futures_secid_form:
                            ticker_val = _futures_secid_form
                        else:
                            ticker_val = resolve_underlying_secid(_asset_now, _atype_now) or '—'
                        st.text_input("Тикер", value=ticker_val, disabled=True, key="form_ticker_disp")

                    use_auto_price = True
                    if instrument_type == "Опцион" and chosen_strike is not None and _auto_price > 0:
                        st.markdown(
                            f"<div style="background:#E3E9FE;border-radius:8px;padding:5px 9px;"
                            f"font-size:.75rem;color:#1E3A8A;margin:4px 0;font-family:var(--mono);">"
                            f"Цена из доски: <b>{_auto_price:.4f} ₽</b> ({'покупка' if side=='Buy' else 'продажа'})</div>",
                            unsafe_allow_html=True)
                        use_auto_price = st.checkbox("🎯 Авто-цена", value=True, key="form_use_auto_price")

                    submitted = st.form_submit_button("➕ Добавить", type="primary", use_container_width=True)
                    if submitted:
                        if instrument_type == "Фьючерс":
                            _und_secid = _futures_secid_form or _asset_now
                            _fut_info = fetch_futures_info_iss(_und_secid) or {}
                            _last_price = _fut_info.get("last")
                            _fut_exp = _fut_info.get("expiration") or expiry_now_form
                            final_price = float(price_input) if price_input > 0 else (float(_last_price) if _last_price else 0.0)
                            if final_price > 0:
                                signed_qty = int(qty_input) if side == "Buy" else -int(qty_input)
                                _pos = {"_id": _new_position_id(), "Тип инструмента": "Фьючерс",
                                        "Опцион": "БА", "Направление": side, "Страйк": None,
                                        "Эксп.": _fut_exp, "Тикер": _und_secid, "Кол-во": signed_qty,
                                        "Цена": float(final_price),
                                        "Теор.цена": float(_last_price) if _last_price else float(final_price),
                                        "Дельта": None, "Гамма": None, "Вега": None, "Тета": None,
                                        "Ро": None, "visible": True}
                                st.session_state.positions.append(_pos)
                                st.rerun()
                            else:
                                st.error("Не удалось определить цену фьючерса.")
                        elif instrument_type in ("Акция", "Индекс"):
                            _und_secid = resolve_underlying_secid(_asset_now, _atype_now)
                            _ba_info = fetch_ba_iss_info(_und_secid, _atype_now) or {}
                            _last_price = _ba_info.get("last")
                            final_price = float(price_input) if price_input > 0 else (float(_last_price) if _last_price else 0.0)
                            if final_price > 0:
                                signed_qty = int(qty_input) if side == "Buy" else -int(qty_input)
                                _pos = {"_id": _new_position_id(), "Тип инструмента": instrument_type,
                                        "Опцион": "БА", "Направление": side, "Страйк": None,
                                        "Эксп.": "—", "Тикер": _und_secid or '—', "Кол-во": signed_qty,
                                        "Цена": float(final_price),
                                        "Теор.цена": float(_last_price) if _last_price else float(final_price),
                                        "Дельта": None, "Гамма": None, "Вега": None, "Тета": None,
                                        "Ро": None, "visible": True}
                                st.session_state.positions.append(_pos)
                                st.rerun()
                            else:
                                st.error("Не удалось определить цену БА.")
                        else:
                            if chosen_strike is None:
                                st.error("Укажите страйк.")
                            else:
                                _sel_series_code = chosen_series_code or _series_now
                                if _sel_series_code != _series_now:
                                    try:
                                        _board_sel = fetch_optionboard(_asset_now, _atype_now, _sel_series_code)
                                        _c_map_sel = {c['strike']: c for c in (_board_sel.get('call') or []) if c.get('strike') is not None}
                                        _p_map_sel = {p['strike']: p for p in (_board_sel.get('put') or []) if p.get('strike') is not None}
                                    except Exception:
                                        _c_map_sel, _p_map_sel = c_map, p_map
                                else:
                                    _c_map_sel, _p_map_sel = c_map, p_map
                                ref = _c_map_sel.get(chosen_strike, {}) if opt_type == "Call" else _p_map_sel.get(chosen_strike, {})
                                final_pos_price = None
                                _src_label = ""
                                if use_auto_price:
                                    _auto_p_sel = _get_board_price(chosen_strike, opt_type, side, _c_map_sel, _p_map_sel)
                                    if _auto_p_sel > 0:
                                        final_pos_price = float(_auto_p_sel)
                                        _src_label = " (из доски)"
                                if final_pos_price is None and price_input > 0:
                                    final_pos_price = float(price_input)
                                    _src_label = " (ручная)"
                                if final_pos_price is None or final_pos_price <= 0:
                                    st.error("Укажите цену > 0.")
                                else:
                                    signed_qty = int(qty_input) if side == "Buy" else -int(qty_input)
                                    st.session_state.positions.append({
                                        "_id": _new_position_id(), "Тип инструмента": "Опцион",
                                        "Опцион": opt_type, "Направление": side, "Страйк": chosen_strike,
                                        "Эксп.": expiry_now_form, "Тикер": ref.get('secid', '—'),
                                        "Кол-во": signed_qty, "Цена": float(final_pos_price),
                                        "Теор.цена": float(ref.get('theorprice') or 0),
                                        "Дельта": ref.get('delta'), "Гамма": ref.get('gamma'),
                                        "Вега": ref.get('vega'), "Тета": ref.get('theta'),
                                        "Ро": ref.get('rho'), "visible": True,
                                        "_vol": float(ref.get('volatility') or 20.0),
                                        "_r": float(st.session_state.get("_calc_riskfree", 0.0) or 0.0),
                                        "_q": float(st.session_state.get("_calc_dividend", 0.0) or 0.0),
                                        "_series_code": _sel_series_code, "_asset": _asset_now, "_atype": _atype_now,
                                    })
                                    st.success(f"✓ {side_ui} {opt_type} {chosen_strike} × {qty_input} по {final_pos_price:.4f}₽{_src_label}")
                                    st.rerun()

    # ── Текущие позиции ──
    st.markdown("**📋 Текущие позиции**")
    if not st.session_state.positions:
        st.caption("Портфель пуст.")
    else:
        def _calc_comm(premium, instr_type="Опцион"):
            return calc_commission(premium, min_comm_options=comm_min,
                                   comm_options_pct=comm_pct)

        _pos_rows = []
        for _idx, p in enumerate(st.session_state.positions):
            _q = int(p.get("Кол-во", 0))
            _pr = float(p.get("Цена", 0))
            _th = float(p.get("Теор.цена", 0))
            _instr = p.get("Тип инструмента", "Опцион")
            _side = "Buy" if _q > 0 else "Sell"
            _isBA = (_instr == "БА" or p.get("Опцион") == "БА")
            if _isBA:
                _c = 0.0
                _pl = (_th - _pr) * _q
            else:
                _c = _calc_comm(_pr, _instr)
                _pl = (_th - _pr - _c) * _q
            _exp_disp = p.get("Эксп.", "—")
            try:
                _exp_disp = datetime.strptime(_exp_disp, "%Y-%m-%d").strftime("%d.%m.%y")
            except Exception:
                pass
            _pos_rows.append({
                "_id": p.get("_id", f"legacy_{_idx}"), "_idx": _idx, "☑": False,
                "👁": "👁" if p.get("visible", True) else "🚫",
                "Тип": "Опц" if _instr == "Опцион" else ("Фьюч" if _instr == "Фьючерс" else _instr[:4]),
                "О": p.get("Опцион", "—"), "K": p.get("Страйк"), "Эксп.": _exp_disp,
                "Тикер": p.get("Тикер", "—"), "Кол-во": _q, "Цена": round(_pr, 4),
                "Теор": round(_th, 4), "P&L": round(_pl, 2),
                "Δ": p.get("Дельта"), "Γ": p.get("Гамма"), "ν": p.get("Вега"),
                "Θ": p.get("Тета"), "ρ": p.get("Ро"), "Ком.": round(_c, 4),
            })
        _df_pos = pd.DataFrame(_pos_rows)
        _edited = st.data_editor(
            _df_pos.drop(columns=["_id", "_idx"]), key="pos_data_editor",
            use_container_width=True, hide_index=True,
            height=min(120 + 32 * len(_df_pos), 380), num_rows="fixed",
            column_config={
                "☑": st.column_config.CheckboxColumn("☑", width="small"),
                "👁": st.column_config.TextColumn("👁", width="small"),
                "Тип": st.column_config.TextColumn("Тип", width="small"),
                "О": st.column_config.TextColumn("О", width="small"),
                "K": st.column_config.NumberColumn("K", width="small", format="%.0f"),
                "Эксп.": st.column_config.TextColumn("Эксп.", width="small"),
                "Тикер": st.column_config.TextColumn("Тикер", width="small"),
                "Кол-во": st.column_config.NumberColumn("Кол-во", width="small", step=1, format="%d"),
                "Цена": st.column_config.NumberColumn("Цена", width="small", step=0.01, format="%.4f"),
                "Теор": st.column_config.NumberColumn("Теор", width="small", format="%.2f"),
                "P&L": st.column_config.NumberColumn("P&L", width="small", format="%+.2f"),
                "Δ": st.column_config.NumberColumn("Δ", width="small", format="%.2f"),
                "Γ": st.column_config.NumberColumn("Γ", width="small", format="%.2f"),
                "ν": st.column_config.NumberColumn("ν", width="small", format="%.2f"),
                "Θ": st.column_config.NumberColumn("Θ", width="small", format="%.2f"),
                "ρ": st.column_config.NumberColumn("ρ", width="small", format="%.2f"),
                "Ком.": st.column_config.NumberColumn("Ком.", width="small", format="%.4f"),
            },
            disabled=["Тип", "О", "K", "Эксп.", "Тикер", "Теор", "P&L", "Δ", "Γ", "ν", "Θ", "ρ", "Ком.", "👁"])
        _apply_changes = False
        if _edited is not None and len(_edited) == len(_pos_rows):
            _to_remove = []
            for _i, _row in _edited.iterrows():
                _orig = _pos_rows[_i]
                if _orig["Кол-во"] != _row["Кол-во"] or _orig["Цена"] != _row["Цена"]:
                    st.session_state.positions[_orig["_idx"]]["Кол-во"] = int(_row["Кол-во"])
                    st.session_state.positions[_orig["_idx"]]["Цена"] = float(_row["Цена"])
                    st.session_state.positions[_orig["_idx"]]["Направление"] = _side_from_qty(int(_row["Кол-во"]))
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
            if st.button("🔄 Обновить из доски", use_container_width=True, key="positions_refresh_btn"):
                for _pi, _p in enumerate(st.session_state.positions):
                    _instr_p = _p.get("Тип инструмента", "Опцион")
                    if _instr_p != "Опцион":
                        continue
                    _asset_p = _p.get("_asset") or _asset_now
                    _atype_p = _p.get("_atype") or _atype_now
                    _scode_p = _p.get("_series_code") or _series_now
                    if not (_asset_p and _atype_p and _scode_p):
                        continue
                    try:
                        _board_p = fetch_optionboard(_asset_p, _atype_p, _scode_p)
                    except Exception:
                        continue
                    _side_p = "Call" if _p.get("Опцион") == "Call" else "Put"
                    _src_p = _board_p.get("call") if _side_p == "Call" else _board_p.get("put")
                    _row_p = next((x for x in (_src_p or []) if x.get("strike") == _p.get("Страйк")), None)
                    if _row_p is None:
                        continue
                    _p["Теор.цена"] = float(_row_p.get("theorprice") or 0)
                    _p["Дельта"] = _row_p.get("delta")
                    _p["Гамма"] = _row_p.get("gamma")
                    _p["Вега"] = _row_p.get("vega")
                    _p["Тета"] = _row_p.get("theta")
                    _p["Ро"] = _row_p.get("rho")
                    _p["_vol"] = float(_row_p.get("volatility") or 20.0)
                st.success("✅ Обновлено.")
                st.rerun()
        with _btn_r2:
            if st.button("🗑 Очистить всё", use_container_width=True, key="positions_clear_all"):
                st.session_state.positions = []
                st.rerun()

    # ── Риск спредов ──
    deposit = float(st.session_state.get("deposit_input", 100_000.0))
    risk_pct = float(st.session_state.get("risk_pct_input", 1.0))
    risk_amount = deposit * risk_pct / 100.0

    _net_risk = 0.0
    for p in st.session_state.positions:
        if p.get("Опцион") == "БА":
            continue
        _q = int(p.get("Кол-во", 0))
        _pr = float(p.get("Цена", 0))
        if _q > 0:
            _net_risk += (_pr + _calc_comm(_pr, "Buy")) * _q
        elif _q < 0:
            _net_risk -= (_pr - _calc_comm(_pr, "Sell")) * abs(_q)
    _net_risk = max(0.0, _net_risk)

    if _net_risk > risk_amount:
        st.error(f"⚠ Чистый риск {_net_risk:,.0f}₽ > лимит {risk_amount:,.0f}₽")
    else:
        st.success(f"✓ Чистый риск {_net_risk:,.0f}₽ / лимит {risk_amount:,.0f}₽ "
                   f"(продажи снижают риск за счёт полученной премии)")

    # ── Профиль позиции ──
    st.markdown("**📈 Профиль позиции**")
    payoff_positions = [p for p in st.session_state.positions if p.get("visible", True)]
    if not payoff_positions:
        st.caption("Нет видимых позиций.")
    else:
        _all_exp = []
        for p in payoff_positions:
            _e = p.get("Эксп.", "—")
            if _e and _e != "—":
                try:
                    _all_exp.append(datetime.strptime(_e, "%Y-%m-%d").date())
                except Exception:
                    pass
        _anchor_date = max(_all_exp) if _all_exp else None
        _anchor_str = _anchor_date.strftime("%Y-%m-%d") if _anchor_date else None
        F_current = st.session_state.get("_current_market_price")
        all_pos_strikes = sorted({float(p["Страйк"]) for p in payoff_positions if p.get("Страйк") is not None})
        if not all_pos_strikes:
            _ba_prices = [float(p["Цена"]) for p in payoff_positions if p.get("Опцион") == "БА"]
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
                return calc_commission(premium, min_comm_options=comm_min,
                                       comm_options_pct=comm_pct)

            pnl_arr = compute_payoff(payoff_positions, S_arr,
                                     comm_func=lambda pr, _i, s="Buy": _calc_comm_pos(pr),
                                     anchor_expiry=_anchor_str)
            be_points = find_breakevens(payoff_positions, s_min, s_max,
                                        comm_func=lambda pr, _i, s="Buy": _calc_comm_pos(pr),
                                        anchor_expiry=_anchor_str)
            fig_pf = go.Figure()
            fig_pf.add_trace(go.Scatter(x=S_arr, y=np.where(pnl_arr >= 0, pnl_arr, 0),
                                        fill='tozeroy', fillcolor='rgba(14,159,110,0.20)',
                                        line=dict(width=0), mode='lines', name='Прибыль', hoverinfo='skip'))
            fig_pf.add_trace(go.Scatter(x=S_arr, y=np.where(pnl_arr <= 0, pnl_arr, 0),
                                        fill='tozeroy', fillcolor='rgba(224,36,36,0.20)',
                                        line=dict(width=0), mode='lines', name='Убыток', hoverinfo='skip'))
            fig_pf.add_trace(go.Scatter(x=S_arr, y=pnl_arr, mode='lines',
                                        line=dict(color='#1D4ED8', width=2.5), name='Экспирация',
                                        hovertemplate='БА: %{x:.2f} ₽<br>P&L: %{y:+,.2f} ₽<extra></extra>'))
            fig_pf.add_hline(y=0, line_dash='dot', line_color='#5A6577', line_width=1)
            for _k in all_pos_strikes:
                fig_pf.add_vline(x=_k, line_dash='dash', line_color='#9c00ff', line_width=1, opacity=0.4)
            if F_current:
                fig_pf.add_vline(x=F_current, line_dash='dot', line_color='#1D4ED8', line_width=1.8)
            for be in be_points:
                fig_pf.add_vline(x=be, line_dash='dot', line_color='#0E9F6E', line_width=1.2, opacity=0.7)
            fig_pf.update_layout(
                title=dict(text="Профиль позиции", font=dict(size=11)),
                xaxis_title="Цена БА, ₽", yaxis_title="P&L, ₽", height=340,
                margin=dict(l=6, r=6, t=28, b=12),
                xaxis=dict(tickformat=".0f", fixedrange=True, showspikes=True, spikemode='across',
                           spikesnap='cursor', spikecolor='#1D4ED8', spikethickness=2, spikedash='solid'),
                yaxis=dict(tickformat=".2f", fixedrange=True, showspikes=True, spikemode='across',
                           spikesnap='cursor', spikecolor='#888888', spikethickness=1, spikedash='dot'),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=9)),
                hovermode='x unified', dragmode=False)
            st.plotly_chart(fig_pf, use_container_width=True, config=_PLOTLY_HOVER_CONFIG)
            _m1, _m2, _m3 = st.columns(3)
            with _m1:
                st.metric("Макс +", f"{float(np.max(pnl_arr)):+,.0f} ₽")
            with _m2:
                st.metric("Макс −", f"{float(np.min(pnl_arr)):+,.0f} ₽")
            with _m3:
                st.metric("ТБ", f"{len(be_points)} шт.")

    # ── Биржевые графики (выходные УБРАНЫ внутри fetch_bars) ──
    st.markdown("**📊 Биржевые графики**")
    if not _asset_now:
        st.caption("Выберите актив выше.")
        return
    try:
        _eng, _mkt = _get_engine_market(_atype_now)
        _secid_ch = resolve_underlying_secid(_asset_now, _atype_now) or _asset_now
        _df_d1 = fetch_bars(_secid_ch, interval=24, days=180, engine=_eng, market=_mkt)
        _df_h1 = fetch_bars(_secid_ch, interval=60, days=25, engine=_eng, market=_mkt)
        _current_price_ch = None
        try:
            _current_price_ch = get_last_close_price(_secid_ch, _eng, _mkt)
        except Exception:
            pass
        for _df, _title, _key in ((_df_d1, f"D1 — {_asset_now}", "chart_d1_tab"),
                                  (_df_h1, f"H1 — {_asset_now}", "chart_h1_tab")):
            if _df is None or _df.empty:
                continue
            _render_chart(_df, _title, _key, [], 0.0, 0.0, _current_price_ch)
    except Exception as e:
        st.warning(f"Не удалось построить графики: {e}")


def _render_chart(df, title, key, strikes, buy_level, sell_level, current_price):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05,
                        row_heights=[0.75, 0.25], specs=[[{"secondary_y": True}], [{"secondary_y": False}]])
    fig.add_trace(go.Ohlc(x=df["begin"], open=df["open"], high=df["high"], low=df["low"],
                          close=df["close"], increasing_line_color="black",
                          decreasing_line_color="black", name="Цена", showlegend=False),
                  row=1, col=1, secondary_y=False)
    fig.add_trace(go.Bar(x=df["begin"], y=df["volume"], marker_color="black",
                         name="Объём", showlegend=False), row=2, col=1)
    price_min = float(df["low"].min()) * 0.97
    price_max = float(df["high"].max()) * 1.03
    visible_strikes = sorted(float(s) for s in strikes if price_min <= float(s) <= price_max) if strikes else []
    for K in visible_strikes:
        fig.add_hline(y=K, line=dict(color="#9c00ff", width=1, dash="dot"), opacity=0.45, row=1, col=1)
    if buy_level and buy_level > 0:
        fig.add_hline(y=buy_level, line=dict(color="#9c00ff", width=2.5), row=1, col=1)
    if sell_level and sell_level > 0:
        fig.add_hline(y=sell_level, line=dict(color="#fb92f0", width=2.5), row=1, col=1)
    if current_price and current_price > 0:
        fig.add_hline(y=current_price, line=dict(color="#1D4ED8", width=2, dash="dash"), row=1, col=1)
    fig.add_trace(go.Scatter(x=[df["begin"].iloc[0], df["begin"].iloc[-1]],
                             y=[price_min, price_max], mode="lines", line=dict(width=0),
                             opacity=0, showlegend=False, hoverinfo="skip", name="_r"),
                  row=1, col=1, secondary_y=True)
    fig.update_layout(title=dict(text=title, font=dict(size=11)), height=320,
                      margin=dict(l=6, r=6, t=28, b=12), plot_bgcolor="white",
                      paper_bgcolor="white", hovermode=False, showlegend=False)
    if visible_strikes:
        _sv = [float(k) for k in visible_strikes]
        _st = [f"{int(k)}" if float(k).is_integer() else f"{k:.2f}" for k in _sv]
    else:
        _sv = _st = None
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.05)", side="left", row=1, col=1,
                     tickmode="array" if _sv else "auto", tickvals=_sv, ticktext=_st,
                     tickfont=dict(size=8, color="#9c00ff"), showspikes=False, fixedrange=True)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.05)", side="left", row=2, col=1,
                     showspikes=False, fixedrange=True)
    fig.update_yaxes(side="right", row=1, col=1, secondary_y=True, showgrid=False,
                     zeroline=False, tickfont=dict(size=8, color="#1a3b4f"),
                     showspikes=False, title=None, fixedrange=True)
    _x_min = df["begin"].min()
    _x_max = df["begin"].max()
    if pd.notna(_x_min) and pd.notna(_x_max):
        _step = df["begin"].diff().dropna().median() if len(df) >= 2 else pd.Timedelta(days=1)
        if pd.isna(_step) or _step <= pd.Timedelta(0):
            _step = pd.Timedelta(days=1)
        _x_ext = _x_max + _step * 15
        fig.update_xaxes(type='date', range=[_x_min, _x_ext], showgrid=True,
                         gridcolor="rgba(0,0,0,0.05)", rangeslider_visible=False,
                         row=1, col=1, showspikes=False, fixedrange=True)
        fig.update_xaxes(type='date', range=[_x_min, _x_ext], showgrid=True,
                         gridcolor="rgba(0,0,0,0.05)", row=2, col=1, showspikes=False, fixedrange=True)
    st.plotly_chart(fig, use_container_width=True, key=key, config=_PLOTLY_STATIC_CONFIG)
