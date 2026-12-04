# tabs/calc_tab.py — Вкладка «Калькулятор» (index.html + инъекция данных)

import hashlib
import json
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from data_loaders import (fetch_optionseries, fetch_optionboard,
                          get_last_close_price,
                          get_risk_free_rate_for_expiry,
                          get_dividend_yield_for_ticker)
from utils import (resolve_canonical_asset_code, format_series_label,
                   _get_engine_market)


def render_calc_tab(get_alert_assets_list, find_alert_levels, resolve_underlying_secid):
    for _k, _v in (
        ("calc_asset_ticker", "SBER"),
        ("calc_asset_category", "Акция"),
        ("calc_series_list", []),
        ("calc_selected_series", ""),
        ("calc_selected_expiry", ""),
        ("calc_autoloaded_for", (None, None)),
    ):
        if _k not in st.session_state:
            st.session_state[_k] = _v

    _alert_assets = get_alert_assets_list()
    with st.expander("📊 Актив и опционная серия", expanded=False):
        if _alert_assets:
            _opts = ["— выберите из оповещений —"] + [
                f"{it['ticker']} · {it['category']}" for it in _alert_assets]
            _sel_label = st.selectbox("Актив из оповещений", _opts, index=0, key="calc_asset_select")
            if _sel_label and not _sel_label.startswith("—"):
                _parts = _sel_label.split(" · ", 1)
                if len(_parts) == 2:
                    _tk_sel, _cat_sel = _parts
                    if (st.session_state.calc_asset_ticker != _tk_sel
                            or st.session_state.calc_asset_category != _cat_sel):
                        st.session_state.calc_asset_ticker = _tk_sel
                        st.session_state.calc_asset_category = _cat_sel
                        st.session_state.calc_series_list = []
                        st.session_state.calc_autoloaded_for = (None, None)
        else:
            st.caption("⚠ Лист оповещений не загружен.")

    _pc1, _pc2 = st.columns([3, 2])
    with _pc1:
        _raw_asset = st.text_input("Тикер", value=st.session_state.calc_asset_ticker,
                                   key="calc_asset_input", placeholder="SBER, GAZP…").strip()
    with _pc2:
        _cat_opts = ["Акция", "Фьючерс", "Валюта", "Товар", "Индекс"]
        _cat_idx = (_cat_opts.index(st.session_state.calc_asset_category)
                    if st.session_state.calc_asset_category in _cat_opts else 0)
        _asset_type_ui = st.selectbox("Категория", _cat_opts, index=_cat_idx,
                                      key="calc_asset_type_select")

    _asset_canon = resolve_canonical_asset_code(_raw_asset, _asset_type_ui)
    if (_asset_canon != st.session_state.calc_asset_ticker
            or _asset_type_ui != st.session_state.calc_asset_category):
        st.session_state.calc_asset_ticker = _asset_canon
        st.session_state.calc_asset_category = _asset_type_ui
        st.session_state.calc_series_list = []
        st.session_state.calc_autoloaded_for = (None, None)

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

    _levels = find_alert_levels(_asset_canon, category=_asset_type_ui)
    if _levels["found"]:
        st.markdown(
            f"<div style='background:#E3E9FE;border-radius:8px;padding:5px 9px;"
            f"font-size:.75rem;color:#1E3A8A;margin-bottom:5px;font-family:var(--mono);'>"
            f"📊 <b>{_asset_canon}</b>: покупка = <b>{fmt_px_safe(_levels['buy'])}₽</b> · "
            f"продажа = <b>{fmt_px_safe(_levels['sell'])}₽</b></div>",
            unsafe_allow_html=True)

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
        "rf_buy": None, "rf_sell": None, "div_buy": None, "div_sell": None,
        "vol_buy": 30.0, "vol_sell": 30.0,
        "alerts": {"ticker": _asset_canon,
                   "buy": _levels.get("buy") if _levels.get("found") else None,
                   "sell": _levels.get("sell") if _levels.get("found") else None},
        "alert_targets": None, "market_price": None,
    }
    if _board_calc is not None:
        try:
            _calls_inj = _board_calc.get('call') or []
            _puts_inj = _board_calc.get('put') or []
            _central_inj = _board_calc.get('central_strike')
            if _central_inj is not None:
                try:
                    _inject["central_strike"] = float(_central_inj)
                except (TypeError, ValueError):
                    pass
            _strikes_set = set()
            for _c in _calls_inj:
                if _c.get('strike') is not None:
                    _strikes_set.add(_c['strike'])
            for _p in _puts_inj:
                if _p.get('strike') is not None:
                    _strikes_set.add(_p['strike'])
            _strikes_iv_inj = []
            for _k in sorted(_strikes_set):
                _c_iv = next((c.get('volatility') for c in _calls_inj if c.get('strike') == _k), None)
                _p_iv = next((p.get('volatility') for p in _puts_inj if p.get('strike') == _k), None)
                _iv = _c_iv or _p_iv
                _k_val = float(_k)
                _strikes_iv_inj.append({"strike": int(_k_val) if _k_val.is_integer() else _k_val,
                                        "iv": float(_iv) if _iv is not None else None})
            _inject["strikes"] = _strikes_iv_inj
        except Exception:
            pass

    if _asset_type_ui == "Акция" and st.session_state.calc_selected_expiry:
        try:
            _rf_inj = get_risk_free_rate_for_expiry(st.session_state.calc_selected_expiry)
            _inject["rf_buy"] = _rf_inj
            _inject["rf_sell"] = _rf_inj
        except Exception:
            pass
        try:
            _q_inj, _, _ = get_dividend_yield_for_ticker(_asset_canon, st.session_state.calc_selected_expiry)
            _inject["div_buy"] = _q_inj
            _inject["div_sell"] = _q_inj
        except Exception:
            pass
    else:
        _inject["rf_buy"] = 0.0
        _inject["rf_sell"] = 0.0
        _inject["div_buy"] = 0.0
        _inject["div_sell"] = 0.0

    try:
        _eng_mkt, _mkt_mkt = _get_engine_market(_asset_type_ui)
        _mkt_secid = resolve_underlying_secid(_asset_canon, _asset_type_ui)
        if _mkt_secid:
            _close_price = get_last_close_price(_mkt_secid, _eng_mkt, _mkt_mkt)
            if _close_price is not None:
                _inject["market_price"] = _close_price
                st.session_state["_current_market_price"] = _close_price
                st.session_state.setdefault("prices_map", {})[_asset_canon] = _close_price
    except Exception:
        pass

    _calc_html_path = Path("index.html")
    if not _calc_html_path.exists():
        st.error("Файл `index.html` не найден.")
        return
    try:
        calc_html = _calc_html_path.read_text(encoding="utf-8")
    except Exception as e:
        st.error(f"Не удалось прочитать index.html: {e}")
        return

    placeholder_pattern = r"/\*\s*__INJECT_PLACEHOLDER__\s*\*/\s*\{\s*\}"
    if not re.search(placeholder_pattern, calc_html):
        st.warning("⚠ В index.html не найден плейсхолдер `/*__INJECT_PLACEHOLDER__*/{}`.")
        return

    _inject_json = json.dumps(_inject, ensure_ascii=False, default=str, sort_keys=True)
    _inject_hash = hashlib.md5(_inject_json.encode()).hexdigest()
    _cache_key = f"_calc_html_{_inject_hash}"
    if _cache_key not in st.session_state:
        st.session_state[_cache_key] = re.sub(
            placeholder_pattern, _inject_json.replace("</", "<\\/"), calc_html)
    components.html(st.session_state[_cache_key], height=1180, scrolling=True)


def fmt_px_safe(v):
    try:
        return f"{float(v):.2f}"
    except (TypeError, ValueError):
        return "—"
