import streamlit as st
import streamlit.components.v1 as components
import requests
import urllib3
import pandas as pd
import numpy as np
import json
import math
import re
import uuid
import time
import hashlib
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path
from datetime import datetime, date, timedelta
from io import BytesIO
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# 🔧 Отключаем предупреждения SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(
    page_title="MOEX Options & Black-Scholes",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "cache_cleared_v8" not in st.session_state:
    st.cache_data.clear()
    st.session_state["cache_cleared_v8"] = True

# ==================================================================
# ==================== МОБИЛЬНЫЙ CSS ===============================
# ==================================================================
st.markdown("""
<style>
:root{
--ink:#0B1220; --ink2:#16233A; --muted:#5A6577; --warm:#6B6459;
--paper:#F2F5FA; --surface:#FFFFFF; --surface2:#E9EEF6; --line:#D3DCEA;
--long:#0E9F6E; --long-deep:#046C4E; --long-soft:#E1F5EE;
--short:#E02424; --short-deep:#B01B1B; --short-soft:#FDE7E7;
--warn:#C2740A; --warn-soft:#FDF1D8;
--info:#1D4ED8; --info-soft:#E3E9FE;
--zl:#7C3AED; --zl-soft:#F3E8FF;
--mono:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace;
}
html,body,[class*="css"]{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;}
html, body { scroll-padding-top: 1.5rem; }
.stApp{background:radial-gradient(1100px 420px at 12% -8%, #E6EDFB 0%, rgba(230,237,251,0) 62%),radial-gradient(760px 380px at 104% 4%, #E4F5EE 0%, rgba(228,245,238,0) 58%),var(--paper);}
.block-container{padding-top:1.4rem;padding-bottom:1.1rem;max-width:1200px;}
#MainMenu,footer{visibility:hidden;}
header[data-testid="stHeader"]{display:none;}

/* Заголовок приложения */
.app-title{display:flex;align-items:center;justify-content:space-between;gap:10px;background:linear-gradient(104deg,var(--ink) 0%,var(--ink2) 46%,#22357A 100%);color:#fff;border-radius:10px;padding:8px 12px;margin-bottom:9px;box-shadow:0 6px 18px -10px rgba(11,18,32,.75);}
.app-title-main{flex:1;min-width:0;}
.app-title h1{font-size:.95rem;font-weight:700;margin:0;letter-spacing:.2px;}
.app-title .sub{font-size:.63rem;color:#9FB2D8;font-family:var(--mono);letter-spacing:.4px;}
.app-title .pulse{font-size:.63rem;font-family:var(--mono);background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.20);border-radius:999px;padding:2px 8px;color:#DCE6FF;white-space:nowrap;flex-shrink:0;}
.app-title .pulse b{color:#FFD27A;}

/* Вкладки */
div[data-testid="stTabs"] > div:first-child{overflow-x:auto!important;flex-wrap:nowrap!important;scrollbar-width:none;gap:1px;padding-bottom:1px;}
div[data-testid="stTabs"] > div:first-child::-webkit-scrollbar{display:none;}
div[data-testid="stTabs"] button[role="tab"]{padding:4px 6px!important;font-size:.68rem!important;white-space:nowrap;min-height:28px;line-height:1.1;}

/* Колонки / поля / кнопки */
div[data-testid="stHorizontalBlock"]{gap:.25rem!important;}
div[data-testid="stTextInput"] input,div[data-testid="stNumberInput"] input,div[data-testid="stSelectbox"] div[data-baseweb="select"]>div,div[data-testid="stDateInput"] input{font-size:14px!important;min-height:30px!important;padding:2px 6px!important;}
div[data-testid="stNumberInput"] button{min-height:30px!important;padding:0 4px!important;}
div[data-testid="stButton"]>button,div[data-testid="stDownloadButton"]>button,div[data-testid="stFormSubmitButton"]>button,div[data-testid="stPopover"]>button{min-height:30px!important;font-size:.75rem!important;padding:2px 8px!important;border-radius:8px;font-weight:600;}
div[data-testid="stMetric"]>div{padding:3px 5px!important;}
div[data-testid="stMetricValue"]{font-size:.9rem!important;}
div[data-testid="stMetricLabel"]{font-size:.62rem!important;}
details{margin-bottom:.2rem;}
div[data-testid="stExpander"]>details>summary{padding:4px 8px!important;font-size:.78rem;min-height:30px;}

/* Центрирование ячеек */
div[data-testid="stDataEditor"] td,div[data-testid="stDataEditor"] th,div[data-testid="stDataFrame"] td,div[data-testid="stDataFrame"] th,div[data-testid="stDataEditor"] [role="gridcell"],div[data-testid="stDataFrame"] [role="gridcell"]{text-align:center!important;justify-content:center!important;}
div[data-testid="stDataEditor"] td input,div[data-testid="stDataEditor"] [role="gridcell"] input{text-align:center!important;}

/* Форма */
[data-testid="stForm"]{border:1px solid var(--line)!important;border-radius:10px!important;padding:6px 8px!important;}
[data-testid="stForm"] label{font-size:.68rem!important;margin-bottom:1px!important;}

/* Сайдбар */
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#FFFFFF 0%,#F5F8FD 100%);border-right:1px solid var(--line);}
section[data-testid="stSidebar"] h2{font-size:.86rem!important;font-weight:700;color:var(--ink);margin:.2rem 0 .1rem!important;padding:0!important;}
section[data-testid="stSidebar"] h2::before{content:"";display:inline-block;width:3px;height:12px;background:linear-gradient(180deg,var(--info),var(--long));border-radius:2px;margin-right:7px;vertical-align:-1px;}
section[data-testid="stSidebar"] p{font-size:.7rem;color:var(--muted);margin-bottom:.45rem;}
section[data-testid="stSidebar"] hr{margin:.55rem 0;border-color:var(--line);}
.lbl{font-size:.6rem;font-weight:700;letter-spacing:.7px;text-transform:uppercase;color:var(--muted);margin:6px 0 3px;}
.ref{background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:5px 8px;margin:4px 0 6px;}
.ref-row{font-family:var(--mono);font-size:.68rem;color:var(--ink2);padding:2px 0;border-bottom:1px dashed var(--line);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.ref-row:last-child{border-bottom:none;}

/* Лестница зон */
.desk{display:grid;grid-template-columns:146px 1fr;gap:10px;align-items:stretch;margin-bottom:8px;}
.ladder{display:flex;gap:6px;height:126px;background:var(--surface);border:1px solid var(--line);border-radius:9px;padding:8px 8px 8px 9px;}
.lad-bar{position:relative;width:34px;flex:0 0 34px;border-radius:5px;overflow:hidden;background:var(--surface2);box-shadow:inset 0 0 0 1px rgba(11,18,32,.07);}
.lad-band{position:absolute;left:0;right:0;display:flex;align-items:center;justify-content:center;}
.lad-band i{font-style:normal;font-size:.58rem;font-weight:700;font-family:var(--mono);opacity:.72;}
.lad-band.z1{background:linear-gradient(180deg,#BFE9DA,#8FD9BF);color:var(--long-deep);}
.lad-band.z2{background:linear-gradient(180deg,#FBE3B4,#F7D08A);color:#8A5308;}
.lad-band.z3{background:linear-gradient(180deg,#F6BDBD,#EFA0A0);color:var(--short-deep);}
.lad-price{position:absolute;left:-3px;right:-3px;height:0;border-top:2px solid var(--ink);transform:translateY(-1px);z-index:4;filter:drop-shadow(0 0 3px rgba(11,18,32,.45));}
.lad-price .dot{position:absolute;left:-1px;top:-4px;width:7px;height:7px;background:var(--ink);transform:rotate(45deg);border-radius:1px;}
.lad-price.oor{border-top-style:dashed;opacity:.55;}
.lad-level{position:absolute;left:0;right:0;height:0;border-top:2px dashed var(--warn);transform:translateY(-1px);z-index:3;}
.lad-level span{position:absolute;right:-2px;top:-8px;font-size:.55rem;line-height:1;}
.lad-level.hit{border-top-color:#8A5308;border-top-style:solid;}
.lad-level.off{opacity:.32;}
.lad-axis{position:relative;flex:1;min-width:0;}
.lad-tick{position:absolute;left:0;transform:translateY(-50%);font-family:var(--mono);font-size:.6rem;color:var(--muted);white-space:nowrap;font-variant-numeric:tabular-nums;}
.lad-tick.end{color:var(--ink);font-weight:600;}
.lad-tick.end b{color:var(--info);}
.ladder.is-short .lad-tick.end b{color:var(--short-deep);}
.desk-side{display:flex;flex-direction:column;gap:6px;min-width:0;}
.zone-card{border-radius:9px;padding:7px 10px;border:1px solid var(--line);background:var(--surface);flex:1;display:flex;flex-direction:column;justify-content:center;gap:2px;}
.zone-card .zn{font-size:1.02rem;font-weight:700;font-family:var(--mono);line-height:1.1;}
.zone-card .zl{font-size:.68rem;color:var(--muted);}
.zone-card.z1{background:linear-gradient(100deg,var(--long-soft),#F6FCF9);border-color:#A9DFCB;}
.zone-card.z1 .zn{color:var(--long-deep);}
.zone-card.z2{background:linear-gradient(100deg,var(--warn-soft),#FFFBF2);border-color:#EBC98A;}
.zone-card.z2 .zn{color:#8A5308;}
.zone-card.z3{background:linear-gradient(100deg,var(--short-soft),#FFF7F7);border-color:#EFB3B3;}
.zone-card.z3 .zn{color:var(--short-deep);}
.zone-card.z0 .zn{color:var(--muted);}
.meta-note{font-family:var(--mono);font-size:.6rem;color:var(--warm);margin-top:4px;}

/* Сводка */
.sum-head{display:flex;gap:5px;align-items:center;margin:2px 0 4px;flex-wrap:wrap;}
.badge{font-family:var(--mono);font-size:.62rem;font-weight:700;border-radius:999px;padding:2px 8px;background:var(--surface2);color:var(--ink2);border:1px solid var(--line);}
.badge.hot{background:var(--warn-soft);border-color:#E3B96B;color:#7A4B06;}
.sum{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:3px 5px;max-height:264px;overflow-y:auto;}
.sum-row{display:flex;align-items:center;gap:5px;padding:4px;border-bottom:1px dashed var(--line);font-size:.7rem;line-height:1.15;}
.sum-row:last-child{border-bottom:none;}
.sum-row.hot{background:linear-gradient(96deg,var(--warn-soft),rgba(253,241,216,0));border-radius:5px;border-bottom-color:#EBC98A;}
.sum-row .tk{font-family:var(--mono);font-weight:700;color:var(--ink);letter-spacing:.2px;}
.sum-row .cat{font-family:var(--mono);font-size:.6rem;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0;}
.sum-row .zn{font-size:.72rem;}
.sum-row .bell{font-family:var(--mono);font-size:.6rem;font-weight:700;color:#7A4B06;background:#FBE3B4;border:1px solid #E3B96B;border-radius:4px;padding:0 4px;white-space:nowrap;}
.sum-row .off{font-family:var(--mono);font-size:.58rem;color:var(--muted);background:var(--surface2);border-radius:4px;padding:0 4px;}
.sum-empty{font-size:.68rem;color:var(--muted);padding:6px 4px;font-family:var(--mono);}

/* Мобильная адаптация */
@media (max-width:640px){
.block-container{padding-top:1.2rem!important;padding-bottom:.6rem!important;}
.app-title{flex-direction:column;align-items:stretch;gap:4px;padding:6px 10px;margin-bottom:7px;}
.app-title-main{width:100%;}
.app-title h1{font-size:.78rem;line-height:1.2;}
.app-title .sub{font-size:.55rem;}
.app-title .pulse{align-self:flex-start;font-size:.58rem;padding:2px 7px;}
div[data-testid="stNumberInput"] label{display:none!important;}
div[data-testid="stNumberInput"] input{height:2.15rem!important;font-size:14px!important;}
div[data-testid="stNumberInput"]{min-height:2.15rem!important;}
div[data-testid="stNumberInput"] button{display:none!important;}
div[data-testid="stCheckbox"] label p{font-size:.68rem!important;}
.stRadio>div{flex-direction:row!important;}
.stButton>button{padding:.24rem .4rem!important;font-size:.68rem!important;}
.streamlit-expanderHeader{font-size:.7rem!important;padding:.25rem 0!important;}
.desk{grid-template-columns:132px 1fr;gap:8px;}
.ladder{height:118px;padding:7px;}
.lad-bar{width:30px;flex:0 0 30px;}
.lad-tick{font-size:.56rem;}
}
@media (max-width:360px){
.desk{grid-template-columns:118px 1fr;}
.lad-tick{font-size:.52rem;}
.app-title h1{font-size:.72rem;}
.app-title .sub{font-size:.5rem;}
.app-title .pulse{font-size:.52rem;padding:1px 6px;}
}
</style>
""", unsafe_allow_html=True)

# ==================================================================
# ==================== PLOTLY CONFIG ===============================
# ==================================================================
_PLOTLY_STATIC_CONFIG = {
    'staticPlot': True, 'displayModeBar': False, 'displaylogo': False,
    'scrollZoom': False, 'doubleClick': False, 'showTips': False, 'responsive': True,
}
_PLOTLY_HOVER_CONFIG = {
    'staticPlot': False, 'displayModeBar': False, 'displaylogo': False,
    'scrollZoom': False, 'doubleClick': False, 'showTips': False, 'responsive': True,
}

# ==================================================================
# ==================== КОНСТАНТЫ ===================================
# ==================================================================
API_BASE_URL = "https://iss.moex.com/iss/apps/option-calc/v1"
ASSET_TYPE_MAP = {
    'Фьючерс': 'futures', 'Акция': 'share', 'Валюта': 'currency',
    'Товар': 'commodity', 'Индекс': 'index',
}
DEFAULT_COMM_OPTIONS_PCT = 3.0
DEFAULT_COMM_OPTIONS_MIN = 0.02
DEFAULT_COMM_FUTURES_PCT = 0.1
DEFAULT_COMM_STOCKS_PCT  = 0.3
HTML_PLACEHOLDER = "/*__INJECT_PLACEHOLDER__*/{}"
SHEET_ID = "1cHQnG1M7gQI5BpL9W0ijWgK-AI38NleQW_DOxccLDm0"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
COMMISSIONS_URL = (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq"
                   f"?tqx=out:csv&sheet=%D0%9A%D0%BE%D0%BC%D0%B8%D1%81%D1%81%D0%B8%D0%B8")
COMMISSIONS_OPT_URL = (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq"
                       f"?tqx=out:csv&sheet=%D0%9A%D0%BE%D0%BC%D0%B8%D1%81%D1%81%D0%B8%D0%B8%20%D0%BE%D0%BF%D1%86%D0%B8%D0%BE%D0%BD%D0%BE%D0%B2")

# 🔧 Маппинг акций на фьючерсы для опционов
_SHARE_TO_FUTURE_ALIAS = {
    "GAZP": "GAZR", "SBER": "SBRF", "SBERP": "SBPR",
    "MTSS": "MTSI", "SNGS": "SNGR", "SNGSP": "SNGP", "TRNFP": "TRNF",
}

# 🔧 Маппинг UI категорий к типам ISS
_UI_TO_ASSET_TYPES = {
    "Акция":   [("share",     None)],
    "Фьючерс": [("futures",   None)],
    "Индекс":  [("index",     None), ("futures", "index")],
    "Валюта":  [("currency",  None), ("futures", "currency")],
    "Товар":   [("commodity", None), ("futures", "commodity")],
}

