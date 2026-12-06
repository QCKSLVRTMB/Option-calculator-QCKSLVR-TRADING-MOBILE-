# tabs/calc_tab.py — Вкладка «Калькулятор»
import hashlib
import json
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from data_loaders import (
    fetch_optionseries, fetch_optionboard, get_last_close_price,
    get_risk_free_rate_for_expiry, get_dividend_yield_for_ticker,
)
from utils import format_series_label, _get_engine_market, fmt_px


def _fmt_level(v, decimals=2):
    """None-safe форматирование уровня."""
    if v is None:
        return "—"
    try:
        return fmt_px(float(v), decimals)
    except (TypeError, ValueError):
        return "—"


def render_calc_tab(get_alert_assets_list, find_alert_levels,
                    resolve_underlying_secid, comm_pct, comm_min):
    _asset_canon = st.session_state.get("global_ticker", "Si")
    _asset_type_ui = st.session_state.get("global_category", "Фьючерс")

    for _k, _v in (
        ("calc_series_list", []),
        ("calc_selected_series", ""),
        ("calc_selected_expiry", ""),
        ("calc_autoloaded_for", (None, None)),
    ):
        if _k not in st.session_state:
            st.session_state[_k] = _v

    # ── Выбор актива из оповещений ──
    _alert_assets = get_alert_assets_list()
    with st.expander("📊 Актив из оповещений", expanded=False):
        if _alert_assets:
            _opts = ["— выберите из оповещений —"] + [
                str(it["ticker"]) + " · " + str(it["category"])
                for it in _alert_assets
            ]
            _sel_label = st.selectbox("Актив", _opts, index=0,
                                      key="calc_asset_select")
            if _sel_label and not _sel_label.startswith("—"):
                _parts = _sel_label.split(" · ", 1)
                if len(_parts) == 2:
                    st.session_state["global_ticker"] = _parts[0]
                    st.session_state["global_category"] = _parts[1]
                    st.session_state.calc_series_list = []
                    st.session_state.calc_autoloaded_for = (None, None)
                    st.rerun()
        else:
            st.caption("⚠ Лист оповещений не загружен.")

    # ── Загрузка серий ──
    _loaded_for = st.session_state.get("calc_autoloaded_for", (None, None))
    if _asset_canon and (_asset_canon, _asset_type_ui) != _loaded_for:
        with st.spinner("Загрузка серий…"):
            try:
                _series_loaded = fetch_optionseries(_asset_canon, _asset_type_ui)
                st.session_state.calc_series_list = _series_loaded or []
                st.session_state.calc_autoloaded_for = (_asset_canon, _asset_type_ui)
                if not _series_loaded:
                    st.warning("⚠ Нет серий для **" + str(_asset_canon) + "**.")
            except Exception as e:
                st.error("Ошибка загрузки серий: " + str(e))
                st.session_state.calc_series_list = []

    if st.session_state.calc_series_list:
        _sorted_series = sorted(st.session_state.calc_series_list,
                                key=lambda x: x.get("expiry", ""))
        _option_labels = [format_series_label(s["expiry"]) for s in _sorted_series]
        _chosen = st.selectbox("Дата исполнения", _option_labels, index=0,
                               key="calc_series_select")
        _selected = _sorted_series[_option_labels.index(_chosen)]
        st.session_state.calc_selected_series = _selected["code"]
        st.session_state.calc_selected_expiry = _selected["expiry"]

    # ── Уровни из таблицы (None-safe) ──
    _levels = find_alert_levels(_asset_canon, category=_asset_type_ui)
    _buy_lvl = _levels.get("buy")
    _sell_lvl = _levels.get("sell")

    if _levels.get("found"):
        _buy_str = _fmt_level(_buy_lvl)
        _sell_str = _fmt_level(_sell_lvl)
        st.markdown(
            '<div style="background:#E3E9FE;border-radius:8px;padding:5px 9px;'
            'font-size:.75rem;color:#1E3A8A;margin-bottom:5px;'
            'font-family:var(--mono);">'
            '📊 <b>' + str(_asset_canon) + '</b>: '
            'ур. покупок = <b>' + _buy_str + '</b> · '
            'ур. продаж = <b>' + _sell_str + '</b></div>',
            unsafe_allow_html=True)

    # ── Доска для инъекции страйков ──
    _board_calc = None
    if st.session_state.calc_selected_series:
        try:
            _board_calc = fetch_optionboard(
                _asset_canon, _asset_type_ui,
                st.session_state.calc_selected_series)
        except Exception:
            _board_calc = None

    _inject = {
        "strikes": [],
        "central_strike": None,
        "expiry": st.session_state.calc_selected_expiry or "",
        "series_code": st.session_state.calc_selected_series or "",
        "rf_buy": 0.0, "rf_sell": 0.0,
        "div_buy": 0.0, "div_sell": 0.0,
        "vol_buy": 30.0, "vol_sell": 30.0,
        "alerts": {
            "ticker": _asset_canon,
            "buy": _buy_lvl,
            "sell": _sell_lvl,
        },
        "alert_targets": None,
        "market_price": None,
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
                _c_iv = next((c.get("volatility") for c in _calls_inj
                              if c.get("strike") == _k), None)
                _p_iv = next((p.get("volatility") for p in _puts_inj
                              if p.get("strike") == _k), None)
                _iv = _c_iv or _p_iv
                _k_val = float(_k)
                _strikes_iv_inj.append({
                    "strike": int(_k_val) if _k_val.is_integer() else _k_val,
                    "iv": float(_iv) if _iv is not None else None,
                })
            _inject["strikes"] = _strikes_iv_inj
        except Exception:
            pass

    # ── Ставка и дивиденды для акций ──
    if _asset_type_ui == "Акция" and st.session_state.calc_selected_expiry:
        try:
            _rf_inj = get_risk_free_rate_for_expiry(
                st.session_state.calc_selected_expiry)
            if _rf_inj is not None:
                _inject["rf_buy"] = _rf_inj
                _inject["rf_sell"] = _rf_inj
        except Exception:
            pass
        try:
            _q_inj, _, _ = get_dividend_yield_for_ticker(
                _asset_canon, st.session_state.calc_selected_expiry)
            if _q_inj is not None:
                _inject["div_buy"] = _q_inj
                _inject["div_sell"] = _q_inj
        except Exception:
            pass

    # ── Рыночная цена БА ──
    try:
        _eng_mkt, _mkt_mkt = _get_engine_market(_asset_type_ui)
        _mkt_secid = resolve_underlying_secid(_asset_canon, _asset_type_ui)
        if _mkt_secid:
            _close_price = get_last_close_price(_mkt_secid, _eng_mkt, _mkt_mkt)
            if _close_price is not None:
                _inject["market_price"] = _close_price
                st.session_state["_current_market_price"] = _close_price
    except Exception:
        pass

    # ── Инъекция в index.html ──
    _calc_html_path = Path("index.html")
    if not _calc_html_path.exists():
        st.error("Файл `index.html` не найден.")
        return
    try:
        calc_html = _calc_html_path.read_text(encoding="utf-8")
    except Exception as e:
        st.error("Не удалось прочитать index.html: " + str(e))
        return

    placeholder_pattern = r"/\*\s*__INJECT_PLACEHOLDER__\s*\*/\s*\{\s*\}"
    if not re.search(placeholder_pattern, calc_html):
        st.warning("⚠ В index.html не найден плейсхолдер.")
        return

    _inject_json = json.dumps(_inject, ensure_ascii=False,
                              default=str, sort_keys=True)
    _inject_hash = hashlib.md5(_inject_json.encode()).hexdigest()
    _cache_key = "_calc_html_" + _inject_hash
    if _cache_key not in st.session_state:
        st.session_state[_cache_key] = re.sub(
            placeholder_pattern,
            _inject_json.replace("</", "<\\/"),
            calc_html)
    components.html(st.session_state[_cache_key], height=1180, scrolling=True)
