# ui_components.py — HTML-хелперы и сайдбар
# Все HTML-строки собираются конкатенацией — никаких вложенных кавычек в f-строках
import streamlit as st
from utils import (
    fmt_px, fmt_n, fmt_clock,
    BELL, ZONE_EMOJI, ZONE_LABEL, DIR_EMOJI,
    level_state, determine_zone, zone_ladder_html,
    sort_summary, get_option_strategy, move_tag_html,
    build_summary,
)


# ============================ HTML-ХЕЛПЕРЫ ============================

def html_app_title(level_cells) -> str:
    return (
        '<div class="app-title"><div style="flex:1;min-width:0;">'
        '<h1>Калькулятор опционов QCKSLVR TRADING</h1>'
        '<div class="sub">MOEX OPTIONS · RISK DESK · ZONES A/B</div></div>'
        '<div class="pulse">уровни <b>' + str(level_cells) + '</b></div></div>'
    )


def html_strip(price, ticker, category) -> str:
    return (
        '<div class="strip">'
        '<div class="cell"><span class="k">Цена</span><span class="v">' + str(price) + '</span></div>'
        '<div class="cell"><span class="k">Тикер</span><span class="v">' + str(ticker) + '</span></div>'
        '<div class="cell"><span class="k">Категория</span><span class="v">' + str(category) + '</span></div>'
        '</div>'
    )


def html_zone_card(zone, direction, price, decimals) -> str:
    price_str = fmt_px(price, decimals)
    if zone:
        zt, _zl_text = ZONE_LABEL[zone]
        act_short, act_full = get_option_strategy(zone, direction)
        return (
            '<div class="zone-card z' + str(zone) + '">'
            '<span class="zn">' + str(ZONE_EMOJI[zone]) + ' ' + str(zt) + '</span>'
            '<span class="zl">' + str(act_short) + ' · ' + str(act_full) + '</span>'
            '<span class="zl">цена ' + price_str + '</span></div>'
        )
    return (
        '<div class="zone-card z0"><span class="zn">▫️ Вне диапазона</span>'
        '<span class="zl">цена ' + price_str + '</span></div>'
    )


def html_lvl_line(level, lvl_state, direction, price, decimals) -> str:
    if level is None or price is None:
        return '<div class="lvl-line off">цена ' + fmt_px(price, decimals) + '</div>'
    op = "≤" if direction == "BULL" else "≥"
    lvl_str = fmt_px(level, decimals)
    if lvl_state == "reached":
        return ('<div class="lvl-line hit">' + BELL + ' уровень ' + lvl_str +
                ' отработан (' + op + ')</div>')
    if lvl_state == "expired":
        return ('<div class="lvl-line off">уровень ' + lvl_str +
                ' снят — цена за A</div>')
    wait_str = fmt_px(abs(price - level), decimals)
    return ('<div class="lvl-line">уровень ' + lvl_str +
            ' · ждать ' + wait_str + '</div>')


def html_desk(ladder, src_label, zone_card, lvl_line) -> str:
    return (
        '<div class="desk">' + ladder +
        '<div class="desk-side"><span class="src-tag">' + str(src_label) + '</span>' +
        zone_card + lvl_line + '</div></div>'
    )


def html_hit_banner(direction, price, level, move, comment, decimals) -> str:
    mv = move_tag_html(move)
    cmt = (' · 💬 <i>' + str(comment) + '</i>') if comment else ""
    p_str = fmt_px(price, decimals)
    l_str = fmt_px(level, decimals)
    if direction == "BULL":
        txt = ("BULL: цена " + p_str + " ≤ уровень покупок " + l_str + mv + cmt +
               " — сигнал (покупка Call / продажа Put)")
    else:
        txt = ("BEAR: цена " + p_str + " ≥ уровень продаж " + l_str + mv + cmt +
               " — сигнал (покупка Put / продажа Call)")
    return ('<div class="hit-banner"><span class="b">' + BELL +
            '</span><span>' + txt + '</span></div>')