MOEX_INSTRUMENTS = {
    "Индексы": {
        "RTS": ("Индекс", "Индекс РТС"), "MIX": ("Индекс", "Индекс МосБиржи"),
        "RVI": ("Индекс", "Индекс волатильности RVI"), "MOEXCNY": ("Индекс", "Индекс МосБиржи в юанях"),
        "RGBI": ("Индекс", "Индекс RGBI"),
    },
    "Акции": {
        "GAZP": ("Акция", "Газпром"), "SBER": ("Акция", "Сбербанк о.с."),
        "SBERP": ("Акция", "Сбербанк п.с."), "LKOH": ("Акция", "ЛУКОЙЛ"),
        "ROSN": ("Акция", "Роснефть"), "NOTK": ("Акция", "НОВАТЭК"),
        "TATN": ("Акция", "Татнефть о.с."), "SNGSP": ("Акция", "Сургутнефтегаз п.с."),
        "MTSS": ("Акция", "МТС"), "MGNT": ("Акция", "Магнит"), "GMKN": ("Акция", "Норникель"),
        "NLMK": ("Акция", "НЛМК"), "CHMF": ("Акция", "Северсталь"), "ALRS": ("Акция", "АЛРОСА"),
        "VTBR": ("Акция", "ВТБ"), "MOEX": ("Акция", "Московская Биржа"),
        "PLZL": ("Акция", "Полюс"), "YDEX": ("Акция", "Яндекс"),
    },
    "Фьючерсы": {
        "Si": ("Фьючерс", "USD/RUB"), "Eu": ("Фьючерс", "EUR/RUB"),
        "CNY": ("Фьючерс", "CNY/RUB"), "BR": ("Фьючерс", "Brent"),
        "GOLD": ("Фьючерс", "Золото"), "RTS": ("Фьючерс", "Индекс РТС"),
        "MIX": ("Фьючерс", "Индекс МосБиржи"),
    },
    "Валюты": {"Si": ("Валюта", "USD/RUB"), "Eu": ("Валюта", "EUR/RUB"), "CNY": ("Валюта", "CNY/RUB")},
    "Товары": {"BR": ("Товар", "Brent"), "GOLD": ("Товар", "Золото")},
}

BELL = "🔔"
ZONE_EMOJI = {1: "1️⃣", 2: "2️⃣", 3: "3️⃣"}
ZONE_LABEL = {1: ("Зона 1", "оптимальная"), 2: ("Зона 2", "повышенный риск"),
              3: ("Зона 3", "высокий риск")}

# ==================================================================
# ==================== HTTP-КЛИЕНТ ISS =============================
# ==================================================================
@st.cache_resource(show_spinner=False)
def _make_iss_session():
    s = requests.Session()
    s.verify = False  # 🔧 Отключаем проверку SSL
    retry = Retry(total=3, backoff_factor=0.6,
                  status_forcelist=[429, 500, 502, 503, 504],
                  allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry, pool_connections=8, pool_maxsize=8)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.headers.update({"User-Agent": "MOEX-Options-Calc/1.0",
                      "Accept": "application/json, */*"})
    return s

_ISS_SESSION = _make_iss_session()

def iss_get(url, params=None, timeout=20):
    for attempt in range(3):
        try:
            r = _ISS_SESSION.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException:
            if attempt == 2:
                return None
            time.sleep(0.7 * (attempt + 1))
    return None

def iss_get_json(url, params=None, timeout=20):
    r = iss_get(url, params=params, timeout=timeout)
    if r is None:
        return None
    try:
        return r.json()
    except Exception:
        return None

# ==================================================================
# ==================== УМНЫЙ РЕЗОЛВЕР КОДОВ ========================
# ==================================================================
_OPTION_CALC_ASSETS = None
_OPTION_CALC_ASSETS_TS = 0.0

def _load_option_calc_assets():
    global _OPTION_CALC_ASSETS, _OPTION_CALC_ASSETS_TS
    now = time.time()
    if _OPTION_CALC_ASSETS is not None and (now - _OPTION_CALC_ASSETS_TS) < 21600:
        return _OPTION_CALC_ASSETS
    data = iss_get_json(f"{API_BASE_URL}/assets", timeout=15)
    if isinstance(data, list):
        _OPTION_CALC_ASSETS = data
        _OPTION_CALC_ASSETS_TS = now
        return _OPTION_CALC_ASSETS or []
    _OPTION_CALC_ASSETS = None
    _OPTION_CALC_ASSETS_TS = 0.0
    return []

def resolve_option_calc_code(asset_input: str, asset_type_ui: str):
    ticker = (asset_input or "").strip().upper()
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, "futures")
    if not ticker:
        return ticker, moex_type
    if asset_type_ui == "Индекс" and ticker == "RTSI":
        ticker = "RTS"
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(ticker)
        if alias:
            ticker = alias
    assets = _load_option_calc_assets()
    if assets:
        wanted = _UI_TO_ASSET_TYPES.get(asset_type_ui, [(moex_type, None)])
        supported = {(a.get("asset_code"), a.get("asset_type"), a.get("asset_subtype")) for a in assets}
        for atype, sub in wanted:
            if (ticker, atype, sub) in supported:
                return ticker, atype
        for atype, _sub in wanted:
            for a in assets:
                if a.get("asset_code") == ticker and a.get("asset_type") == atype:
                    return ticker, atype
    return ticker, moex_type

def _asset_code_candidates(asset: str, asset_type_ui: str):
    s_upper = (asset or "").strip().upper()
    code, _ = resolve_option_calc_code(asset, asset_type_ui)
    cands = [code] if code else []
    if s_upper and s_upper not in cands:
        cands.append(s_upper)
    if asset_type_ui == "Фьючерс":
        alias = _SHARE_TO_FUTURE_ALIAS.get(s_upper)
        if alias and alias not in cands:
            cands.append(alias)
    return cands or [s_upper]

def resolve_canonical_asset_code(user_input: str, asset_type_ui: str = None) -> str:
    if not user_input:
        return user_input
    s = user_input.strip()
    if not s:
        return s
    s_upper = s.upper()
    if asset_type_ui and asset_type_ui in MOEX_INSTRUMENTS:
        for code in MOEX_INSTRUMENTS[asset_type_ui].keys():
            if code.upper() == s_upper:
                return code
        return s_upper
    for cat_items in MOEX_INSTRUMENTS.values():
        for code in cat_items.keys():
            if code.upper() == s_upper:
                return code
    return s_upper

# ==================================================================
# ==================== УТИЛИТЫ =====================================
# ==================================================================
def parse_number(val) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "—", "-"}:
        return None
    s = re.sub(r"[^\d,.\-+]", "", s)
    if not s or s in {"-", "+", ".", ","}:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None

def normalize_move(val) -> str | None:
    if val is None:
        return None
    s = str(val).strip().lower()
    if not s or s in {"nan", "none", "—", "-", "нет"}:
        return None
    if "зигзаг" in s or "zigzag" in s:
        return "Зигзаг"
    if "тенденц" in s or "trend" in s:
        return "Тенденция"
    if "волн" in s or "wave" in s:
        return "Волна"
    return None

def fmt_px(v, decimals: int = 2) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    d = max(0, min(int(decimals), 8))
    return f"{v:.{d}f}".replace(".", ",")

def fmt_n(v, decimals: int = 0) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    d = max(0, min(int(decimals), 6))
    s = f"{v:.{d}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")

def fmt_clock(ts: float | None) -> str:
    if not ts:
        return "—"
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")

def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())

def _get_engine_market(asset_type_ui: str):
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        return "futures", "forts"
    if asset_type_ui == "Индекс":
        return "stock", "index"
    return "stock", "shares"

def resolve_underlying_secid(asset_code: str, asset_type_ui: str):
    if asset_type_ui == "Акция":
        return asset_code.upper()
    if asset_type_ui == "Индекс":
        idx_map = {"RTS": "RTSI", "MIX": "IMOEX"}
        return idx_map.get(asset_code.upper(), asset_code.upper())
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        url = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
        data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities"}, timeout=20)
        if data is None:
            return None
        try:
            cols = data["securities"]["columns"]
            rows = data["securities"]["data"]
            df = pd.DataFrame(rows, columns=cols)
            if "ASSETCODE" not in df.columns:
                return None
            df = df[df["ASSETCODE"] == asset_code.upper()]
            if df.empty:
                return None
            today_str = date.today().isoformat()
            if "LASTTRADEDATE" in df.columns:
                df_live = df[df["LASTTRADEDATE"] >= today_str]
                df = df_live if not df_live.empty else df
                df = df.dropna(subset=["LASTTRADEDATE"]).sort_values("LASTTRADEDATE")
            return df.iloc[0]["SECID"] if not df.empty else None
        except Exception:
            return None
    return asset_code.upper()

# ==================================================================
# ==================== ЗОНЫ A/B (BULL/BEAR) ========================
# ==================================================================
def zone_bands(a: float, b: float) -> tuple[float, float]:
    p1 = a + (b - a) / 3.0
    p2 = a + 2.0 * (b - a) / 3.0
    return p1, p2

def determine_zone(price, a, b) -> tuple[int | None, dict | None]:
    if price is None or a is None or b is None or a == b:
        return None, None
    p1, p2 = zone_bands(a, b)
    lo, hi = min(a, b), max(a, b)
    info = {"a": a, "b": b, "p1": p1, "p2": p2, "lo": lo, "hi": hi,
            "dir": "BULL" if a < b else "BEAR"}
    if price < lo or price > hi:
        info["outside"] = "below" if price < lo else "above"
        return None, info
    info["outside"] = None
    if a < b:
        z = 1 if price <= p1 else (2 if price <= p2 else 3)
    else:
        z = 1 if price >= p1 else (2 if price >= p2 else 3)
    return z, info

def get_option_strategy(zone: int, direction: str) -> str:
    if direction == "BULL":
        if zone == 1:
            return "Покупка Call / Продажа Put"
        elif zone == 2:
            return "Покупка Call (×0.5) / Продажа Put (×0.5)"
        else:
            return "Запрет входа (зона 3)"
    else:
        if zone == 1:
            return "Продажа Call / Покупка Put"
        elif zone == 2:
            return "Продажа Call (×0.5) / Покупка Put (×0.5)"
        else:
            return "Запрет входа (зона 3)"
    return "—"

def level_state(price, setup: dict) -> str:
    lvl, a, d = setup.get("level"), setup.get("a"), setup.get("dir")
    if price is None or lvl is None or a is None or d is None:
        return "none"
    if d == "BULL":
        if price < a:
            return "expired"
        return "reached" if price <= lvl else "armed"
    if price > a:
        return "expired"
    return "reached" if price >= lvl else "armed"

def zone_ladder_html(info: dict, price: float, level, lvl_state: str, decimals: int) -> str:
    lo, hi = info["lo"], info["hi"]
    span = hi - lo
    if span <= 0:
        return ""
    def y(v: float) -> float:
        return max(0.0, min(100.0, (hi - v) / span * 100.0))
    a, b, p1, p2 = info["a"], info["b"], info["p1"], info["p2"]
    bull = a < b
    def band(v_from, v_to, z):
        top = y(max(v_from, v_to)); bot = y(min(v_from, v_to))
        return f'<div class="lad-band z{z}" style="top:{top:.3f}%;height:{max(bot - top, 0):.3f}%"><i>{z}</i></div>'
    bands = band(a, p1, 1) + band(p1, p2, 2) + band(p2, b, 3)
    oor = info.get("outside") is not None
    price_line = f'<div class="lad-price{" oor" if oor else ""}" style="top:{y(price):.3f}%"><span class="dot"></span></div>'
    level_line = ""
    if level is not None and lo <= level <= hi:
        cls = "hit" if lvl_state == "reached" else ("off" if lvl_state == "expired" else "")
        level_line = f'<div class="lad-level {cls}" style="top:{y(level):.3f}%"><span>{BELL if lvl_state == "reached" else ""}</span></div>'
    top_label = "B" if bull else "A"
    bot_label = "A" if bull else "B"
    mid_hi_v, mid_lo_v = (p2, p1) if bull else (p1, p2)
    axis = (
        f'<div class="lad-tick end" style="top:{y(hi):.3f}%"><b>{top_label}</b> {fmt_px(hi, decimals)}</div>'
        f'<div class="lad-tick" style="top:{y(mid_hi_v):.3f}%">{fmt_px(mid_hi_v, decimals)}</div>'
        f'<div class="lad-tick" style="top:{y(mid_lo_v):.3f}%">{fmt_px(mid_lo_v, decimals)}</div>'
        f'<div class="lad-tick end" style="top:{y(lo):.3f}%"><b>{bot_label}</b> {fmt_px(lo, decimals)}</div>'
    )
    return f'<div class="ladder{" is-short" if not bull else ""}"><div class="lad-bar">{bands}{level_line}{price_line}</div><div class="lad-axis">{axis}</div></div>'

def build_summary(tmap: dict, prices: dict) -> list[dict]:
    out = []
    for t, setups in tmap.items():
        price = prices.get(t)
        for s in setups:
            if s.get("dir") is None:
                continue
            z, info = determine_zone(price, s["a"], s["b"])
            out.append({
                "ticker": t, "category": s.get("category", ""),
                "dir": s["dir"], "zone": z,
                "outside": (info or {}).get("outside"),
                "price": price, "decimals": 2,
                "level": s.get("buy_level") if s.get("dir") == "BULL" else s.get("sell_level"),
                "state": level_state(price, {
                    "level": s.get("buy_level") if s.get("dir") == "BULL" else s.get("sell_level"),
                    "a": s["a"], "dir": s["dir"]
                }),
                "a": s["a"], "b": s["b"], "move": s.get("move"),
            })
    return out

def sort_summary(items: list[dict], mode: str) -> list[dict]:
    rank = {"reached": 0, "armed": 1, "none": 2, "expired": 3}
    if mode == "По тикеру":
        return sorted(items, key=lambda x: (x["ticker"], x["dir"]))
    if mode == "По уровню":
        def _lvl_key(x):
            if x["state"] == "reached":
                return (0, 0.0, x["ticker"])
            if x["state"] == "armed" and x.get("level") is not None and x.get("price"):
                return (1, abs(x["price"] - x["level"]), x["ticker"])
            return (2, float("inf"), x["ticker"])
        return sorted(items, key=_lvl_key)
    return sorted(items, key=lambda x: (rank.get(x["state"], 9), x["zone"] is None,
                                        x["zone"] or 9, x["ticker"], x["dir"]))

# ==================================================================
# ==================== КОМИССИИ ====================================
# ==================================================================
def calc_commission(premium, instrument_type="Опцион",
                    min_comm_options=0.02, comm_options_pct=3.0,
                    comm_futures_pct=0.1, comm_stocks_pct=0.3):
    if premium is None or premium <= 0:
        return 0.0
    t = (instrument_type or "").strip().lower()
    if t in ("опцион", "option"):
        return max((comm_options_pct / 100.0) * premium, min_comm_options)
    if t in ("фьючерс", "futures"):
        return (comm_futures_pct / 100.0) * premium
    if t in ("акция", "stock", "share", "облигация", "etf", "bond"):
        return (comm_stocks_pct / 100.0) * premium
    return 0.0

def resolve_commission(tariff_name: str, book: dict, default_pct: float, default_min: float) -> tuple[float, float, str, bool]:
    if not tariff_name:
        return default_pct, default_min, "", False
    if tariff_name in book:
        rec = book[tariff_name]
        return rec["pct"], rec["min"], tariff_name, True
    key = tariff_name.lower()
    for name, rec in book.items():
        if name.lower() == key:
            return rec["pct"], rec["min"], name, True
    return default_pct, default_min, tariff_name, False

