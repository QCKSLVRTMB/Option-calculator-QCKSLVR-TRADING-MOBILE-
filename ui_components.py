# ui_components.py — заголовок, сайдбар, сводка (стиль "11")

import streamlit as st
from utils import (fmt_px, fmt_n, fmt_clock, BELL, ZONE_EMOJI,
                   level_state, determine_zone, zone_ladder_html,
                   sort_summary)

def render_app_title(level_cells: int, hot_count: int):
    st.markdown(
        f"""
        <div class="app-title">
        <div class="app-title-main">
        <h1>Калькулятор опционов QCKSLVR TRADING</h1>
        <div class="sub">MOEX OPTIONS · RISK DESK · ZONES A/B</div>
        </div>
        <div class="pulse">уровни <b>{level_cells}</b> · 🔔 <b>{hot_count}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

def render_sidebar(deposit, sheet_deposit, risk_pct, margin_util,
                   tariff_found, resolved_tariff, tariff_name_raw,
                   comm_pct_buy, comm_min_buy, comm_pct_sell,
                   summary_all, hot_count, setups, ticker, dec,
                   prices, sheet_meta, commission_meta, fut_ts):
    """
    Боковое меню для опционов: Депозит/риск → Лимиты → Тариф →
    Сводка по активам → Зоны A/B → Мета.
    """
    with st.sidebar:
        st.header("Депозит и риск на сделку")
        st.markdown("База для расчёта объёма позиции и денежного риска.")
        deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(deposit),
                                  step=1000.0, format="%.2f", key="deposit_input")
        st.markdown(
            f'<div class="ref"><div class="ref-row">Таблица&nbsp;B1: <b>{fmt_n(sheet_deposit, 2)}</b> руб.</div></div>',
            unsafe_allow_html=True)
        risk_pct = st.number_input("Риск на сделку, %", min_value=0.1, max_value=100.0,
                                   value=float(risk_pct), step=0.1, key="risk_pct_input")
        st.divider()

        st.header("Лимиты загрузки")
        st.markdown("Контроль нагрузки на депозит (премия × кол-во).")
        margin_util = st.number_input("Макс. загрузка, %", min_value=10, max_value=100,
                                      value=int(margin_util), step=10, key="margin_util_input")
        st.divider()

        st.header("Торговый тариф")
        if tariff_found:
            st.markdown(
                f'<div class="ref"><div class="ref-row"><b>{resolved_tariff}</b></div>'
                f'<div class="ref-row">покупка: {fmt_n(comm_pct_buy, 3)}% · мин. {fmt_n(comm_min_buy, 2)} ₽</div>'
                f'<div class="ref-row">продажа: {fmt_n(comm_pct_sell, 3)}% · мин. {fmt_n(comm_min_buy, 2)} ₽</div></div>',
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
        st.markdown("Тикеры БА с опционными уровнями. 🟩 LONG · 🟥 SHORT · 🔔 сигнал.")
        st.markdown(
            f'<div class="sum-head"><span class="badge">{len({x["ticker"] for x in summary_all})} активов</span>'
            f'<span class="badge{" hot" if hot_count else ""}">🔔 {hot_count} сработало</span></div>',
            unsafe_allow_html=True)
        fcol2, scol2 = st.columns([1, 1], gap="small")
        only_hot = fcol2.checkbox("Только уровни", key="sum_only_hot")
        sort_mode = scol2.selectbox("Сортировка", ["По сигналу", "По уровню", "По тикеру"],
                                    key="sum_sort", label_visibility="collapsed")
        items = [x for x in summary_all if x["state"] == "reached"] if only_hot else summary_all
        items = sort_summary(items, sort_mode)
        if items:
            rows = []
            for x in items:
                zn = ZONE_EMOJI.get(x["zone"], "▫️")
                mark = ""
                if x["state"] == "reached":
                    mark = f'<span class="bell">🔔 {fmt_px(x["level"], x["decimals"])}</span>'
                elif x["state"] == "expired":
                    mark = '<span class="off">снят</span>'
                em = "🟩" if x["dir"] == "LONG" else "🟥"
                hint = (f'{x["ticker"]} · {x["dir"]} · цена {fmt_px(x["price"], x["decimals"])}'
                        f' · A {fmt_px(x["a"], x["decimals"])} / B {fmt_px(x["b"], x["decimals"])}')
                rows.append(
                    f'<div class="sum-row{" hot" if x["state"] == "reached" else ""}" title="{hint}">'
                    f'<span class="tk">{em} {x["ticker"]}</span>'
                    f'<span class="cat">{x["category"]}</span>'
                    f'<span class="zn">{zn}</span>{mark}</div>')
            st.markdown(f'<div class="sum">{"".join(rows)}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="sum"><div class="sum-empty">Нет данных таблицы</div></div>',
                        unsafe_allow_html=True)
        st.divider()

        st.header("Зоны риска A-B")
        st.markdown("Зона 1 у A — вход, зона 2 — объём ×0.5, зона 3 у B — запрет.")
        if setups:
            st.markdown('<div class="lbl">Загрузить сетап (A/B)</div>', unsafe_allow_html=True)
            acols = st.columns(min(3, len(setups)), gap="small")
            for i, s in enumerate(setups[:3]):
                label = f"{s['dir'] or '—'} {fmt_px(s['a'], dec)}"
                if acols[i].button(label, key=f"apply_ab_{ticker}_{i}", use_container_width=True):
                    st.session_state["_pending_setup"] = {"a": s.get("a"), "b": s.get("b"),
                                                          "dir": s.get("dir"), "level": s.get("level")}
                    st.rerun()
        point_a = st.number_input("Точка A", value=None, step=0.01, format="%.2f",
                                  placeholder="Точка A", key="point_a_input")
        point_b = st.number_input("Точка B", value=None, step=0.01, format="%.2f",
                                  placeholder="Точка B", key="point_b_input")

        # Лестница зон для текущего тикера
        cur_price = prices.get(ticker)
        if point_a is not None and point_b is not None and point_a != point_b and cur_price:
            z, info = determine_zone(cur_price, point_a, point_b)
            lvl = None
            for s in setups:
                if s.get("dir") == ("LONG" if point_a < point_b else "SHORT"):
                    lvl = s.get("level")
                    break
            lvl_state = level_state(cur_price, {"level": lvl, "a": point_a,
                                                "dir": "LONG" if point_a < point_b else "SHORT"})
            ladder = zone_ladder_html(info, cur_price, lvl, lvl_state, dec)
            if z:
                zt, zl_text = {1: ("Зона 1", "оптимальная"), 2: ("Зона 2", "повышенный риск"),
                               3: ("Зона 3", "высокий риск")}[z]
                zcard = f'<div class="zone-card z{z}"><span class="zn">{ZONE_EMOJI[z]} {zt}</span><span class="zl">{zl_text} · цена {fmt_px(cur_price, dec)}</span></div>'
            else:
                zcard = f'<div class="zone-card z0"><span class="zn">▫️ Вне диапазона</span><span class="zl">цена {fmt_px(cur_price, dec)}</span></div>'
            st.markdown(f'<div class="desk">{ladder}<div class="desk-side">{zcard}</div></div>',
                        unsafe_allow_html=True)
        st.divider()

        if st.button("Обновить данные", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
        sheet_note = "таблица OK" if sheet_meta.get("ok") else "таблица недоступна"
        comm_note = "тарифы OK" if commission_meta.get("ok") else f"тарифы: {commission_meta.get('error') or '—'}"
        st.markdown(
            f'<div class="meta-note">котировки {fmt_clock(fut_ts)} · {sheet_note} · {comm_note}</div>',
            unsafe_allow_html=True)
        if sheet_meta.get("error"):
            st.caption(f"Таблица: {sheet_meta['error']}")
    return deposit, risk_pct, margin_util, point_a, point_b