def html_sum_row(x) -> str:
    zn = ZONE_EMOJI.get(x.get("zone"), "▫️")
    em = DIR_EMOJI.get(x.get("dir"), "")
    mv = move_tag_html(x.get("move"))
    act = x.get("act", "—")
    tk = str(x.get("ticker", ""))
    cat = str(x.get("category", ""))
    state = x.get("state")

    mark = ""
    if state == "reached":
        mark = '<span class="bell">' + BELL + ' ' + fmt_px(x.get("level"), 2) + '</span>'
    elif state == "expired":
        mark = '<span class="off">снят</span>'

    hot = " hot" if state == "reached" else ""
    hint = (tk + ' · ' + str(x.get("dir")) + ' · A ' + fmt_px(x.get("a"), 2) +
            ' / B ' + fmt_px(x.get("b"), 2))

    return (
        '<div class="sum-row' + hot + '" title="' + hint + '">'
        '<span class="tk">' + em + ' ' + tk + '</span>'
        '<span class="cat">' + cat + '</span>' + mv +
        '<span class="zn">' + str(zn) + '</span>'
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
        buy_v = s.get("buy_level")
        sell_v = s.get("sell_level")
        bl = fmt_px(buy_v, decimals) if buy_v is not None else "—"
        sl = fmt_px(sell_v, decimals) if sell_v is not None else "—"
        mv = move_tag_html(s.get("move"))
        cmt = (' · 💬 <i>' + str(s.get("comment")) + '</i>') if s.get("comment") else ""
        dir_val = s.get("dir") or "—"
        rows.append(
            '<div class="ref-row"><b>' + cls + ' ' + str(dir_val) + '</b> '
            'A ' + a_t + ' · B ' + b_t + ' · ур.п ' + bl + ' · ур.с ' + sl + mv + cmt + '</div>'
        )
    return '<div class="ref">' + "".join(rows) + '</div>'


def html_empty_ladder() -> str:
    return (
        '<div class="ladder" style="align-items:center;justify-content:center;">'
        '<span style="font-size:.62rem;color:#5A6577;font-family:var(--mono);'
        'text-align:center;">Задайте A и B<br>в боковом меню</span></div>'
    )


def html_empty_zone_card() -> str:
    return ('<div class="zone-card z0"><span class="zn">—</span>'
            '<span class="zl">зона не определена</span></div>')


# ============================ САЙДБАР ============================

def render_sidebar(deposit, sheet_deposit, risk_pct, margin_util,
                   tariff_found, resolved_tariff, tariff_name_raw,
                   comm_pct_buy, comm_min_buy, comm_pct_sell,
                   summary_all, hot_count, setups, ticker, dec,
                   prices, sheet_meta, commission_meta, fut_ts):
    """Отрисовка сайдбара. Возвращает (deposit, risk_pct, margin_util, point_a, point_b)."""
    with st.sidebar:
        st.header("Депозит и риск на сделку")
        st.markdown("База для расчёта объёма позиции и денежного риска.")
        deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(deposit),
                                  step=1000.0, format="%.2f", key="deposit_input")
        st.markdown(
            '<div class="ref"><div class="ref-row">Таблица&nbsp;B1: <b>' +
            fmt_n(sheet_deposit, 2) + '</b> руб.</div></div>',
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
                '<div class="ref-row">комиссия: ' + fmt_n(comm_pct_buy, 3) +
                '% · мин. ' + fmt_n(comm_min_buy, 2) + ' ₽</div></div>',
                unsafe_allow_html=True)
        elif tariff_name_raw:
            st.markdown(
                '<div class="ref"><div class="ref-row" style="color:#B01B1B;">Тариф «' +
                str(tariff_name_raw) + '» не найден</div>'
                '<div class="ref-row">используется дефолт</div></div>',
                unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="ref"><div class="ref-row" style="color:#5A6577;">'
                'E1 не заполнен — дефолт</div></div>',
                unsafe_allow_html=True)
        st.divider()

        st.header("Сводка по активам")
        st.markdown("🟩 BULL · 🟥 BEAR · зона · вид сделки · 🔔 сигнал.")
        badge_class = "badge hot" if hot_count else "badge"
        n_assets = len({x.get("ticker") for x in summary_all})
        st.markdown(
            '<div class="sum-head"><span class="badge">' + str(n_assets) + ' активов</span>'
            '<span class="' + badge_class + '">' + BELL + ' ' + str(hot_count) +
            ' сработало</span></div>',
            unsafe_allow_html=True)

        fcol2, scol2 = st.columns([1, 1], gap="small")
        only_hot = fcol2.checkbox("Только уровни", key="sum_only_hot")
        sort_mode = scol2.selectbox("Сортировка", ["По сигналу", "По уровню", "По тикеру"],
                                    key="sum_sort", label_visibility="collapsed")
        items = [x for x in summary_all if x.get("state") == "reached"] if only_hot else summary_all
        items = sort_summary(items, sort_mode)
        if items:
            rows_html = "".join(html_sum_row(x) for x in items)
            st.markdown('<div class="sum">' + rows_html + '</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="sum"><div class="sum-empty">Нет данных</div></div>',
                        unsafe_allow_html=True)
        st.divider()

        st.header("Зоны риска A-B")
        st.markdown("Зона 1 у A — вход, зона 2 — объём ×0.5, зона 3 у B — запрет.")
        if setups:
            st.markdown('<div class="lbl">Загрузить сетап (A/B)</div>', unsafe_allow_html=True)
            acols = st.columns(min(3, len(setups)), gap="small")
            for i, s in enumerate(setups[:3]):
                dir_label = "🟩 BULL" if s.get("dir") == "BULL" else "🟥 BEAR"
                a_val = s.get("a")
                label = dir_label + " " + fmt_px(a_val, dec)
                btn_key = "apply_ab_" + str(ticker) + "_" + str(i)
                if acols[i].button(label, key=btn_key, use_container_width=True):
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
        clock_str = fmt_clock(fut_ts)
        st.markdown(
            '<div class="meta-note">котировки ' + clock_str + ' · ' +
            sheet_note + ' · ' + comm_note + '</div>',
            unsafe_allow_html=True)
        sheet_err = sheet_meta.get("error")
        if sheet_err:
            st.caption("Таблица: " + str(sheet_err))

    return deposit, risk_pct, margin_util, point_a, point_b