# ==================================================================
# ==================== GOOGLE SHEETS ===============================
# ==================================================================
@st.cache_data(ttl=900, show_spinner=False)
def load_sheet_data() -> tuple[float, dict, dict, str]:
    deposit = 100_000.0
    tmap: dict[str, list[dict]] = {}
    meta = {"ok": False, "error": None, "rows": 0, "ts": time.time(),
            "level_col": False, "move_col": False}
    tariff_name = ""
    try:
        raw = pd.read_csv(SHEET_URL, header=None, dtype=str,
                          keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return deposit, tmap, meta, tariff_name
    if raw.empty:
        meta["error"] = "таблица пуста"
        return deposit, tmap, meta, tariff_name
    if raw.shape[1] > 1:
        v = parse_number(raw.iloc[0, 1])
        if v is not None and v > 0:
            deposit = v
    if raw.shape[1] > 4:
        tariff_name = str(raw.iloc[0, 4]).strip()
        if tariff_name.lower() in {"nan", "none", ""}:
            tariff_name = ""
    hdr = None
    for i in range(min(30, len(raw))):
        if _norm(raw.iloc[i, 0]) in {"тикер", "ticker", "secid"}:
            hdr = i
            break
    if hdr is None:
        meta["error"] = "не найдена строка заголовков «Тикер»"
        meta["ok"] = True
        return deposit, tmap, meta, tariff_name
    names = [_norm(x) for x in raw.iloc[hdr].tolist()]
    def find(pred, default):
        for i, n in enumerate(names):
            if pred(n):
                return i
        return default
    c_t = find(lambda n: n in {"тикер", "ticker", "secid"}, 0)
    c_cat = find(lambda n: "категор" in n or "category" in n, 1)
    c_a = find(lambda n: n in {"a", "точка a", "а"}, 2)
    c_b = find(lambda n: n in {"b", "точка b", "в"}, 3)
    c_buy = find(lambda n: "покуп" in n and "уровень" in n, None)
    c_sell = find(lambda n: "продаж" in n and "уровень" in n, None)
    c_m = find(lambda n: ("движен" in n or "movement" in n or "move" in n
                          or n in {"тип", "type", "движ", "движ."}), None)
    meta["level_col"] = c_buy is not None and c_sell is not None
    meta["move_col"] = c_m is not None
    def cell(row, idx):
        if idx is None or idx >= len(row):
            return None
        return row.iloc[idx]
    for i in range(hdr + 1, len(raw)):
        row = raw.iloc[i]
        t = str(cell(row, c_t) or "").strip().upper()
        if not t or _norm(t) in {"тикер", "ticker", "nan", "итого"}:
            continue
        cat = str(cell(row, c_cat) or "").strip()
        a = parse_number(cell(row, c_a))
        b = parse_number(cell(row, c_b))
        buy_level = parse_number(cell(row, c_buy))
        sell_level = parse_number(cell(row, c_sell))
        move = normalize_move(cell(row, c_m))
        if move == "Зигзаг":
            continue
        if buy_level is None or sell_level is None:
            continue
        d = None
        if a is not None and b is not None and a != b:
            d = "BULL" if a < b else "BEAR"
        setup = {"category": cat, "a": a, "b": b,
                 "buy_level": buy_level, "sell_level": sell_level,
                 "dir": d, "move": move}
        bucket = tmap.setdefault(t, [])
        if setup not in bucket:
            bucket.append(setup)
        meta["rows"] += 1
    meta["ok"] = True
    return deposit, tmap, meta, tariff_name

@st.cache_data(ttl=3600, show_spinner=False)
def load_commissions() -> tuple[dict, dict]:
    book: dict[str, dict] = {}
    meta = {"ok": False, "error": None, "ts": time.time()}
    try:
        raw = pd.read_csv(COMMISSIONS_URL, header=0, dtype=str,
                          keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return book, meta
    if raw.empty or raw.shape[1] < 3:
        meta["error"] = "лист «Комиссии» пуст или < 3 колонок"
        return book, meta
    cols = [str(c).strip().lower() for c in raw.columns]
    def find_col(*variants):
        for v in variants:
            for i, c in enumerate(cols):
                if v in c:
                    return i
        return None
    c_name = find_col("название", "тариф", "name") or 0
    c_broker = find_col("брокер", "broker") or 1
    c_pct = find_col("комиссия", "%", "pct", "rate")
    c_min = find_col("мин", "min")
    if c_pct is None:
        c_pct = 2 if raw.shape[1] > 2 else None
    if c_min is None and raw.shape[1] > 3:
        c_min = 3
    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}:
            continue
        broker = str(row.iloc[c_broker]).strip() if c_broker is not None else ""
        pct = parse_number(row.iloc[c_pct]) if c_pct is not None else None
        mn = parse_number(row.iloc[c_min]) if c_min is not None else None
        if pct is None:
            continue
        book[name] = {"broker": broker, "pct": pct, "min": mn if mn is not None else 0.0}
    meta["ok"] = True
    return book, meta

@st.cache_data(ttl=3600, show_spinner=False)
def load_option_commissions() -> tuple[dict, dict]:
    book: dict[str, dict] = {}
    meta = {"ok": False, "error": None, "ts": time.time()}
    try:
        raw = pd.read_csv(COMMISSIONS_OPT_URL, header=0, dtype=str,
                          keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
        return book, meta
    if raw.empty or raw.shape[1] < 3:
        meta["error"] = "лист «Комиссии опционов» пуст или < 3 колонок"
        return book, meta
    cols = [str(c).strip().lower() for c in raw.columns]
    def find_col(*variants):
        for v in variants:
            for i, c in enumerate(cols):
                if v in c:
                    return i
        return None
    c_name = find_col("название", "тариф", "name") or 0
    c_broker = find_col("брокер", "broker") or 1
    c_pct = find_col("комиссия", "%", "pct", "rate", "прем")
    c_min = find_col("мин", "min")
    if c_pct is None:
        c_pct = 2 if raw.shape[1] > 2 else None
    if c_min is None and raw.shape[1] > 3:
        c_min = 3
    for _, row in raw.iterrows():
        name = str(row.iloc[c_name]).strip()
        if not name or name.lower() in {"nan", "none", ""}:
            continue
        broker = str(row.iloc[c_broker]).strip() if c_broker is not None else ""
        pct = parse_number(row.iloc[c_pct]) if c_pct is not None else None
        mn = parse_number(row.iloc[c_min]) if c_min is not None else None
        if pct is None:
            continue
        book[name] = {"broker": broker, "pct": pct, "min": mn if mn is not None else 20.0}
    meta["ok"] = True
    return book, meta

@st.cache_data(ttl=30, show_spinner=False)
def load_google_sheet_cached(sheet_url: str, cache_buster: int):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(sheet_url, headers=headers, timeout=20, verify=False)
        resp.raise_for_status()
        df = pd.read_excel(BytesIO(resp.content), engine="openpyxl")
        return df, None
    except requests.exceptions.Timeout:
        return pd.DataFrame(), "Таймаут Google Sheets"
    except Exception as e:
        return pd.DataFrame(), f"Ошибка Google Sheets: {e}"

def _normalize_alerts_df(_xls: pd.DataFrame):
    _col_map = {}
    for c in _xls.columns:
        c_str = str(c).strip().lower()
        if "тикер" in c_str:
            _col_map[c] = "Тикер БА"
        elif "категор" in c_str:
            _col_map[c] = "Категория БА"
        elif "покуп" in c_str or "bid" in c_str:
            _col_map[c] = "Уровень покупок"
        elif "продаж" in c_str or "ask" in c_str:
            _col_map[c] = "Уровень продаж"
    _xls = _xls.rename(columns=_col_map)
    required = ["Тикер БА", "Категория БА", "Уровень покупок", "Уровень продаж"]
    missing = [c for c in required if c not in _xls.columns]
    if missing:
        return pd.DataFrame(), f"Нет колонок: {', '.join(missing)}"
    _xls["Уровень покупок"] = pd.to_numeric(_xls["Уровень покупок"], errors="coerce")
    _xls["Уровень продаж"] = pd.to_numeric(_xls["Уровень продаж"], errors="coerce")
    _xls = _xls.dropna(subset=["Тикер БА", "Уровень покупок", "Уровень продаж"])
    return _xls, None

# ==================================================================
# ==================== ДИВИДЕНДЫ ===================================
# ==================================================================
@st.cache_data(ttl=21600, show_spinner=False)
def fetch_dividends_smartlab() -> pd.DataFrame:
    url = "https://smart-lab.ru/dividends/index/order_by_ticker/desc/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=20, verify=False)
        r.raise_for_status()
    except Exception:
        return pd.DataFrame(columns=["ticker", "dividend_rub", "record_date", "stock_price"])
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', r.text, flags=re.DOTALL | re.IGNORECASE)
    records = []
    for row_html in rows:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row_html, flags=re.DOTALL | re.IGNORECASE)
        if len(cells) < 10:
            continue
        clean = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
        ticker = clean[1].upper() if len(clean) > 1 else ""
        if not ticker or not re.match(r'^[A-Z0-9]+$', ticker):
            continue
        try:
            dividend = float(clean[3].replace(",", ".").replace(" ", ""))
        except Exception:
            continue
        date_str = None
        for idx in (7, 6, 8):
            if idx < len(clean) and re.match(r'\d{2}\.\d{2}\.\d{4}', clean[idx]):
                date_str = clean[idx]
                break
        if not date_str:
            continue
        try:
            record_date = datetime.strptime(date_str, "%d.%m.%Y").date()
        except Exception:
            continue
        stock_price = None
        try:
            stock_price = float(clean[9].replace(",", ".").replace(" ", "").replace("₽", ""))
        except Exception:
            pass
        records.append({"ticker": ticker, "dividend_rub": dividend,
                        "record_date": record_date, "stock_price": stock_price})
    return pd.DataFrame(records)

def get_dividend_yield_for_ticker(ticker: str, expiry_str: str):
    df = fetch_dividends_smartlab()
    if df.empty:
        return None, None, None
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    except Exception:
        return None, None, None
    candidates = df[(df["ticker"] == ticker.upper()) & (df["record_date"] <= exp_date)
                    & (df["record_date"] >= date.today())]
    if candidates.empty:
        return None, None, None
    row = candidates.sort_values("record_date").iloc[0]
    div = float(row["dividend_rub"])
    price = row["stock_price"]
    if price is None or price <= 0:
        return None, None, None
    return div / price, float(price), row["record_date"]

# ==================================================================
# ==================== G-КРИВАЯ ОФЗ =================================
# ==================================================================
@st.cache_data(ttl=600, show_spinner=False)
def fetch_g_curve_params():
    url = "https://iss.moex.com/iss/engines/stock/zcyc/securities.json"
    data = iss_get_json(url, timeout=15)
    if data is None:
        return None
    params = data.get('params', {})
    columns, values = params.get('columns', []), params.get('data', [])
    if not columns or not values:
        return None
    df = pd.DataFrame(values, columns=columns)
    row = df.iloc[0]
    try:
        return {'beta0': float(row['B1']), 'beta1': float(row['B2']),
                'beta2': float(row['B3']), 'tau': float(row['T1']),
                'g': [float(row[f'G{i}']) for i in range(1, 10)]}
    except Exception:
        return None

_GC_A = [0.0, 0.4, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0, 21.0]
_GC_B = [0.4, 0.6, 1.0, 1.6, 2.4, 4.0, 6.4, 9.6, 16.0]

def g_curve_yield(t_years: float, p: dict):
    if p is None or t_years <= 0:
        return None
    b0, b1, b2, tau = p['beta0'], p['beta1'], p['beta2'], p['tau']
    g = p['g']
    if tau <= 0:
        tau = 1.0
    exp_term = math.exp(-t_years / tau)
    frac = (1 - exp_term) * tau / t_years
    term4 = 0.0
    for i in range(9):
        if _GC_B[i] != 0:
            term4 += g[i] * math.exp(-((t_years - _GC_A[i]) ** 2) / (_GC_B[i] ** 2))
    raw = b0 + b1 * frac + b2 * (frac - exp_term) + term4
    rate_pct = raw / 10000.0
    if rate_pct < 0.5 or rate_pct > 50:
        rate_pct = raw / 100.0 if raw > 100 else raw
    return rate_pct

def get_risk_free_rate_for_expiry(expiry_str: str, current_str: str = None):
    params = fetch_g_curve_params()
    if params is None:
        return None
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        cur_date = (datetime.strptime(current_str, "%Y-%m-%d").date()
                    if current_str else date.today())
        days = (exp_date - cur_date).days
        if days <= 0:
            return None
        return round(g_curve_yield(days / 365.0, params), 4)
    except Exception:
        return None

# ==================================================================
# ==================== LAST-ЦЕНА БА =================================
# ==================================================================
@st.cache_data(ttl=10, show_spinner=False)
def fetch_last_price_from_iss(secid: str, asset_type_ui: str):
    if not secid:
        return {"last": None, "secid": secid, "source": "—"}
    engine, market = _get_engine_market(asset_type_ui)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "marketdata"}, timeout=15)
    if data is None:
        return {"last": None, "secid": secid, "source": "ошибка"}
    md = data.get("marketdata", {})
    cols, rows = md.get("columns", []), md.get("data", [])
    if not rows or not cols:
        return {"last": None, "secid": secid, "source": "нет данных"}
    rd = dict(zip(cols, rows[0]))
    for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN", "SETTLEPRICE"):
        val = rd.get(key)
        if val and val > 0:
            return {"last": float(val), "secid": secid, "source": key}
    return {"last": None, "secid": secid, "source": "нет цены"}

# ==================================================================
# ==================== ОПЦИОННЫЕ СЕРИИ / ДОСКА =====================
# ==================================================================
def get_asset_code_and_type(asset_input: str, asset_type_ui: str):
    return resolve_option_calc_code(asset_input, asset_type_ui)

@st.cache_data(ttl=300, show_spinner=False)
def fetch_optionseries(asset: str, asset_type_ui: str):
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, 'futures')
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries"
        data = iss_get_json(url, params={'asset_type': moex_type}, timeout=15)
        if data is None:
            continue
        series = []
        if isinstance(data, list):
            for item in data:
                if 'optionseries_code' in item and 'expiration_date' in item:
                    series.append({'code': item['optionseries_code'], 'expiry': item['expiration_date']})
        elif isinstance(data, dict) and 'data' in data:
            for item in data['data']:
                if 'optionseries_code' in item and 'expiration_date' in item:
                    series.append({'code': item['optionseries_code'], 'expiry': item['expiration_date']})
        if series:
            return series
    return []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_all_series_for_asset(asset: str, asset_type_ui: str):
    series = fetch_optionseries(asset, asset_type_ui)
    if not series:
        return []
    return sorted(series, key=lambda x: x.get("expiry", ""))

@st.cache_data(ttl=300, show_spinner=False)
def fetch_series_info(asset: str, asset_type_ui: str, series_code: str):
    moex_type = ASSET_TYPE_MAP.get(asset_type_ui, 'futures')
    data = None
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}"
        r = iss_get(url, params={'asset_type': moex_type}, timeout=15)
        if r is None or r.status_code != 200:
            r = iss_get(url, timeout=15)
        if r is None:
            continue
        try:
            data = r.json()
        except Exception:
            continue
        if data:
            break
    if not data:
        return {}
    translated = {
        "Опционная серия": data.get('optionseries_code', '—'),
        "Базовый актив": data.get('asset_code', '—'),
        "Тип БА": data.get('asset_type', '—'),
        "Тикер": data.get('futures_code', '—'),
        "Тип серии": data.get('series_type', '—'),
        "Дата исполнения": data.get('expiration_date', '—'),
        "Центральный страйк": data.get('central_strike', '—'),
    }
    for side_key, label in (('call', 'Опционы Call'), ('put', 'Опционы Put')):
        if side_key in data:
            s = data[side_key]
            translated[label] = {
                "Объем (руб.)": s.get('volume_rub', 0),
                "Контрактов": s.get('volume_contracts', 0),
                "Открытых позиций": s.get('openposition', 0),
                "ОИ изменение": s.get('oichange', 0),
            }
    return translated

def _fetch_optionboard_raw(asset_code: str, series_code: str, asset_type: str):
    for at in [asset_type, 'share', 'futures', 'index', 'currency', 'commodity']:
        url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/optionboard"
        data = iss_get_json(url, params={'asset_type': at}, timeout=15)
        if data is not None:
            return data
    return None

