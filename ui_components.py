# ui_components.py — UI компоненты (лестница, карточки, сайдбар)
# ВАЖНО: во всех f-строках используются ТОЛЬКО двойные кавычки внутри
import streamlit as st
from utils import (fmt_px, fmt_n, fmt_clock, BELL, ZONE_EMOJI,
                   level_state, determine_zone, zone_ladder_html,
                   sort_summary, get_option_strategy, move_tag_html,
                   DIR_EMOJI, build_summary)

# ============================ HTML-ХЕЛПЕРЫ ============================

def html_app_title(level_cells: int) -> str:
    return (
        '<div class="app-title"><div style="flex:1;min-width:0;">'
        '<h1>Калькулятор опционов QCKSLVR TRADING</h1>'
        '<div class="sub">MOEX OPTIONS · RISK DESK · ZONES A/B</div></div>'
        '<div class="pulse">уровни <b>' + str(level_cells) + '</b></div></div>'
    )

def html_strip(price: str, ticker: str, category: str) -> str:
    return (
        '<div class="strip">'
        '<div class="cell"><span class="k">Цена</span><span class="v">' + str(price) + '</span></div>'
        '<div class="cell"><span class="k">Тикер</span><span class="v">' + str(ticker) + '</span></div>'
        '<div class="cell"><span class="k">Категория</span><span class="v">' + str(category) + '</span></div>'
        '</div>'
    )

def html_zone_card(zone, direction, price, decimals) -> str:
    if zone:
        zt, zl_text = ZONE_LABEL[zone]
        act_short, act_full = get_option_strategy(zone, direction)
        return (
            '<div class="zone-card z' + str(zone) + '">'
            '<span class="zn">' + str(ZONE_EMOJI[zone]) + ' ' + str(zt) + '</span>'
            '<span class="zl">' + str(act_short) + ' · ' + str(act_full) + '</span>'
            '<span class="zl">цена ' + fmt_px(price, decimals) + '</span></div>'
        )
    return '<div class="zone-card z0"><span class="zn">▫️ Вне диапазона</span><span class="zl">цена ' + fmt_px(price, decimals) + '</span></div>'

def html_lvl_line(level, lvl_state, direction, price, decimals) -> str:
    if level is None:
        return '<div class="lvl-line off">цена ' + fmt_px(price, decimals) + '</div>'
    op = "≤" if direction == "BULL" else "≥"
    if lvl_state == "reached":
        return '<div class="lvl-line hit">' + BELL + ' уровень ' + fmt_px(level, decimals) + ' отработан (' + op + ')</div>'
    if lvl_state == "expired":
        return '<div class="lvl-line off">уровень ' + fmt_px(level, decimals) + ' снят — цена за A</div>'
    return '<div class="lvl-line">уровень ' + fmt_px(level, decimals) + ' · ждать ' + fmt_px(abs(price - level), decimals) + '</div>'

def html_desk(ladder, src_label, zone_card, lvl_line) -> str:
    return (
        '<div class="desk">' + ladder +
        '<div class="desk-side"><span class="src-tag">' + str(src_label) + '</span>' +
        zone_card + lvl_line + '</div></div>'
    )

def html_hit_banner(direction, price, level, move, comment, decimals) -> str:
    mv = move_tag_html(move)
    cmt = (' · 💬 <i>' + str(comment) + '</i>') if comment else ""
    if direction == "BULL":
        txt = "BULL: цена " + fmt_px(price, decimals) + " ≤ уровень покупок " + fmt_px(level, decimals) + mv + cmt + " — сигнал (покупка Call / продажа Put)"
    else:
        txt = "BEAR: цена " + fmt_px(price, decimals) + " ≥ уровень продаж " + fmt_px(level, decimals) + mv + cmt + " — сигнал (покупка Put / продажа Call)"
    return '<div class="hit-banner"><span class="b">' + BELL + '</span><span>' + txt + '</span></div>'

def html_sum_row(x) -> str:
    zn = ZONE_EMOJI.get(x["zone"], "▫️")
    em = DIR_EMOJI.get(x["dir"], "")
    mv = move_tag_html(x.get("move"))
    act = x.get("act", "—")
    mark = ""
    if x["state"] == "reached":
        mark = '<span class="bell">' + BELL + ' ' + fmt_px(x["level"], 2) + '</span>'
    elif x["state"] == "expired":
        mark = '<span class="off">снят</span>'
    hot = " hot" if x["state"] == "reached" else ""
    hint = (str(x["ticker"]) + ' · ' + str(x["dir"]) + ' · A ' +
            fmt_px(x["a"], 2) + ' / B ' + fmt_px(x["b"], 2))
    return (
        '<div class="sum-row' + hot + '" title="' + hint + '">'
        '<span class="tk">' + em + ' ' + str(x["ticker"]) + '</span>'
        '<span class="cat">' + str(x["category"]) + '</span>' + mv +
        '<span class="zn">' + zn + '</span>'
        '<span class="act">' + str(act) + '</span>' + mark + '</div>'
    )

