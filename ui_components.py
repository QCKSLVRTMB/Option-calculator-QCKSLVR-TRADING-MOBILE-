# ui_components.py — UI компоненты (лестница, карточки, сайдбар)
import streamlit as st
from utils import (fmt_px, fmt_n, fmt_clock, BELL, ZONE_EMOJI,
                   level_state, determine_zone, zone_ladder_html,
                   sort_summary, get_option_strategy, move_tag_html,
                   DIR_EMOJI, build_summary)

def html_app_title(level_cells: int) -> str:
    return (
        '<div class="app-title"><div style="flex:1;min-width:0;">'
        '<h1>Калькулятор опционов QCKSLVR TRADING</h1>'
        '<div class="sub">MOEX OPTIONS · RISK DESK · ZONES A/B</div></div>'
        f'<div class="pulse">уровни <b>{level_cells}</b></div></div>'
    )

def html_strip(price: str, ticker: str, category: str) -> str:
    return (
        '<div class="strip">'
        f'<div class="cell"><span class="k">Цена</span><span class="v">{price}</span></div>'
        f'<div class="cell"><span class="k">