def fetch_central_strike(asset_code, series_code, asset_type):
    url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}"
    data = iss_get_json(url, params={'asset_type': asset_type}, timeout=15)
    if data is not None:
        cs = data.get('central_strike')
        if cs:
            try:
                return float(cs)
            except (TypeError, ValueError):
                pass
        try:
            board = _fetch_optionboard_raw(asset_code, series_code, asset_type)
            if board:
                calls = board.get('call') or []
                puts = board.get('put') or []
                c_map = {c['strike']: c for c in calls if c.get('theorprice') and c.get('strike') is not None}
                p_map = {p['strike']: p for p in puts if p.get('theorprice') and p.get('strike') is not None}
                common = sorted(set(c_map.keys()) & set(p_map.keys()))
                fs_est = []
                for k in common:
                    ct = c_map[k]['theorprice']
                    pt = p_map[k]['theorprice']
                    if ct and pt and ct > 0 and pt > 0:
                        fs_est.append(ct - pt + float(k))
                if fs_est:
                    fs_est.sort()
                    f_current = fs_est[len(fs_est) // 2]
                    all_strikes = list(c_map.keys()) | list(p_map.keys())
                    if all_strikes:
                        return float(min(all_strikes, key=lambda s: abs(float(s) - f_current)))
        except Exception:
            pass
    return None

@st.cache_data(ttl=120, show_spinner=False)
def fetch_optionboard(asset: str, asset_type_ui: str, series_code: str):
    board_data, used_asset_type, used_asset_code = None, None, None
    tried = []
    base_type = ASSET_TYPE_MAP.get(asset_type_ui, 'futures')
    for asset_code in _asset_code_candidates(asset, asset_type_ui):
        for at in [base_type, 'share', 'futures', 'index', 'currency', 'commodity']:
            key = (asset_code, at)
            if key in tried:
                continue
            tried.append(key)
            url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/optionboard"
            data = iss_get_json(url, params={'asset_type': at}, timeout=15)
            if data is not None:
                board_data = data
                used_asset_type = at
                used_asset_code = asset_code
                break
        if board_data:
            break
    if not board_data:
        raise RuntimeError("Не удалось получить доску опционов")
    cs = None
    try:
        _s_info = fetch_series_info(asset, asset_type_ui, series_code)
        _cs_raw = _s_info.get("Центральный страйк")
        if _cs_raw not in (None, "—", ""):
            cs = float(_cs_raw)
    except Exception:
        cs = None
    if cs is None and used_asset_code:
        cs = fetch_central_strike(used_asset_code, series_code, used_asset_type)
    board_data['central_strike'] = cs
    board_data['series_code'] = series_code
    return board_data

@st.cache_data(ttl=300, show_spinner=False)
def fetch_volatility_graph(asset: str, series_code: str, asset_type_ui: str):
    asset_code, moex_type = get_asset_code_and_type(asset, asset_type_ui)
    url = f"{API_BASE_URL}/assets/{asset_code}/optionseries/{series_code}/volatility_graph"
    data = iss_get_json(url, params={'asset_type': moex_type}, timeout=15)
    return data if data is not None else []

@st.cache_data(ttl=300, show_spinner=False)
def fetch_series_overview(asset: str, asset_type_ui: str):
    series_list = fetch_optionseries(asset, asset_type_ui)
    if not series_list:
        return pd.DataFrame()
    rows = []
    today = date.today()
    for s in series_list:
        info = fetch_series_info(asset, asset_type_ui, s["code"])
        if not info:
            continue
        call_info = info.get("Опционы Call", {}) or {}
        put_info  = info.get("Опционы Put",  {}) or {}
        vol_rub   = (float(call_info.get("Объем (руб.)", 0) or 0) + float(put_info.get("Объем (руб.)", 0) or 0))
        vol_contr = (float(call_info.get("Контрактов", 0) or 0) + float(put_info.get("Контрактов", 0) or 0))
        oi        = (float(call_info.get("Открытых позиций", 0) or 0) + float(put_info.get("Открытых позиций", 0) or 0))
        oi_change = (float(call_info.get("ОИ изменение", 0) or 0) + float(put_info.get("ОИ изменение", 0) or 0))
        series_type = str(info.get("Тип серии", "—")).strip().upper()
        _map_type = {"WEEKLY": "W", "W": "W", "НЕДЕЛЬНАЯ": "W", "MONTHLY": "M",
                     "M": "M", "МЕСЯЧНАЯ": "M", "QUARTERLY": "Q", "Q": "Q", "КВАРТАЛЬНАЯ": "Q"}
        series_type_short = _map_type.get(series_type, series_type[:1] or "—")
        expiry = info.get("Дата исполнения", s.get("expiry", "—"))
        try:
            d = datetime.strptime(expiry, "%Y-%m-%d").date()
            days_to = (d - today).days
            expiry_disp = f"{d.strftime('%Y-%m-%d')} ({days_to})"
        except Exception:
            expiry_disp = expiry
        rows.append({"Тип": series_type_short, "Экспирация": expiry_disp,
                     "_expiry_raw": expiry, "Объём": vol_rub, "Контр": vol_contr,
                     "OI": oi, "Δ OI": oi_change, "_series_code": s["code"]})
    return pd.DataFrame(rows)

# ==================================================================
# ==================== БАРЫ С MOEX (БЕЗ ВЫХОДНЫХ) ==================
# ==================================================================
@st.cache_data(ttl=300, show_spinner=False)
def fetch_bars(secid, interval=24, days=180, engine="futures", market="forts"):
    if not secid:
        return pd.DataFrame()
    end = datetime.now()
    start = end - timedelta(days=days)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}/candles.json"
    params = {"from": start.strftime("%Y-%m-%d"), "till": end.strftime("%Y-%m-%d"),
              "interval": interval, "iss.meta": "off"}
    data = iss_get_json(url, params=params, timeout=20)
    if data is None:
        return pd.DataFrame()
    cols = data.get("candles", {}).get("columns", [])
    rows = data.get("candles", {}).get("data", [])
    if not rows or not cols:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=cols)
    df["begin"] = pd.to_datetime(df["begin"], errors="coerce")
    df = df.dropna(subset=["begin", "open", "high", "low", "close"])
    df = df[df["begin"] >= pd.Timestamp("2000-01-01")]
    df = df[(df["high"] > 0) & (df["low"] > 0) & (df["close"] > 0)]
    df = df.sort_values("begin").reset_index(drop=True)
    # 🔧 Удаление выходных дней (FORTS не торгуется)
    df = df[df["begin"].dt.dayofweek < 5]
    return df.reset_index(drop=True)

@st.cache_data(ttl=10, show_spinner=False)
def get_last_close_price(secid: str, engine: str, market: str):
    if not secid:
        return None
    end = datetime.now()
    start = end - timedelta(days=7)
    url = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}/securities/{secid}/candles.json"
    params = {"from": start.strftime("%Y-%m-%d"), "till": end.strftime("%Y-%m-%d"),
              "interval": 24, "iss.meta": "off"}
    data = iss_get_json(url, params=params, timeout=15)
    if data is None:
        return None
    cols = data.get("candles", {}).get("columns", [])
    rows = data.get("candles", {}).get("data", [])
    if not rows or not cols:
        return None
    df = pd.DataFrame(rows, columns=cols)
    if "close" not in df.columns:
        return None
    df = df.dropna(subset=["close"])
    df = df[df["close"] > 0]
    if df.empty:
        return None
    try:
        return float(df.iloc[-1]["close"])
    except Exception:
        return None

# ==================================================================
# ==================== ДАННЫЕ БА С ISS =============================
# ==================================================================
@st.cache_data(ttl=600, show_spinner=False)
def fetch_futures_info_iss(secid: str):
    if not secid:
        return None
    url = f"https://iss.moex.com/iss/engines/futures/markets/forts/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities,marketdata"}, timeout=15)
    if data is None:
        return None
    result = {"last": None, "expiration": None, "secid": secid}
    sec = data.get("securities", {})
    if sec.get("data"):
        rd = dict(zip(sec["columns"], sec["data"][0]))
        for key in ("LASTTRADEDATE", "LASTDELDATE"):
            if rd.get(key):
                result["expiration"] = str(rd[key])
                break
    md = data.get("marketdata", {})
    if md.get("data"):
        rd = dict(zip(md["columns"], md["data"][0]))
        for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN", "SETTLEPRICE"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    return result

@st.cache_data(ttl=600, show_spinner=False)
def fetch_stock_info_iss(secid: str):
    if not secid:
        return None
    url = f"https://iss.moex.com/iss/engines/stock/markets/shares/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities,marketdata"}, timeout=15)
    if data is None:
        return None
    result = {"last": None, "shortname": None, "secid": secid}
    sec = data.get("securities", {})
    if sec.get("data"):
        rd = dict(zip(sec["columns"], sec["data"][0]))
        result["shortname"] = rd.get("SHORTNAME")
        for key in ("LAST", "PREVPRICE", "PREVLEGALCLOSEPRICE"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    md = data.get("marketdata", {})
    if md.get("data"):
        rd = dict(zip(md["columns"], md["data"][0]))
        for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE", "LASTTOPREVPRICE", "OPEN"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    return result

@st.cache_data(ttl=300, show_spinner=False)
def fetch_index_info_iss(secid: str):
    if not secid:
        return None
    url = f"https://iss.moex.com/iss/engines/stock/markets/index/securities/{secid}.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities,marketdata"}, timeout=15)
    if data is None:
        return None
    result = {"last": None, "secid": secid, "expiration": None}
    md = data.get("marketdata", {})
    if md.get("data"):
        rd = dict(zip(md["columns"], md["data"][0]))
        for key in ("CURRENTVALUE", "LASTVALUE", "LAST", "LCLOSEPRICE", "OPEN"):
            v = rd.get(key)
            if v and v > 0:
                result["last"] = float(v)
                break
    return result

@st.cache_data(ttl=300, show_spinner=False)
def fetch_ba_iss_info(secid: str, asset_type_ui: str):
    if asset_type_ui in ("Фьючерс", "Валюта", "Товар"):
        return fetch_futures_info_iss(secid)
    if asset_type_ui == "Индекс":
        return fetch_index_info_iss(secid)
    return fetch_stock_info_iss(secid)

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_futures_contracts_list(asset_code: str):
    if not asset_code:
        return []
    url = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
    data = iss_get_json(url, params={"iss.meta": "off", "iss.only": "securities"}, timeout=20)
    if data is None:
        return []
    try:
        cols = data["securities"]["columns"]
        rows = data["securities"]["data"]
        df = pd.DataFrame(rows, columns=cols)
        if "ASSETCODE" not in df.columns:
            return []
        df = df[df["ASSETCODE"] == asset_code.upper()]
        if df.empty:
            return []
        if "LASTTRADEDATE" in df.columns:
            df = df.dropna(subset=["LASTTRADEDATE"])
            today_str = date.today().isoformat()
            df = df[df["LASTTRADEDATE"] >= today_str].sort_values("LASTTRADEDATE")
        result = []
        for _, row in df.iterrows():
            secid = str(row.get("SECID", "")).strip()
            ltd = str(row.get("LASTTRADEDATE", "")).strip()
            if secid and ltd and ltd >= "2000-01-01":
                result.append({"secid": secid, "expiration": ltd,
                               "shortname": str(row.get("SHORTNAME", secid)).strip()})
        return result
    except Exception:
        return []

# ==================================================================
# ==================== ПАРИТЕТ ОПЦИОНОВ ============================
# ==================================================================
def apply_parity_delta(position: dict) -> dict:
    if position.get("Тип инструмента") == "БА" or position.get("Опцион") == "БА":
        qty = int(position.get("Кол-во", 0))
        sign = 1 if qty >= 0 else -1
        position["Дельта"] = float(sign)
        position["Гамма"]  = 0.0
        position["Вега"]   = 0.0
        position["Тета"]   = 0.0
        position["Ро"]     = 0.0
        return position

# ==================================================================
# ==================== ОПОВЕЩЕНИЯ ==================================
# ==================================================================
def find_alert_levels(ticker: str, category: str = None):
    df = st.session_state.get("alerts_df")
    if df is None or df.empty:
        return {"buy": None, "sell": None, "found": False}
    _cache_key = f"{ticker.upper().strip()}|{category or ''}"
    _cache = st.session_state.get("_alert_levels_cache")
    if _cache is None:
        _cache = {}
        st.session_state["_alert_levels_cache"] = _cache
    if _cache_key in _cache:
        return _cache[_cache_key]
    tk = ticker.upper().strip()
    try:
        mask = df["Тикер БА"].astype(str).str.upper().str.strip() == tk
        if category and "Категория БА" in df.columns:
            mask_cat = df["Категория БА"].astype(str).str.strip() == category
            rows = df[mask & mask_cat]
            if rows.empty:
                rows = df[mask]
        else:
            rows = df[mask]
        if rows.empty:
            result = {"buy": None, "sell": None, "found": False}
        else:
            row = rows.iloc[0]
            result = {"buy": float(row["Уровень покупок"]) if pd.notna(row["Уровень покупок"]) else None,
                      "sell": float(row["Уровень продаж"]) if pd.notna(row["Уровень продаж"]) else None,
                      "found": True}
    except Exception:
        result = {"buy": None, "sell": None, "found": False}
    _cache[_cache_key] = result
    return result

def get_alert_assets_list():
    df = st.session_state.get("alerts_df")
    if df is None or df.empty:
        return []
    try:
        items = []
        seen = set()
        for _, row in df.iterrows():
            tk = str(row["Тикер БА"]).strip().upper()
            cat = str(row["Категория БА"]).strip()
            key = f"{tk}|{cat}"
            if key in seen:
                continue
            seen.add(key)
            items.append({"ticker": tk, "category": cat})
        items.sort(key=lambda x: (x["ticker"], x["category"]))
        return items
    except Exception:
        return []

# ==================================================================
# ==================== PAYOFF ======================================
# ==================================================================
def _months_between(d1: date, d2: date) -> float:
    return max((d2 - d1).days, 0) / 365.0

def _bs_price_np(S, K, T, r_pct, vol_pct, q_pct, opt_type):
    if T <= 0 or S <= 0 or K <= 0 or vol_pct <= 0:
        return max(0.0, S - K) if opt_type == "call" else max(0.0, K - S)
    r, q, sigma = r_pct / 100.0, q_pct / 100.0, vol_pct / 100.0
    sqrtT = math.sqrt(T)
    try:
        d1 = (math.log(S / K) + (r - q + sigma * sigma / 2) * T) / (sigma * sqrtT)
        d2 = d1 - sigma * sqrtT
        nd1 = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
        nd2 = 0.5 * (1.0 + math.erf(d2 / math.sqrt(2.0)))
        if opt_type == "call":
            return S * math.exp(-q * T) * nd1 - K * math.exp(-r * T) * nd2
        return K * math.exp(-r * T) * (1 - nd2) - S * math.exp(-q * T) * (1 - nd1)
    except Exception:
        return max(0.0, S - K) if opt_type == "call" else max(0.0, K - S)

def compute_payoff(positions, S_values, comm_func=None, anchor_expiry: str = None):
    S = np.asarray(S_values, dtype=float)
    pnl = np.zeros_like(S)
    all_expiries = []
    for p in positions:
        exp_str = p.get("Эксп.", "—")
        if exp_str and exp_str != "—":
            try:
                all_expiries.append(datetime.strptime(exp_str, "%Y-%m-%d").date())
            except Exception:
                pass
    if anchor_expiry:
        try:
            anchor_date = datetime.strptime(anchor_expiry, "%Y-%m-%d").date()
        except Exception:
            anchor_date = max(all_expiries) if all_expiries else date.today()
    else:
        anchor_date = max(all_expiries) if all_expiries else date.today()
    for p in positions:
        if not p.get("visible", True):
            continue
        qty = int(p.get("Кол-во", 0))
        entry = float(p.get("Цена", 0))
        _instr = p.get("Тип инструмента", "Опцион")
        com = comm_func(entry, _instr) if comm_func else 0.0
        if p.get("Тип инструмента") == "БА" or p.get("Опцион") == "БА":
            pnl += (S - entry) * qty
            continue
        K = float(p["Страйк"]) if p.get("Страйк") is not None else 0
        if K == 0:
            continue
        leg_expiry = None
        leg_expiry_str = p.get("Эксп.", "—")
        if leg_expiry_str and leg_expiry_str != "—":
            try:
                leg_expiry = datetime.strptime(leg_expiry_str, "%Y-%m-%d").date()
            except Exception:
                leg_expiry = None
        if leg_expiry is None or leg_expiry <= anchor_date:
            intrinsic = np.maximum(0, S - K) if p["Опцион"] == "Call" else np.maximum(0, K - S)
            pnl += (intrinsic - entry - com) * qty
        else:
            T_remaining = _months_between(anchor_date, leg_expiry)
            opt_type = "call" if p["Опцион"] == "Call" else "put"
            vol_leg = float(p.get("_vol", 20.0) or 20.0)
            r_leg = float(p.get("_r", 0.0) or 0.0)
            q_leg = float(p.get("_q", 0.0) or 0.0)
            price_at_anchor = np.array([_bs_price_np(Si, K, T_remaining, r_leg, vol_leg, q_leg, opt_type) for Si in S])
            pnl += (price_at_anchor - entry - com) * qty
    return pnl