def html_levels_block(setups, decimals) -> str:
    if not setups:
        return '<div class="ref"><div class="ref-row">Тикера нет в таблице</div></div>'
    rows = []
    for s in setups:
        cls = "🟩" if s.get("dir") == "BULL" else "🟥"
        a_t = fmt_px(s.get("a"), decimals)
        b_t = fmt_px(s.get("b"), decimals)
        bl = fmt_px(s.get("buy_level"), decimals) if s.get("buy_level") is not None else "—"
        sl = fmt_px(s.get("sell_level"), decimals) if s.get("sell_level") is not None else "—"
        mv = move_tag_html(s.get("move"))
        cmt = (' · 💬 <i>' + str(s["comment"]) + '</i>') if s.get("comment") else ""
        dir_val = s.get("dir") or "—"
        rows.append(
            '<div class="ref-row"><b>' + cls + ' ' + str(dir_val) + '</b> '
            'A ' + a_t + ' · B ' + b_t + ' · ур.п ' + bl + ' · ур.с ' + sl + mv + cmt + '</div>'
        )
    return '<div class="ref">' + "".join(rows) + '</div>'


# ============================ САЙДБАР ============================

def render_sidebar(deposit, sheet_deposit, risk_pct, margin_util,
                   tariff_found, resolved_tariff, tariff_name_raw,
                   comm_pct_buy, comm_min_buy, comm_pct_sell,
                   summary_all, hot_count, setups, ticker, dec,
                   prices, sheet_meta, commission_meta, fut_ts):
    with st.sidebar:
        st.header("Депозит и риск на сделку")
        st.markdown("База для расчёта объёма позиции и денежного риска.")
        deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(deposit),
                                  step=1000.0, format="%.2f", key="deposit_input")
        st.markdown('<div class="ref"><div class="ref-row">Таблица&nbsp;B1: <b>' + fmt_n(sheet_deposit, 2) + '</b> руб.</div></div>',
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
                '<div class="ref"><div class="ref-row"><b>' + str(resolved_tariff) + '</b></div>'
                '<div class="ref-row">комиссия: ' + fmt_n(comm_pct_buy, 3) + '% · мин. ' + fmt_n(comm_min_buy, 2) + ' ₽</div></div>',
                unsafe_allow_html=True)
        elif tariff_name_raw:
            st.markdown(
                '<div class="ref"><div class="ref-row" style="color:#B01B1B;">Тариф «' + str(tariff_name_raw) + '» не найден</div>'
                '<div class="ref-row">используется дефолт</div></div>',
                unsafe_allow_html=True)
        else:
            st.markdown('<div class="ref"><div class="ref-row" style="color:#5A6577;">E1 не заполнен — дефолт</div></div>',
                        unsafe_allow_html=True)
        st.divider()

        st.header("Сводка по активам")
        st.markdown("🟩 BULL · 🟥 BEAR · зона · вид сделки · 🔔 сигнал.")
        badge_class = "badge hot" if hot_count else "badge"
        st.markdown(
            '<div class="sum-head"><span class="badge">' + str(len({x["ticker"] for x in summary_all})) + ' активов</span>'
            '<span class="' + badge_class + '">🔔 ' + str(hot_count) + ' сработало</span></div>',
            unsafe_allow_html=True)
        fcol2, scol2 = st.columns([1, 1], gap="small")
        only_hot = fcol2.checkbox("Только уровни", key="sum_only_hot")
        sort_mode = scol2.selectbox("Сортировка", ["По сигналу", "По уровню", "По тикеру"],
                                    key="sum_sort", label_visibility="collapsed")
        items = [x for x in summary_all if x["state"] == "reached"] if only_hot else summary_all
        items = sort_summary(items, sort_mode)
        if items:
            rows_html = "".join(html_sum_row(x) for x in items)
            st.markdown('<div class="sum">' + rows_html + '</div>', unsafe_allow_html=True)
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
                # 🔧 ИСПРАВЛЕНИЕ: вынесли s["a"] в переменную
                a_val = s.get("a")
                label = dir_label + " " + fmt_px(a_val, dec)
                if acols[i].button(label, key="apply_ab_" + str(ticker) + "_" + str(i), use_container_width=True):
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
        comm_note = "тарифы OK" if commission_meta.get("ok") else "тарифы недоступны"
        # 🔧 ИСПРАВЛЕНИЕ: вынесли fmt_clock в переменную
        clock_str = fmt_clock(fut_ts)
        st.markdown(
            '<div class="meta-note">котировки ' + clock_str + ' · ' + sheet_note + ' · ' + comm_note + '</div>',
            unsafe_allow_html=True)
        # 🔧 ИСПРАВЛЕНИЕ: вынесли sheet_meta["error"] в переменную
        sheet_err = sheet_meta.get("error")
        if sheet_err:
            st.caption("Таблица: " + str(sheet_err))
    return deposit, risk_pct, margin_util, point_a, point_b