def find_breakevens(positions, price_min, price_max, n=500, comm_func=None, anchor_expiry=None):
    prices = np.linspace(price_min, price_max, n)
    pnl = compute_payoff(positions, prices, comm_func=comm_func, anchor_expiry=anchor_expiry)
    be = []
    for i in range(1, len(prices)):
        if pnl[i - 1] * pnl[i] < 0:
            denom = pnl[i] - pnl[i - 1]
            if abs(denom) > 1e-12:
                be.append(float(prices[i - 1] + (prices[i] - prices[i - 1]) * (-pnl[i - 1]) / denom))
    return be

# ==================================================================
# ==================== БИРЖЕВОЙ ГРАФИК =============================
# ==================================================================
def render_exchange_chart(df, positions, buy_level, sell_level, strikes, title, key,
                          current_price=None, comm_func=None, anchor_expiry=None):
    if df is None or df.empty:
        st.info(f"Нет данных для {title}")
        return
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.05, row_heights=[0.75, 0.25],
                        specs=[[{"secondary_y": True}], [{"secondary_y": False}]])
    fig.add_trace(go.Ohlc(x=df["begin"], open=df["open"], high=df["high"],
                          low=df["low"], close=df["close"],
                          increasing_line_color="black", decreasing_line_color="black",
                          name="Цена", showlegend=False),
                  row=1, col=1, secondary_y=False)
    fig.add_trace(go.Bar(x=df["begin"], y=df["volume"], marker_color="black",
                         name="Объём", showlegend=False), row=2, col=1)
    price_min = float(df["low"].min()) * 0.97
    price_max = float(df["high"].max()) * 1.03
    if positions:
        be_points = find_breakevens(positions, price_min, price_max,
                                    n=500, comm_func=comm_func,
                                    anchor_expiry=anchor_expiry)
        segments = [price_min] + sorted(be_points) + [price_max]
        for i in range(len(segments) - 1):
            seg_start = segments[i]
            seg_end = segments[i + 1]
            mid = (seg_start + seg_end) / 2
            mid_pnl = compute_payoff(positions, [mid], comm_func=comm_func,
                                     anchor_expiry=anchor_expiry)[0]
            color = ("rgba(0,220,80,0.28)" if mid_pnl > 0 else "rgba(255,40,40,0.22)")
            fig.add_shape(type="rect", xref="x domain", x0=0, x1=1,
                          yref="y", y0=seg_start, y1=seg_end,
                          fillcolor=color, line_width=0, layer="below", row=1, col=1)
    else:
        be_points = []
    visible_strikes = []
    if strikes:
        visible_strikes = sorted(float(s) for s in strikes if price_min <= float(s) <= price_max)
    for K in visible_strikes:
        fig.add_hline(y=K, line=dict(color="#9c00ff", width=1, dash="dot"),
                      opacity=0.45, row=1, col=1)
    buy_markers, sell_markers = [], []
    for p in (positions or []):
        if not p.get("visible", True):
            continue
        if p.get("Опцион") not in ("Call", "Put"):
            continue
        qty = int(p.get("Кол-во", 0))
        if qty == 0:
            continue
        K = p.get("Страйк")
        if K is None:
            continue
        code = "C" if p["Опцион"] == "Call" else "P"
        color = "#00a651" if p["Опцион"] == "Call" else "#d32f2f"
        sign = "+" if qty > 0 else "-"
        Ks = f"{int(K)}" if float(K).is_integer() else f"{K:.2f}"
        exp_marker = ""
        exp_str = p.get("Эксп.", "—")
        if exp_str and exp_str != "—":
            try:
                exp_d = datetime.strptime(exp_str, "%Y-%m-%d").date()
                exp_marker = f" [{exp_d.strftime('%m/%y')}]"
            except Exception:
                pass
        entry = {"text": f"{sign}{abs(qty)}{code} {Ks}{exp_marker}", "color": color}
        if qty > 0:
            buy_markers.append(entry)
        else:
            sell_markers.append(entry)
    def _add_level(level, label_txt, line_color, markers):
        fig.add_hline(y=level, line=dict(color=line_color, width=2.5), row=1, col=1)
        fig.add_annotation(x=0.5, y=level, xref="paper", yref="y",
                           text=label_txt, showarrow=False,
                           font=dict(size=9, color=line_color, family="Arial Black"),
                           bgcolor="rgba(255,255,255,0.85)", yshift=11, row=1, col=1)
        for i, m in enumerate(markers[:6]):
            fig.add_annotation(x=0.5, y=level, xref="paper", yref="y",
                               text=m["text"], showarrow=False,
                               font=dict(size=9, color=m["color"],
                                         family="Consolas, monospace"),
                               bgcolor="rgba(255,255,255,0.88)",
                               xshift=80 + i * 72, yshift=11, row=1, col=1)
    if buy_level and buy_level > 0:
        _add_level(buy_level, f"Покупка {buy_level:.2f}", "#9c00ff", buy_markers)
    if sell_level and sell_level > 0:
        _add_level(sell_level, f"Продажа {sell_level:.2f}", "#fb92f0", sell_markers)
    if current_price is not None and current_price > 0:
        fig.add_hline(y=current_price, line=dict(color="#1e88e5", width=2, dash="dash"),
                      row=1, col=1)
        fig.add_annotation(x=0.5, y=current_price, xref="paper", yref="y",
                           text=f"Текущая {current_price:.2f}", showarrow=False,
                           font=dict(size=9, color="#1e88e5", family="Arial Black"),
                           bgcolor="rgba(255,255,255,0.90)",
                           bordercolor="#1e88e5", borderwidth=1,
                           yshift=-11, row=1, col=1)
    for be in be_points:
        fig.add_hline(y=be, line=dict(color="#00a651", width=1.5, dash="dot"), row=1, col=1)
        fig.add_annotation(x=0.5, y=be, xref="paper", yref="y",
                           text=f"БУ {be:.2f}", showarrow=False,
                           font=dict(size=9, color="#00a651", family="Arial Black"),
                           bgcolor="rgba(255,255,255,0.90)",
                           bordercolor="#00a651", borderwidth=1,
                           yshift=10, row=1, col=1)
    fig.add_trace(go.Scatter(x=[df["begin"].iloc[0], df["begin"].iloc[-1]],
                             y=[price_min, price_max], mode="lines",
                             line=dict(width=0), opacity=0, showlegend=False,
                             hoverinfo="skip", name="_right_axis"),
                  row=1, col=1, secondary_y=True)
    fig.update_layout(title=dict(text=title, font=dict(size=11)),
                      height=320, margin=dict(l=6, r=6, t=28, b=12),
                      plot_bgcolor="white", paper_bgcolor="white",
                      hovermode=False, showlegend=False)
    if visible_strikes:
        _strike_vals = [float(k) for k in visible_strikes]
        _strike_text = [f"{int(k)}" if float(k).is_integer() else f"{k:.2f}" for k in _strike_vals]
    else:
        _strike_vals = None
        _strike_text = None
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                     side="left", row=1, col=1,
                     tickmode="array" if _strike_vals else "auto",
                     tickvals=_strike_vals if _strike_vals else None,
                     ticktext=_strike_text if _strike_text else None,
                     tickfont=dict(size=8, color="#9c00ff"),
                     showspikes=False, fixedrange=True)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                     side="left", row=2, col=1,
                     showspikes=False, fixedrange=True)
    fig.update_yaxes(side="right", row=1, col=1, secondary_y=True,
                     showgrid=False, zeroline=False,
                     tickfont=dict(size=8, color="#1a3b4f"),
                     showspikes=False, title=None, fixedrange=True)
    _x_min_val = df["begin"].min()
    _x_max_val = df["begin"].max()
    if pd.notna(_x_min_val) and pd.notna(_x_max_val):
        if len(df) >= 2:
            _diffs = df["begin"].diff().dropna()
            _step = _diffs.median() if not _diffs.empty else pd.Timedelta(days=1)
        else:
            _step = pd.Timedelta(days=1)
        if pd.isna(_step) or _step <= pd.Timedelta(0):
            _step = pd.Timedelta(days=1)
        _x_max_extended = _x_max_val + _step * 15
        fig.update_xaxes(type='date', range=[_x_min_val, _x_max_extended],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)",
                         rangeslider_visible=False, row=1, col=1,
                         showspikes=False, fixedrange=True)
        fig.update_xaxes(type='date', range=[_x_min_val, _x_max_extended],
                         showgrid=True, gridcolor="rgba(0,0,0,0.05)", row=2, col=1,
                         showspikes=False, fixedrange=True)
    st.plotly_chart(fig, use_container_width=True, key=key,
                    config=_PLOTLY_STATIC_CONFIG)

# ==================================================================
# ==================== ВСПОМОГАТЕЛЬНЫЕ =============================
# ==================================================================
def _color_call_put(option: str) -> str:
    if option == "Call":
        return f"<span style='color:#00a651; font-weight:700;'>{option}</span>"
    if option == "Put":
        return f"<span style='color:#d32f2f; font-weight:700;'>{option}</span>"
    return option

def _side_from_qty(qty: int) -> str:
    if qty > 0: return "Buy"
    if qty < 0: return "Sell"
    return "—"

def _side_ui(side: str) -> str:
    return {"Buy": "Покупка", "Sell": "Продажа"}.get(side, side)

def _side_internal(side_ui: str) -> str:
    return {"Покупка": "Buy", "Продажа": "Sell"}.get(side_ui, side_ui)

def _new_position_id() -> str:
    return uuid.uuid4().hex[:8]

def expiry_marker(expiry_str: str) -> str:
    try:
        d = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    except Exception:
        return "⚪"
    today = date.today()
    monday_this_week = today - timedelta(days=today.weekday())
    end_next_week = monday_this_week + timedelta(days=13)
    end_week_after = monday_this_week + timedelta(days=20)
    if d <= end_next_week: return "🔴"
    if d <= end_week_after: return "🔵"
    return "🟢"

def format_series_label(expiry_str: str) -> str:
    try:
        d = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        return f"{expiry_marker(expiry_str)} {d.strftime('%d.%m.%Y')}"
    except Exception:
        return f"⚪ {expiry_str}"

def _render_alert_card(r: dict) -> str:
    _ticker, _category, _last = r["ticker"], r["category"], r["market_price"]
    _lvl_buy, _lvl_sell = r["lvl_buy"], r["lvl_sell"]
    _buy_dev, _sell_dev = r["buy_dev_pct"], r["sell_dev_pct"]
    _buy_active, _sell_active = r["buy_active"], r["sell_active"]
    _price_str = f"{_last:,.2f} ₽" if _last else "— ₽"
    _buy_dev_str = f"{_buy_dev:+.2f} %" if _buy_dev is not None else "—"
    _sell_dev_str = f"{_sell_dev:+.2f} %" if _sell_dev is not None else "—"
    _buy_bg = "#0a8f3c" if _buy_active else "#e6e9ec"
    _buy_fg = "#ffffff" if _buy_active else "#5a6b78"
    _sell_bg = "#0a8f3c" if _sell_active else "#e6e9ec"
    _sell_fg = "#ffffff" if _sell_active else "#5a6b78"
    _buy_mark = "✓" if _buy_active else "·"
    _sell_mark = "✓" if _sell_active else "·"
    return f"""
<div style="border:1px solid #cfd6dc; border-radius:8px; padding:8px 10px;
            background:#ffffff; margin-bottom:6px;">
    <div style="display:flex; justify-content:space-between; align-items:baseline;">
        <div style="font-size:1.05rem; font-weight:700; color:#111; line-height:1.1;">{_ticker}</div>
        <div style="font-size:.98rem; font-weight:700; color:#111;">{_price_str}</div>
    </div>
    <div style="font-size:.62rem; color:#5a6b78; margin-top:2px;
                text-transform:uppercase; letter-spacing:.06em;">{_category}</div>
    <div style="display:flex; gap:5px; margin-top:8px;">
        <div style="flex:1; background:#f2f4f6; border:1px solid #d8dee3;
                    border-radius:6px; padding:6px 8px;">
            <div style="font-size:.55rem; color:#333; font-weight:700;
                        text-transform:uppercase; letter-spacing:.06em;">Покупка</div>
            <div style="font-size:.95rem; font-weight:700; color:#111;
                        line-height:1.2; margin-top:2px;">{_lvl_buy:.2f}</div>
            <div style="font-size:.72rem; color:#333; margin-top:1px;">{_buy_dev_str}</div>
        </div>
        <div style="flex:1; background:#f2f4f6; border:1px solid #d8dee3;
                    border-radius:6px; padding:6px 8px;">
            <div style="font-size:.55rem; color:#333; font-weight:700;
                        text-transform:uppercase; letter-spacing:.06em;">Продажа</div>
            <div style="font-size:.95rem; font-weight:700; color:#111;
                        line-height:1.2; margin-top:2px;">{_lvl_sell:.2f}</div>
            <div style="font-size:.72rem; color:#333; margin-top:1px;">{_sell_dev_str}</div>
        </div>
    </div>
    <div style="display:flex; gap:5px; margin-top:7px;">
        <div style="flex:1; text-align:center; padding:5px;
                    border-radius:6px; font-size:.78rem; font-weight:700;
                    background:{_buy_bg}; color:{_buy_fg}; letter-spacing:.05em;">{_buy_mark} ПОКУПКА</div>
        <div style="flex:1; text-align:center; padding:5px;
                    border-radius:6px; font-size:.78rem; font-weight:700;
                    background:{_sell_bg}; color:{_sell_fg}; letter-spacing:.05em;">{_sell_mark} ПРОДАЖА</div>
    </div>
</div>"""

# ==================================================================
# ==================== ALERT_TARGETS ===============================
# ==================================================================
def _nearest_strike_above(strikes, level):
    if not strikes or level is None:
        return None
    s_sorted = sorted([float(s) for s in strikes])
    for k in s_sorted:
        if k > float(level):
            return k
    return s_sorted[-1]

def _nearest_strike_below(strikes, level):
    if not strikes or level is None:
        return None
    s_sorted = sorted([float(s) for s in strikes], reverse=True)
    for k in s_sorted:
        if k < float(level):
            return k
    return s_sorted[-1]

def _get_board_price_for(board_data, opt_type, strike, side):
    if not board_data or strike is None:
        return None
    src = board_data.get('call' if opt_type == 'call' else 'put') or []
    row = next((x for x in src if x.get('strike') == strike), None)
    if row is None:
        return None
    v = row.get('offer') if side == 'Buy' else row.get('bid')
    if v is None or v <= 0:
        v = row.get('theorprice')
    if v is None or v <= 0:
        v = row.get('last')
    try:
        return float(v) if v and v > 0 else None
    except Exception:
        return None

def build_alert_targets(asset, asset_type_ui, series_code, board_data, levels):
    if not board_data:
        return None
    calls = board_data.get('call') or []
    puts = board_data.get('put') or []
    all_strikes = sorted({float(c['strike']) for c in calls if c.get('strike') is not None}
                         | {float(p['strike']) for p in puts if p.get('strike') is not None})
    if not all_strikes:
        return None
    lvl_buy = levels.get("buy") if levels else None
    lvl_sell = levels.get("sell") if levels else None
    K_buy_call  = _nearest_strike_above(all_strikes, lvl_buy)
    K_buy_put   = _nearest_strike_below(all_strikes, lvl_buy)
    K_sell_call = _nearest_strike_above(all_strikes, lvl_sell)
    K_sell_put  = _nearest_strike_below(all_strikes, lvl_sell)
    def _price_for(strike, opt_type, side):
        if strike is None:
            return {}
        p = _get_board_price_for(board_data, opt_type, strike, side)
        return {str(strike): p} if p is not None else {}
    return {
        "asset": asset, "atype": asset_type_ui, "series_code": series_code,
        "lvl_buy": lvl_buy, "lvl_sell": lvl_sell,
        "strikes_buy": {"call": K_buy_call, "put": K_buy_put},
        "strikes_sell": {"call": K_sell_call, "put": K_sell_put},
        "prices_buy": {"call": _price_for(K_buy_call, 'call', 'Buy'), "put": _price_for(K_buy_put, 'put', 'Sell')},
        "prices_sell": {"call": _price_for(K_sell_call, 'call', 'Sell'), "put": _price_for(K_sell_put, 'put', 'Buy')},
    }

# ==================================================================
# ==================== POSTMESSAGE-МОСТ ============================
# ==================================================================
def _send_to_iframes(payload: dict, delays=(300, 1500)):
    delays_js = "\n".join([f"setTimeout(send, {d});" for d in delays])
    js = f"""<script>(function() {{
    const payload = {json.dumps(payload, ensure_ascii=False)};
    function send() {{
        try {{
            const frames = window.parent.document.querySelectorAll('iframe');
            frames.forEach(f => {{ try {{ f.contentWindow.postMessage(payload, '*'); }} catch (e) {{}} }});
        }} catch (e) {{}}
    }}
    send(); {delays_js}
}})();</script>"""
    components.html(js, height=0)

def push_strikes_to_calculator(strikes_iv: list, central_strike):
    _send_to_iframes({"type": "setStrikes", "strikes": strikes_iv, "central": central_strike})

# ==================================================================
# ==================== UI ==========================================
# ==================================================================
st.markdown(
    "<h2 style='margin:0.1rem 0 0.3rem 0; font-size:1.05rem;'>"
    "MOEX Options</h2>",
    unsafe_allow_html=True,
)

def _safe_float_qp(key, default=0.0):
    try:
        return float(st.query_params.get(key, default) or default)
    except (TypeError, ValueError):
        return default

st.session_state["_calc_level_buy"]  = _safe_float_qp("level_buy", 0.0)
st.session_state["_calc_level_sell"] = _safe_float_qp("level_sell", 0.0)
st.session_state["_calc_riskfree"]   = _safe_float_qp("rf_buy", 0.0)
st.session_state["_calc_volatility"] = _safe_float_qp("vol_buy", 0.0)
st.session_state["_calc_dividend"]   = _safe_float_qp("div_buy", 0.0)

tab_calc, tab_board, tab_position, tab_alerts = st.tabs([
    "Калькулятор", "Доска", "Позиция", "Оповещения",
])

# ==================================================================
# ============ ВКЛАДКА 1: КАЛЬКУЛЯТОР =============================
# ==================================================================
@st.fragment
def _render_calc_tab():
    for _k, _v in (
        ("calc_asset_ticker", "Si"),
        ("calc_asset_category", "Фьючерс"),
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
                                   key="calc_asset_input", placeholder="Si, RTS, GAZR…").strip()
    with _pc2:
        _cat_opts = ["Акция", "Фьючерс", "Валюта", "Товар", "Индекс"]
        _cat_idx = (_cat_opts.index(st.session_state.calc_asset_category)
                    if st.session_state.calc_asset_category in _cat_opts else 0)
        _asset_type_ui = st.selectbox("Категория", _cat_opts, index=_cat_idx, key="calc_asset_type_select")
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
        _chosen_idx = _option_labels.index(_chosen)
        _selected = _sorted_series[_chosen_idx]
        st.session_state.calc_selected_series = _selected["code"]
        st.session_state.calc_selected_expiry = _selected["expiry"]
    _levels = find_alert_levels(_asset_canon, category=_asset_type_ui)
    if _levels["found"]:
        st.markdown(
            f"<div style='background:#eef6fb;border-radius:8px;padding:5px 9px;"
            f"font-size:.75rem;color:#1c5a7a;margin-bottom:5px;'>"
            f"📊 <b>{_asset_canon}</b>: покупка = <b>{_levels['buy']:.2f}₽</b> · "
            f"продажа = <b>{_levels['sell']:.2f}₽</b></div>",
            unsafe_allow_html=True)
    _board_calc = None
    if st.session_state.calc_selected_series:
        try:
            _board_calc = fetch_optionboard(_asset_canon, _asset_type_ui,
                                            st.session_state.calc_selected_series)
        except Exception:
            _board_calc = None
    _alert_targets = None
    if _board_calc is not None:
        try:
            _alert_targets = build_alert_targets(_asset_canon, _asset_type_ui,
                                                 st.session_state.calc_selected_series,
                                                 _board_calc, _levels)
        except Exception:
            _alert_targets = None
    _inject = {
        "strikes": [], "central_strike": None,
        "expiry": st.session_state.calc_selected_expiry or "",
        "series_code": st.session_state.calc_selected_series or "",
        "rf_buy": None, "rf_sell": None, "div_buy": None, "div_sell": None,
        "vol_buy": 30.0, "vol_sell": 30.0,
        "alerts": {"ticker": _asset_canon,
                   "buy": _levels.get("buy") if _levels.get("found") else None,
                   "sell": _levels.get("sell") if _levels.get("found") else None},
        "alert_targets": _alert_targets, "market_price": None,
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
            _inject["rf_buy"] = _rf_inj; _inject["rf_sell"] = _rf_inj
        except Exception:
            pass
        try:
            _q_inj, _, _ = get_dividend_yield_for_ticker(_asset_canon, st.session_state.calc_selected_expiry)
            _inject["div_buy"] = _q_inj; _inject["div_sell"] = _q_inj
        except Exception:
            pass
    else:
        _inject["rf_buy"] = 0.0; _inject["rf_sell"] = 0.0
        _inject["div_buy"] = 0.0; _inject["div_sell"] = 0.0
    try:
        _eng_mkt, _mkt_mkt = _get_engine_market(_asset_type_ui)
        _mkt_secid = resolve_underlying_secid(_asset_canon, _asset_type_ui)
        if _mkt_secid:
            _close_price = get_last_close_price(_mkt_secid, _eng_mkt, _mkt_mkt)
            if _close_price is not None:
                _inject["market_price"] = _close_price
                st.session_state["quick_und_last_price"] = _close_price
                st.session_state["_current_market_price"] = _close_price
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
        st.warning("⚠ В index.html не найден плейсхолдер.")
        return
    _inject_json = json.dumps(_inject, ensure_ascii=False, default=str, sort_keys=True)
    _inject_hash = hashlib.md5(_inject_json.encode()).hexdigest()
    _cache_key = f"_calc_html_{_inject_hash}"
    if _cache_key not in st.session_state:
        st.session_state[_cache_key] = re.sub(
            placeholder_pattern, _inject_json.replace("</", "<\\/"), calc_html)
    calc_html = st.session_state[_cache_key]
    components.html(calc_html, height=1180, scrolling=True)

# ==================================================================
# ============ ВКЛАДКА 2: ДОСКА ===================================
# ==================================================================
@st.fragment
def _render_board_tab():
    for _k, _v in (
        ("board_asset", "Si"),
        ("board_category", "Фьючерс"),
        ("board_series_list", []),
        ("board_series_code", ""),
        ("board_expiry", ""),
        ("board_autoloaded_for", (None, None)),
    ):
        if _k not in st.session_state:
            st.session_state[_k] = _v
    _bc1, _bc2 = st.columns([3, 2])
    with _bc1:
        _board_raw_asset = st.text_input("Тикер", value=st.session_state.board_asset,
                                         key="board_asset_input", placeholder="Si, RTS, GAZR…").strip()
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
                _new_code = _picked["_series_code"]
                _new_expiry = _picked["_expiry_raw"]
                if _new_code != st.session_state.board_series_code:
                    st.session_state.board_series_code = _new_code
                    st.session_state.board_expiry = _new_expiry
                    st.rerun()
    _active_series_code = st.session_state.board_series_code
    _active_expiry = st.session_state.board_expiry
    if not _active_series_code:
        st.info("Выберите серию.")
        return
    st.markdown(f"##### Доска: **{_board_asset}** · {format_series_label(_active_expiry)}")
    _board_levels = find_alert_levels(_board_asset, category=_board_cat)
    _board_buy_level  = float(_board_levels["buy"] or 0)  if _board_levels["found"] else 0.0
    _board_sell_level = float(_board_levels["sell"] or 0) if _board_levels["found"] else 0.0
    try:
        _board_for_price = fetch_optionboard(_board_asset, _board_cat, _active_series_code)
        _calls_p = _board_for_price.get('call') or []
        _puts_p  = _board_for_price.get('put') or []
        _c_map_p = {c['strike']: c for c in _calls_p if c.get('theorprice') and c.get('strike') is not None}
        _p_map_p = {p['strike']: p for p in _puts_p if p.get('theorprice') and p.get('strike') is not None}
        _common_p = sorted(set(_c_map_p.keys()) & set(_p_map_p.keys()))
        _fs_est = []
        for _k in _common_p:
            _ct = _c_map_p[_k]['theorprice']; _pt = _p_map_p[_k]['theorprice']
            if _ct and _pt and _ct > 0 and _pt > 0:
                _fs_est.append(_ct - _pt + float(_k))
        _f_current = None
        if _fs_est:
            _fs_est.sort()
            _f_current = _fs_est[len(_fs_est) // 2]
        _central_p = _board_for_price.get('central_strike')
        _strikes_p = sorted({c['strike'] for c in _calls_p if c.get('strike') is not None}
                            | {p['strike'] for p in _puts_p if p.get('strike') is not None})
        _k_min = _strikes_p[0] if _strikes_p else None
        _k_max = _strikes_p[-1] if _strikes_p else None
        _info_parts = []
        if _f_current is not None:
            _info_parts.append(f"<b style='color:#1c5a7a;'>{_f_current:,.0f}₽</b>")
        if _central_p is not None:
            _info_parts.append(f"центр: <b>{int(_central_p)}</b>")
        if _k_min is not None:
            _info_parts.append(f"{int(_k_min)}…{int(_k_max)} ({len(_strikes_p)})")
        if _info_parts:
            st.markdown(
                "<div style='background:#eef6fb;border-radius:8px;"
                "padding:5px 9px;margin-bottom:5px;font-size:.7rem;"
                "color:#4a6f8a;display:flex;gap:10px;flex-wrap:wrap;'>"
                + " · ".join(_info_parts) + "</div>",
                unsafe_allow_html=True)
    except Exception:
        pass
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
        is_buy_strike = (buy_strike_match is not None and abs(_strike - float(buy_strike_match)) < 0.01)
        is_sell_strike = (sell_strike_match is not None and abs(_strike - float(sell_strike_match)) < 0.01)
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
            "div[data-testid='stDataFrame'] div[role='gridcell'] { font-size: 10px !important; padding: 1px 2px !important; }"
            "div[data-testid='stDataFrame'] div[role='columnheader'] { font-size: 10px !important; padding: 1px 2px !important; }"
            "</style>",
            unsafe_allow_html=True,
        )
        st.dataframe(
            df.style.apply(style_row, axis=1).format({"K": "{:.0f}", "IV%": "{:.1f}"}, precision=2, na_rep="—"),
            column_config=column_display, use_container_width=True, height=520, hide_index=True)
    _caption_extra = ""
    if buy_strike_match is not None:
        _caption_extra += f" · покупка ≈ **{buy_strike_match}**"
    if sell_strike_match is not None:
        _caption_extra += f" · продажа ≈ **{sell_strike_match}**"
    st.caption(f"Центр: **{central if central is not None else '—'}** · {len(df)} страйков{_caption_extra} · 👉 тяните таблицу влево")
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
                                 fill='tozeroy', fillcolor='rgba(44,125,160,0.1)', name='IV, %'))
        fig.update_layout(title=dict(text="Улыбка IV", font=dict(size=11)),
                          xaxis_title="Страйк", yaxis_title="IV, %", height=280,
                          margin=dict(l=6, r=6, t=28, b=12),
                          xaxis=dict(tickformat=".0f", fixedrange=True),
                          yaxis=dict(tickformat=".2f", fixedrange=True), hovermode=False)
        st.plotly_chart(fig, use_container_width=True, config=_PLOTLY_STATIC_CONFIG)
    else:
        st.caption("Данные улыбки недоступны.")

# ==================================================================
# ============ ВКЛАДКА 3: ПОЗИЦИЯ =================================
# ==================================================================
@st.fragment
def _render_position_tab():
    with st.expander("⚙️ Параметры портфеля", expanded=False):
        _p1c1, _p1c2 = st.columns(2)
        with _p1c1:
            deposit = st.number_input("Депозит, ₽", min_value=0.0, value=100000.0, step=1000.0,
                                      format="%.0f", key="dep_inp")
        with _p1c2:
            risk_pct = st.number_input("Риск, %", min_value=0.1, max_value=100.0, value=1.0,
                                       step=0.1, format="%.1f", key="rp_inp")
        st.markdown("**Комиссии**")
        _p2c1, _p2c2 = st.columns(2)
        with _p2c1:
            comm_options_pct = st.number_input("Опц. %", min_value=0.0, max_value=20.0, value=3.0,
                                               step=0.1, format="%.2f", key="cop_inp")
        with _p2c2:
            min_comm_options = st.number_input("Мин. опц., ₽", min_value=0.0, max_value=100.0, value=0.02,
                                               step=0.01, format="%.4f", key="cmo_inp")
        _p3c1, _p3c2 = st.columns(2)
        with _p3c1:
            comm_futures_pct = st.number_input("Фьюч. %", min_value=0.0, max_value=5.0, value=0.1,
                                               step=0.01, format="%.3f", key="cfp_inp")
        with _p3c2:
            comm_stocks_pct = st.number_input("Акц. %", min_value=0.0, max_value=5.0, value=0.3,
                                              step=0.01, format="%.3f", key="csp_inp")
    risk_amount = deposit * risk_pct / 100.0
    def _calc_comm(premium, instr_type="Опцион"):
        return calc_commission(premium, instrument_type=instr_type,
                               min_comm_options=min_comm_options,
                               comm_options_pct=comm_options_pct,
                               comm_futures_pct=comm_futures_pct,
                               comm_stocks_pct=comm_stocks_pct)
    def _get_board_price(_strike, _opt_type, _side_internal, _c_map, _p_map):
        if _strike is None:
            return 0.0
        src = _c_map if _opt_type == "Call" else _p_map
        row = src.get(_strike, {})
        if not row:
            return 0.0
        v = row.get('offer') if _side_internal == "Buy" else row.get('bid')
        if v is None or v <= 0:
            v = row.get('theorprice')
        if v is None or v <= 0:
            v = row.get('last')
        try:
            return float(v) if v and v > 0 else 0.0
        except Exception:
            return 0.0
    def _fmt_board_label(_opt_type, _side_internal, _strike, _price):
        if _price is None or _price <= 0 or _strike is None:
            return "—"
        _sign = "+" if _side_internal == "Buy" else "-"
        _letter = "C" if _opt_type == "Call" else "P"
        try:
            _kf = float(_strike)
            _k_str = str(int(_kf)) if _kf.is_integer() else f"{_kf:.2f}"
        except Exception:
            _k_str = str(_strike)
        _p_str = f"{_price:.4f}".replace('.', ',')
        return f"{_sign}{_letter}{_k_str} {_p_str}"
    if "positions" not in st.session_state:
        st.session_state.positions = []
    with st.container(border=True):
        st.markdown("**➕ Добавить позицию**")
        _asset_now_all = st.session_state.get("board_asset", "")
        _atype_now_all = st.session_state.get("board_category", "")
        _series_now = st.session_state.get("board_series_code", "")
        _expiry_now = st.session_state.get("board_expiry", "")
        if not (_asset_now_all and _atype_now_all and _series_now):
            st.warning("Сначала выберите актив и серию на вкладке «Доска».")
        else:
            _all_series = fetch_all_series_for_asset(_asset_now_all, _atype_now_all)
            if not _all_series:
                _all_series = st.session_state.get("board_series_list", [])
            _series_labels = [format_series_label(s["expiry"]) for s in _all_series]
            _series_by_label = {lab: s for lab, s in zip(_series_labels, _all_series)}
            _default_series_idx = 0
            for _i, _s in enumerate(_all_series):
                if _s.get("code") == _series_now:
                    _default_series_idx = _i
                    break
            try:
                board = fetch_optionboard(_asset_now_all, _atype_now_all, _series_now)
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
                asset_type_ui_now = _atype_now_all
                asset_now = _asset_now_all
                with st.form("add_position_form", clear_on_submit=False):
                    _f1c1, _f1c2 = st.columns(2)
                    with _f1c1:
                        _instr_options = ["Опцион"]
                        if asset_type_ui_now in ("Фьючерс", "Валюта", "Товар"):
                            _instr_options.append("Фьючерс")
                        elif asset_type_ui_now == "Акция":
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
                                    default_idx = all_strikes.index(
                                        min(all_strikes, key=lambda s: abs(float(s) - float(central))))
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
                            chosen_series = _series_by_label[chosen_series_label]
                            expiry_now_form = chosen_series["expiry"]
                            chosen_series_code = chosen_series["code"]
                        else:
                            chosen_series_code = None
                            if instrument_type == "Фьючерс":
                                _contracts = fetch_futures_contracts_list(asset_now)
                                if _contracts:
                                    _contract_labels = [f"{c['expiration']} — {c['secid']}" for c in _contracts]
                                    _chosen = st.selectbox("Дата исп.", _contract_labels, index=0, key="form_futures_contract")
                                    _chosen_contract = _contracts[_contract_labels.index(_chosen)]
                                    expiry_now_form = _chosen_contract["expiration"]
                                    _futures_secid_form = _chosen_contract["secid"]
                                else:
                                    expiry_now_form = _expiry_now
                                    _futures_secid_form = asset_now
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
                            ticker_val = resolve_underlying_secid(asset_now, asset_type_ui_now) or '—'
                        st.text_input("Тикер", value=ticker_val, disabled=True, key="form_ticker_disp")
                    use_auto_price = True
                    if instrument_type == "Опцион" and chosen_strike is not None:
                        if _auto_price > 0:
                            _label = _fmt_board_label(opt_type, side, chosen_strike, _auto_price)
                            st.markdown(
                                f"<div style='background:#eef6fb;border-radius:8px;"
                                f"padding:5px 9px;font-size:.75rem;color:#1c5a7a;"
                                f"margin:4px 0;'>Цена из доски: "
                                f"<b style='font-family:Consolas;font-size:.85rem;'>{_label}</b></div>",
                                unsafe_allow_html=True)
                            use_auto_price = st.checkbox("🎯 Авто-цена", value=True, key="form_use_auto_price")
                    submitted = st.form_submit_button("➕ Добавить", type="primary", use_container_width=True)
                    if submitted:
                        if instrument_type == "Фьючерс":
                            _und_secid = _futures_secid_form or asset_now
                            _fut_info = fetch_futures_info_iss(_und_secid) or {}
                            _last_price = _fut_info.get("last")
                            _fut_exp = _fut_info.get("expiration") or expiry_now_form
                            final_price = float(price_input) if price_input > 0 else (float(_last_price) if _last_price else 0.0)
                            if final_price > 0:
                                signed_qty = int(qty_input) if side == "Buy" else -int(qty_input)
                                _pos = {"_id": _new_position_id(), "Конструкция": "Без названия",
                                        "Тип инструмента": "Фьючерс", "Опцион": "БА", "Направление": side,
                                        "Страйк": None, "Эксп.": _fut_exp, "Тикер": _und_secid,
                                        "Кол-во": signed_qty, "Цена": float(final_price),
                                        "Теор.цена": float(_last_price) if _last_price else float(final_price),
                                        "Дельта": None, "Гамма": None, "Вега": None, "Тета": None, "Ро": None,
                                        "visible": True}
                                _pos = apply_parity_delta(_pos)
                                st.session_state.positions.append(_pos)
                                st.rerun()
                            else:
                                st.error("Не удалось определить цену фьючерса.")
                        elif instrument_type in ("Акция", "Индекс"):
                            _und_secid = resolve_underlying_secid(asset_now, asset_type_ui_now)
                            _ba_info = fetch_ba_iss_info(_und_secid, asset_type_ui_now) or {}
                            _last_price = _ba_info.get("last")
                            final_price = float(price_input) if price_input > 0 else (float(_last_price) if _last_price else 0.0)
                            if final_price > 0:
                                signed_qty = int(qty_input) if side == "Buy" else -int(qty_input)
                                _pos = {"_id": _new_position_id(), "Конструкция": "Без названия",
                                        "Тип инструмента": instrument_type, "Опцион": "БА", "Направление": side,
                                        "Страйк": None, "Эксп.": "—", "Тикер": _und_secid or '—',
                                        "Кол-во": signed_qty, "Цена": float(final_price),
                                        "Теор.цена": float(_last_price) if _last_price else float(final_price),
                                        "Дельта": None, "Гамма": None, "Вега": None, "Тета": None, "Ро": None,
                                        "visible": True}
                                _pos = apply_parity_delta(_pos)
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
                                        _board_sel = fetch_optionboard(asset_now, asset_type_ui_now, _sel_series_code)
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
                                        "_id": _new_position_id(), "Конструкция": "Без названия",
                                        "Тип инструмента": "Опцион", "Опцион": opt_type, "Направление": side,
                                        "Страйк": chosen_strike, "Эксп.": expiry_now_form,
                                        "Тикер": ref.get('secid', '—'), "Кол-во": signed_qty,
                                        "Цена": float(final_pos_price),
                                        "Теор.цена": float(ref.get('theorprice') or 0),
                                        "Дельта": ref.get('delta'), "Гамма": ref.get('gamma'),
                                        "Вега": ref.get('vega'), "Тета": ref.get('theta'), "Ро": ref.get('rho'),
                                        "visible": True,
                                        "_vol": float(ref.get('volatility') or 20.0),
                                        "_r": float(st.session_state.get("_calc_riskfree", 0.0) or 0.0),
                                        "_q": float(st.session_state.get("_calc_dividend", 0.0) or 0.0),
                                        "_series_code": _sel_series_code, "_asset": asset_now, "_atype": asset_type_ui_now,
                                    })
                                    st.success(f"✓ {side_ui} {opt_type} {chosen_strike} × {qty_input} по {final_pos_price:.4f}₽{_src_label}")
                                    st.rerun()
    st.markdown("**📋 Текущие позиции**")
    if not st.session_state.positions:
        st.caption("Портфель пуст.")
    else:
        _pos_rows = []
        for _idx, p in enumerate(st.session_state.positions):
            _id = p.get("_id", f"legacy_{_idx}")
            _q = int(p.get("Кол-во", 0))
            _pr = float(p.get("Цена", 0))
            _th = float(p.get("Теор.цена", 0))
            _instr = p.get("Тип инструмента", "Опцион")
            _isBA = (_instr == "БА" or p.get("Опцион") == "БА")
            if _isBA:
                _c = 0.0; _pl = (_th - _pr) * _q
            else:
                _c = _calc_comm(_pr, _instr); _pl = (_th - _pr - _c) * _q
            _exp_disp = p.get("Эксп.", "—")
            try:
                _exp_disp = datetime.strptime(_exp_disp, "%Y-%m-%d").strftime("%d.%m.%y")
            except Exception:
                pass
            _pos_rows.append({
                "_id": _id, "_idx": _idx, "☑": False,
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
            disabled=["Тип", "О", "K", "Эксп.", "Тикер", "Теор", "P&L", "Δ", "Γ", "ν", "Θ", "ρ", "Ком.", "👁"],
        )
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
                    _asset_p = _p.get("_asset") or st.session_state.get("board_asset", "")
                    _atype_p = _p.get("_atype") or st.session_state.get("board_category", "")
                    _scode_p = _p.get("_series_code") or st.session_state.get("board_series_code", "")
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
                    _p["Дельта"] = _row_p.get("delta"); _p["Гамма"] = _row_p.get("gamma")
                    _p["Вега"] = _row_p.get("vega"); _p["Тета"] = _row_p.get("theta")
                    _p["Ро"] = _row_p.get("rho"); _p["_vol"] = float(_row_p.get("volatility") or 20.0)
                st.success("✅ Обновлено.")
                st.rerun()
        with _btn_r2:
            if st.button("🗑 Очистить всё", use_container_width=True, key="positions_clear_all"):
                st.session_state.positions = []
                st.rerun()
    _tot_com = _tot_pnl = _tot_delta = _tot_gamma = 0.0
    _tot_vega = _tot_theta = _tot_rho = 0.0
    for p in st.session_state.positions:
        _q = int(p.get("Кол-во", 0))
        _pr = float(p.get("Цена", 0))
        _th = float(p.get("Теор.цена", 0))
        _instr = p.get("Тип инструмента", "Опцион")
        _isBA = (_instr == "БА" or p.get("Опцион") == "БА")
        if _isBA:
            _c = 0.0; _pl = (_th - _pr) * _q
        else:
            _c = _calc_comm(_pr, _instr); _pl = (_th - _pr - _c) * _q
        _tot_com += _c * abs(_q); _tot_pnl += _pl
        _tot_delta += (p.get("Дельта") or 0) * _q
        _tot_gamma += (p.get("Гамма")  or 0) * _q
        _tot_vega  += (p.get("Вега")   or 0) * _q
        _tot_theta += (p.get("Тета")   or 0) * _q
        _tot_rho   += (p.get("Ро")     or 0) * _q
    st.markdown(
        f"<div style='background:#f9fbfd;border-radius:8px;padding:6px 8px;"
        f"font-size:.78rem;display:flex;gap:8px;flex-wrap:wrap;"
        f"justify-content:space-around;'>"
        f"<span>P&L: <b style='color:{'#00a651' if _tot_pnl > 0 else ('#d32f2f' if _tot_pnl < 0 else '#333')};'>"
        f"{_tot_pnl:+,.2f}₽</b></span>"
        f"<span>Δ: <b>{_tot_delta:+.2f}</b></span>"
        f"<span>Γ: <b>{_tot_gamma:+.3f}</b></span>"
        f"<span>ν: <b>{_tot_vega:+.2f}</b></span>"
        f"<span>Θ: <b>{_tot_theta:+.2f}</b></span>"
        f"</div>",
        unsafe_allow_html=True)
    _max_loss_prem = 0.0
    for p in st.session_state.positions:
        if p.get("Опцион") == "БА":
            continue
        _instr = p.get("Тип инструмента", "Опцион")
        _q = abs(int(p.get("Кол-во", 0)))
        _pr = float(p.get("Цена", 0))
        _c = _calc_comm(_pr, _instr)
        _max_loss_prem += (_pr + _c) * _q
    if _max_loss_prem > risk_amount:
        st.error(f"⚠ Риск {_max_loss_prem:,.0f}₽ > {risk_amount:,.0f}₽")
    else:
        st.success(f"✓ Риск {_max_loss_prem:,.0f}₽ / {risk_amount:,.0f}₽")
    st.markdown("**📈 Профиль позиции**")
    st.caption("👆 Проведите пальцем по графику — линия покажет P&L")
    payoff_positions = [p for p in st.session_state.positions if p.get("visible", True)]
    if not payoff_positions:
        st.caption("Нет видимых позиций.")
    else:
        _all_exp_dates = []
        for p in payoff_positions:
            _e = p.get("Эксп.", "—")
            if _e and _e != "—":
                try:
                    _all_exp_dates.append(datetime.strptime(_e, "%Y-%m-%d").date())
                except Exception:
                    pass
        _anchor_date = max(_all_exp_dates) if _all_exp_dates else None
        _anchor_str = _anchor_date.strftime("%Y-%m-%d") if _anchor_date else None
        F_current = st.session_state.get("_current_market_price", None)
        if F_current is None:
            try:
                _atype_f = st.session_state.get("board_category", "")
                _eng_f, _mkt_f = _get_engine_market(_atype_f)
                _secid_f = resolve_underlying_secid(st.session_state.get("board_asset", ""), _atype_f)
                F_current = get_last_close_price(_secid_f, _eng_f, _mkt_f)
                if F_current is not None:
                    st.session_state["_current_market_price"] = F_current
            except Exception:
                pass
        all_pos_strikes = sorted({float(p["Страйк"]) for p in payoff_positions if p.get("Страйк") is not None})
        if not all_pos_strikes:
            _ba_prices = [float(p["Цена"]) for p in payoff_positions
                          if p.get("Тип инструмента") == "БА" or p.get("Опцион") == "БА"]
            if _ba_prices:
                all_pos_strikes = _ba_prices
        if not all_pos_strikes:
            st.caption("Нет данных.")
        else:
            _range_pts = list(all_pos_strikes)
            if F_current is not None:
                _range_pts.append(F_current)
            s_min = min(_range_pts) * 0.85
            s_max = max(_range_pts) * 1.15
            S_arr = np.linspace(s_min, s_max, 400)
            def _payoff_today(S_vals, positions_subset, T_years):
                S_vals = np.asarray(S_vals, dtype=float)
                pnl_arr = np.zeros_like(S_vals)
                if T_years <= 0:
                    return pnl_arr
                _r = float(st.session_state.get("_calc_riskfree", 0.0) or 0.0)
                _q = float(st.session_state.get("_calc_dividend", 0.0) or 0.0)
                _vol = float(st.session_state.get("_calc_volatility", 0.0) or 0.0)
                if _vol <= 0:
                    _vol = 20.0
                for p in positions_subset:
                    qty = int(p["Кол-во"]); entry = float(p["Цена"])
                    _instr = p.get("Тип инструмента", "Опцион")
                    com = _calc_comm(entry, _instr)
                    if p.get("Тип инструмента") == "БА" or p.get("Опцион") == "БА":
                        pnl_arr += (S_vals - entry) * qty
                        continue
                    K = float(p["Страйк"])
                    opt_type = "call" if p["Опцион"] == "Call" else "put"
                    price_now = np.array([_bs_price_np(S, K, T_years, _r, _vol, _q, opt_type) for S in S_vals])
                    pnl_arr += (price_now - entry - com) * qty
                return pnl_arr
            pnl_arr = compute_payoff(payoff_positions, S_arr, comm_func=_calc_comm, anchor_expiry=_anchor_str)
            max_profit = float(np.max(pnl_arr))
            max_loss_pf = float(np.min(pnl_arr))
            be_points = []
            for i in range(1, len(S_arr)):
                if pnl_arr[i - 1] * pnl_arr[i] < 0:
                    denom = pnl_arr[i] - pnl_arr[i - 1]
                    if abs(denom) > 1e-12:
                        x0 = S_arr[i - 1] + (S_arr[i] - S_arr[i - 1]) * (-pnl_arr[i - 1]) / denom
                        be_points.append(float(x0))
            fig_pf = go.Figure()
            fig_pf.add_trace(go.Scatter(x=S_arr, y=np.where(pnl_arr >= 0, pnl_arr, 0),
                                        fill='tozeroy', fillcolor='rgba(0,255,12,0.20)',
                                        line=dict(width=0), mode='lines', name='Прибыль', hoverinfo='skip'))
            fig_pf.add_trace(go.Scatter(x=S_arr, y=np.where(pnl_arr <= 0, pnl_arr, 0),
                                        fill='tozeroy', fillcolor='rgba(255,0,0,0.20)',
                                        line=dict(width=0), mode='lines', name='Убыток', hoverinfo='skip'))
            fig_pf.add_trace(go.Scatter(x=S_arr, y=pnl_arr, mode='lines',
                                        line=dict(color='#1e5a7a', width=2.5), name='Экспирация',
                                        hovertemplate='БА: %{x:.2f} ₽<br>P&L: %{y:+,.2f} ₽<extra></extra>'))
            _cur_pnl_today = None
            try:
                _exp_date_pt = _anchor_date or date.today()
                _T_now = max((_exp_date_pt - date.today()).days, 1) / 365.0
                pnl_today = _payoff_today(S_arr, payoff_positions, _T_now)
                fig_pf.add_trace(go.Scatter(x=S_arr, y=pnl_today, mode='lines',
                                            line=dict(color='#1e88e5', width=1.8, dash='dash'), name='Сегодня',
                                            hovertemplate='БА: %{x:.2f} ₽<br>P&L сегодня: %{y:+,.2f} ₽<extra></extra>'))
                if F_current is not None:
                    _cur_pnl_today = float(_payoff_today(np.array([F_current]), payoff_positions, _T_now)[0])
                    _mc = "#00a651" if _cur_pnl_today > 0 else ("#d32f2f" if _cur_pnl_today < 0 else "#1e88e5")
                    fig_pf.add_trace(go.Scatter(x=[F_current], y=[_cur_pnl_today], mode='markers',
                                                marker=dict(size=12, color=_mc, symbol='circle',
                                                            line=dict(color='white', width=2)), name='Тек',
                                                hovertemplate='Текущая: %{x:.2f} ₽<br>P&L: %{y:+,.2f} ₽<extra></extra>'))
            except Exception:
                pass
            fig_pf.add_hline(y=0, line_dash='dot', line_color='#7f9bb3', line_width=1)
            for _k in all_pos_strikes:
                fig_pf.add_vline(x=_k, line_dash='dash', line_color='#9c00ff', line_width=1, opacity=0.4)
            if F_current is not None:
                fig_pf.add_vline(x=F_current, line_dash='dot', line_color='#1e88e5', line_width=1.8)
            for be in be_points:
                fig_pf.add_vline(x=be, line_dash='dot', line_color='#00a651', line_width=1.2, opacity=0.7)
            fig_pf.update_layout(
                title=dict(text="Профиль позиции", font=dict(size=11)),
                xaxis_title="Цена БА, ₽", yaxis_title="P&L, ₽",
                height=340, margin=dict(l=6, r=6, t=28, b=12),
                xaxis=dict(tickformat=".0f", fixedrange=True, showspikes=True, spikemode='across',
                           spikesnap='cursor', spikecolor='#1e88e5', spikethickness=2, spikedash='solid'),
                yaxis=dict(tickformat=".2f", fixedrange=True, showspikes=True, spikemode='across',
                           spikesnap='cursor', spikecolor='#888888', spikethickness=1, spikedash='dot'),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=9)),
                hovermode='x unified', dragmode=False,
            )
            st.plotly_chart(fig_pf, use_container_width=True, config=_PLOTLY_HOVER_CONFIG)
            _m1, _m2, _m3 = st.columns(3)
            with _m1: st.metric("Макс +", f"{max_profit:+,.0f} ₽")
            with _m2: st.metric("Макс −", f"{max_loss_pf:+,.0f} ₽")
            with _m3:
                if _cur_pnl_today is not None:
                    st.metric("Текущ.", f"{_cur_pnl_today:+,.0f} ₽")
                else:
                    st.metric("Текущ.", "—")
            if be_points:
                st.caption("ТБ: " + " · ".join(f"**{be:,.2f}**" for be in be_points))
    st.markdown("**📊 Биржевые графики**")
    _asset_ch = st.session_state.get("board_asset", "")
    _atype_ch = st.session_state.get("board_category", "")
    _series_ch = st.session_state.get("board_series_code", "")
    if not (_asset_ch and _series_ch):
        st.caption("Выберите актив и серию на вкладке «Доска».")
    else:
        try:
            _eng, _mkt = _get_engine_market(_atype_ch)
            _secid_ch = resolve_underlying_secid(_asset_ch, _atype_ch) or _asset_ch
            _strikes_ch = []
            try:
                _board_ch = fetch_optionboard(_asset_ch, _atype_ch, _series_ch)
                _calls_ch = _board_ch.get('call') or []
                _puts_ch  = _board_ch.get('put')  or []
                _strikes_ch = sorted({float(c['strike']) for c in _calls_ch if c.get('strike') is not None}
                                     | {float(p['strike']) for p in _puts_ch if p.get('strike') is not None})
            except Exception:
                pass
            _df_d1 = fetch_bars(_secid_ch, interval=24, days=180, engine=_eng, market=_mkt)
            _df_h1 = fetch_bars(_secid_ch, interval=60, days=25, engine=_eng, market=_mkt)
            _levels_ch = find_alert_levels(_asset_ch, category=_atype_ch)
            _buy_ch = float(_levels_ch["buy"] or 0) if _levels_ch["found"] else 0.0
            _sell_ch = float(_levels_ch["sell"] or 0) if _levels_ch["found"] else 0.0
            _current_price_ch = None
            try:
                _current_price_ch = get_last_close_price(_secid_ch, _eng, _mkt)
            except Exception:
                pass
            # 🔧 ФИЛЬТРАЦИЯ ПОЗИЦИЙ ПО ТЕКУЩЕМУ АКТИВУ
            _positions_for_chart = [
                p for p in st.session_state.get("positions", [])
                if p.get("visible", True)
                and (p.get("_asset") or _asset_ch) == _asset_ch
                and (p.get("_atype") or _atype_ch) == _atype_ch
            ]
            render_exchange_chart(_df_d1, _positions_for_chart, _buy_ch, _sell_ch, _strikes_ch,
                                  f"D1 — {_asset_ch}", "chart_d1_tab",
                                  current_price=_current_price_ch, comm_func=_calc_comm_ui)
            render_exchange_chart(_df_h1, _positions_for_chart, _buy_ch, _sell_ch, _strikes_ch,
                                  f"H1 — {_asset_ch}", "chart_h1_tab",
                                  current_price=_current_price_ch, comm_func=_calc_comm_ui)
        except Exception as e:
            st.warning(f"Не удалось построить графики: {e}")

# ==================================================================
# ============ ВКЛАДКА 4: ОПОВЕЩЕНИЯ ==============================
# ==================================================================
@st.fragment
def _render_alerts_tab():
    for _k, _v in (
        ("alerts_df", None), ("alerts_source", "—"), ("alerts_loaded_at", None),
        ("alerts_error", None), ("sheet_cache_buster", 0), ("alerts_view_mode", "Карточки"),
    ):
        if _k not in st.session_state:
            st.session_state[_k] = _v
    _ctrl1, _ctrl2 = st.columns([1, 1])
    with _ctrl1:
        if st.button("🔄 Обновить", use_container_width=True, type="primary", key="alerts_manual_refresh"):
            st.session_state.sheet_cache_buster += 1
            st.session_state.alerts_loaded_at = None
            st.session_state["_alert_levels_cache"] = {}
            st.rerun()
    with _ctrl2:
        _view_mode = st.radio("Вид", ["Карточки", "Таблица"],
                              index=0 if st.session_state.alerts_view_mode == "Карточки" else 1,
                              horizontal=True, label_visibility="collapsed", key="alerts_view_mode_radio")
        st.session_state.alerts_view_mode = _view_mode
    deposit, tmap, meta, tariff = load_sheet_data()
    if meta.get("error"):
        st.warning(f"⚠ {meta['error']}")
    rows = []
    for t, setups in tmap.items():
        for s in setups:
            rows.append({"Тикер БА": t, "Категория БА": s.get("category", ""),
                         "A": s.get("a"), "B": s.get("b"),
                         "Уровень покупок": s.get("buy_level"),
                         "Уровень продаж": s.get("sell_level"),
                         "Движение": s.get("move", ""), "Направление": s.get("dir", "")})
    st.session_state.alerts_df = pd.DataFrame(rows) if rows else None
    st.session_state.alerts_loaded_at = datetime.now().strftime("%H:%M:%S")
    st.caption(f"Источник: **Google Sheets** · {st.session_state.alerts_loaded_at} · «Зигзаг» исключён")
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
            _move = str(_row.get("Движение", "")).strip() if "Движение" in _row else None
            _dir = str(_row.get("Направление", "")).strip() if "Направление" in _row else None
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
            if _last and _last > 0 and _lvl_buy is not None and _lvl_sell is not None:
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
                              "market_price": _last, "move": _move, "dir": _dir,
                              "buy_active": _buy_active, "sell_active": _sell_active})
        _n_total = len(_rows_out)
        _n_quotes = sum(1 for _r in _rows_out if _r["market_price"])
        _n_buy = sum(1 for _r in _rows_out if _r["buy_active"])
        _n_sell = sum(1 for _r in _rows_out if _r["sell_active"])
        _s1, _s2, _s3, _s4 = st.columns(4)
        with _s1: st.metric("Всего", _n_total)
        with _s2: st.metric("Цены", _n_quotes)
        with _s3: st.metric("Покупка", _n_buy)
        with _s4: st.metric("Продажа", _n_sell)
        st.caption("🔄 30 сек · CLOSE D1")
        if st.session_state.alerts_view_mode == "Карточки":
            for _r in _rows_out:
                st.markdown(_render_alert_card(_r), unsafe_allow_html=True)
        else:
            _tbl_rows = []
            for _r in _rows_out:
                _tbl_rows.append({"Тикер": _r["ticker"], "Кат.": _r["category"],
                                  "Напр.": "🟩" if _r.get("dir")=="BULL" else "🟥" if _r.get("dir")=="BEAR" else "—",
                                  "Движ.": _r.get("move", ""),
                                  "Покупка": _r["lvl_buy"], "ΔП%": _r["buy_dev_pct"],
                                  "Продажа": _r["lvl_sell"], "ΔПр%": _r["sell_dev_pct"],
                                  "Цена": _r["market_price"], "✓П": _r["buy_active"], "✓Пр": _r["sell_active"]})
            _df_out = pd.DataFrame(_tbl_rows)
            def _style_alert_row(_row):
                _styles = []
                for _col in _row.index:
                    _style = ""
                    if _col in ("✓П", "✓Пр"):
                        if _row[_col] is True:
                            _style = "background-color:#0a8f3c;color:#ffffff;font-weight:700;"
                    elif _col == "ΔП%" and _row[_col] is not None:
                        _style = "color:#00a651;font-weight:700;" if _row[_col] <= 0 else "color:#d32f2f;"
                    elif _col == "ΔПр%" and _row[_col] is not None:
                        _style = "color:#00a651;font-weight:700;" if _row[_col] >= 0 else "color:#d32f2f;"
                    _styles.append(_style)
                return _styles
            st.dataframe(
                _df_out.style.apply(_style_alert_row, axis=1).format({
                    "Покупка": "{:,.2f}", "Продажа": "{:,.2f}", "ΔП%": "{:+.2f}%",
                    "ΔПр%": "{:+.2f}%", "Цена": "{:,.2f}",
                    "✓П": lambda v: "✓" if v else "·", "✓Пр": lambda v: "✓" if v else "·",
                }, na_rep="—"),
                use_container_width=True, hide_index=True, height=min(120 + 30 * len(_df_out), 480))
    _render_alerts_live()

# ==================================================================
# ==================== САЙДБАР =====================================
# ==================================================================
def _render_sidebar(deposit, sheet_deposit, risk_pct, margin_util,
                    tariff_found, resolved_tariff, tariff_name_raw,
                    comm_pct_buy, comm_min_buy, comm_pct_sell,
                    summary_all, hot_count, setups, ticker, dec,
                    prices, sheet_meta, commission_meta, fut_ts):
    with st.sidebar:
        st.header("Депозит и риск на сделку")
        st.markdown("База для расчёта объёма позиции и денежного риска.")
        deposit = st.number_input("Депозит, руб.", min_value=0.0, value=float(deposit),
                                  step=1000.0, format="%.2f", key="deposit_input")
        st.markdown(f'<div class="ref"><div class="ref-row">Таблица&nbsp;B1: <b>{fmt_n(sheet_deposit, 2)}</b> руб.</div></div>',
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
        st.markdown("Тикеры БА с опционными уровнями. 🟩 BULL · 🟥 BEAR · 🔔 сигнал.")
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
                em = "🟩" if x["dir"] == "BULL" else "🟥"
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
                dir_label = "🟩 BULL" if s.get("dir") == "BULL" else "🟥 BEAR"
                label = f"{dir_label} {fmt_px(s['a'], dec)}"
                if acols[i].button(label, key=f"apply_ab_{ticker}_{i}", use_container_width=True):
                    st.session_state["_pending_setup"] = {
                        "a": s.get("a"), "b": s.get("b"),
                        "dir": s.get("dir"),
                        "level": s.get("buy_level") if s.get("dir") == "BULL" else s.get("sell_level")
                    }
                    st.rerun()
        point_a = st.number_input("Точка A", value=None, step=0.01, format="%.2f",
                                  placeholder="Точка A", key="point_a_input")
        point_b = st.number_input("Точка B", value=None, step=0.01, format="%.2f",
                                  placeholder="Точка B", key="point_b_input")
        cur_price = prices.get(ticker)
        if point_a is not None and point_b is not None and point_a != point_b and cur_price:
            z, info = determine_zone(cur_price, point_a, point_b)
            lvl = None
            for s in setups:
                if s.get("dir") == ("BULL" if point_a < point_b else "BEAR"):
                    lvl = s.get("buy_level") if s.get("dir") == "BULL" else s.get("sell_level")
                    break
            dir_label = "BULL" if point_a < point_b else "BEAR"
            lvl_state = level_state(cur_price, {"level": lvl, "a": point_a, "dir": dir_label})
            ladder = zone_ladder_html(info, cur_price, lvl, lvl_state, dec)
            if z:
                strategy = get_option_strategy(z, dir_label)
                zcard = f'<div class="zone-card z{z}"><span class="zn">{ZONE_EMOJI[z]} Зона {z}</span><span class="zl">{strategy} · цена {fmt_px(cur_price, dec)}</span></div>'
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

# ==================================================================
# ==================== ГЛАВНЫЙ БЛОК ================================
# ==================================================================
sheet_deposit, sheet_map, sheet_meta, tariff_name_raw = load_sheet_data()
commission_book, commission_meta = load_commissions()
option_comm_book, option_comm_meta = load_option_commissions()

DEFAULT_COMM_PCT = 0.05
DEFAULT_COMM_MIN = 20.0

comm_pct_fut, comm_min_fut, resolved_tariff_fut, tariff_found_fut = resolve_commission(
    tariff_name_raw, commission_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)
comm_pct_opt, comm_min_opt, resolved_tariff_opt, tariff_found_opt = resolve_commission(
    tariff_name_raw, option_comm_book, DEFAULT_COMM_PCT, DEFAULT_COMM_MIN)

level_cells = sum(1 for ss in sheet_map.values() for s in ss if s.get("buy_level") is not None)

# 🔧 Дефолт: Si (фьючерс USD/RUB) — гарантированно есть опционы
st.markdown("**📊 Выбор актива**")
_pc1, _pc2 = st.columns([3, 2])
with _pc1:
    _raw_asset = st.text_input(
        "Тикер", value=st.session_state.get("global_ticker", "Si"),
        key="global_ticker_input", placeholder="Si, RTS, GAZR…").strip()
with _pc2:
    _cat_opts = ["Акция", "Фьючерс", "Валюта", "Товар", "Индекс"]
    _cat_idx = _cat_opts.index(st.session_state.get("global_category", "Фьючерс")) if st.session_state.get("global_category") in _cat_opts else 1
    _asset_type_ui = st.selectbox("Категория", _cat_opts, index=_cat_idx, key="global_category_select")

st.session_state["global_ticker"] = resolve_canonical_asset_code(_raw_asset, _asset_type_ui)
st.session_state["global_category"] = _asset_type_ui

@st.cache_data(ttl=30, show_spinner=False)
def _load_prices(tmap: dict) -> dict:
    prices = {}
    for t, setups in tmap.items():
        cat = setups[0].get("category", "Акция") if setups else "Акция"
        try:
            secid = resolve_underlying_secid(t.upper(), cat)
            if secid:
                eng, mkt = _get_engine_market(cat)
                p = get_last_close_price(secid, eng, mkt)
                if p:
                    prices[t.upper()] = p
        except Exception:
            pass
    return prices

prices = _load_prices(sheet_map)
summary_all = build_summary(sheet_map, prices)
hot_count = sum(1 for x in summary_all if x["state"] == "reached")

deposit, risk_pct, margin_util, point_a, point_b = _render_sidebar(
    st.session_state.get("deposit_input", sheet_deposit), sheet_deposit,
    st.session_state.get("risk_pct_input", 1.0),
    st.session_state.get("margin_util_input", 100),
    tariff_found_opt, resolved_tariff_opt, tariff_name_raw,
    comm_pct_opt, comm_min_opt, comm_pct_opt,
    summary_all, hot_count, sheet_map.get(st.session_state.get("global_ticker", "").upper(), []),
    st.session_state.get("global_ticker", "").upper(), 2,
    prices, sheet_meta, option_comm_meta, time.time())

_pending = st.session_state.pop("_pending_setup", None)
if _pending:
    if _pending.get("a") is not None:
        st.session_state["point_a_input"] = float(_pending["a"])
    if _pending.get("b") is not None:
        st.session_state["point_b_input"] = float(_pending["b"])

with tab_calc:
    _render_calc_tab()
with tab_board:
    _render_board_tab()
with tab_position:
    _render_position_tab()
with tab_alerts:
    _render_alerts_tab()
