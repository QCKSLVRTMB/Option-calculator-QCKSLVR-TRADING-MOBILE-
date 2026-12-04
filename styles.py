# styles.py — CSS стили (перенесены из калькулятора фьючерсов "11")

APP_CSS = """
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
.block-container{padding-top:1.4rem;padding-bottom:1.1rem;max-width:760px;}
#MainMenu,footer{visibility:hidden;}
header[data-testid="stHeader"]{display:none;}

/* ── Заголовок ── */
.app-title{display:flex;align-items:center;justify-content:space-between;gap:10px;background:linear-gradient(104deg,var(--ink) 0%,var(--ink2) 46%,#22357A 100%);color:#fff;border-radius:10px;padding:8px 12px;margin-bottom:9px;box-shadow:0 6px 18px -10px rgba(11,18,32,.75);}
.app-title-main{flex:1;min-width:0;}
.app-title h1{font-size:.95rem;font-weight:700;margin:0;letter-spacing:.2px;}
.app-title .sub{font-size:.63rem;color:#9FB2D8;font-family:var(--mono);letter-spacing:.4px;}
.app-title .pulse{font-size:.63rem;font-family:var(--mono);background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.20);border-radius:999px;padding:2px 8px;color:#DCE6FF;white-space:nowrap;flex-shrink:0;}
.app-title .pulse b{color:#FFD27A;}

/* ── Вкладки ── */
div[data-testid="stTabs"] > div:first-child{overflow-x:auto!important;flex-wrap:nowrap!important;scrollbar-width:none;gap:1px;padding-bottom:1px;}
div[data-testid="stTabs"] > div:first-child::-webkit-scrollbar{display:none;}
div[data-testid="stTabs"] button[role="tab"]{padding:4px 6px!important;font-size:.68rem!important;white-space:nowrap;min-height:28px;line-height:1.1;}

/* ── Колонки / поля / кнопки ── */
div[data-testid="stHorizontalBlock"]{gap:.25rem!important;}
div[data-testid="stTextInput"] input,div[data-testid="stNumberInput"] input,div[data-testid="stSelectbox"] div[data-baseweb="select"]>div,div[data-testid="stDateInput"] input{font-size:14px!important;min-height:30px!important;padding:2px 6px!important;}
div[data-testid="stNumberInput"] button{min-height:30px!important;padding:0 4px!important;}
div[data-testid="stButton"]>button,div[data-testid="stDownloadButton"]>button,div[data-testid="stFormSubmitButton"]>button,div[data-testid="stPopover"]>button{min-height:30px!important;font-size:.75rem!important;padding:2px 8px!important;border-radius:8px;font-weight:600;transition:transform .1s ease,border-color .1s ease;}
div[data-testid="stMetric"]>div{padding:3px 5px!important;}
div[data-testid="stMetricValue"]{font-size:.9rem!important;}
div[data-testid="stMetricLabel"]{font-size:.62rem!important;}
details{margin-bottom:.2rem;}
div[data-testid="stExpander"]>details>summary{padding:4px 8px!important;font-size:.78rem;min-height:30px;}

/* ── Центрирование ячеек ── */
div[data-testid="stDataEditor"] td,div[data-testid="stDataEditor"] th,div[data-testid="stDataFrame"] td,div[data-testid="stDataFrame"] th,div[data-testid="stDataEditor"] [role="gridcell"],div[data-testid="stDataFrame"] [role="gridcell"]{text-align:center!important;justify-content:center!important;}
div[data-testid="stDataEditor"] td input,div[data-testid="stDataEditor"] [role="gridcell"] input{text-align:center!important;}

/* ── Форма ── */
[data-testid="stForm"]{border:1px solid var(--line)!important;border-radius:10px!important;padding:6px 8px!important;}
[data-testid="stForm"] label{font-size:.68rem!important;margin-bottom:1px!important;}

/* ── Сайдбар (как в "11") ── */
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#FFFFFF 0%,#F5F8FD 100%);border-right:1px solid var(--line);}
section[data-testid="stSidebar"] h2{font-size:.86rem!important;font-weight:700;color:var(--ink);margin:.2rem 0 .1rem!important;padding:0!important;}
section[data-testid="stSidebar"] h2::before{content:"";display:inline-block;width:3px;height:12px;background:linear-gradient(180deg,var(--info),var(--long));border-radius:2px;margin-right:7px;vertical-align:-1px;}
section[data-testid="stSidebar"] p{font-size:.7rem;color:var(--muted);margin-bottom:.45rem;}
section[data-testid="stSidebar"] hr{margin:.55rem 0;border-color:var(--line);}
.lbl{font-size:.6rem;font-weight:700;letter-spacing:.7px;text-transform:uppercase;color:var(--muted);margin:6px 0 3px;}
.ref{background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:5px 8px;margin:4px 0 6px;}
.ref-row{font-family:var(--mono);font-size:.68rem;color:var(--ink2);padding:2px 0;border-bottom:1px dashed var(--line);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.ref-row:last-child{border-bottom:none;}
.ref-row b.L{color:var(--long-deep);} .ref-row b.S{color:var(--short-deep);}
.ref-row .lv{color:#8A5308;}

/* ── Полоска метрик ── */
.strip{display:flex;background:var(--surface);border:1px solid var(--line);border-radius:9px;overflow:hidden;margin-bottom:8px;box-shadow:0 1px 0 rgba(11,18,32,.03);}
.strip .cell{flex:1;padding:6px 8px;text-align:center;border-left:1px solid var(--line);min-width:0;}
.strip .cell:first-child{border-left:none;}
.strip .k{display:block;font-size:.58rem;letter-spacing:.7px;text-transform:uppercase;color:var(--muted);}
.strip .v{display:block;font-family:var(--mono);font-size:.86rem;font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.strip.tint{background:linear-gradient(96deg,#EEF3FF 0%,#F4FAF7 100%);}

/* ── Чипы ── */
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:2px 0 7px;}
.chip{font-family:var(--mono);font-size:.7rem;font-weight:700;border-radius:999px;padding:3px 10px;border:1px solid var(--line);background:var(--surface);color:var(--ink);font-variant-numeric:tabular-nums;}
.chip.ok{background:var(--long-soft);border-color:#A9DFCB;color:var(--long-deep);}
.chip.bad{background:var(--short-soft);border-color:#EFB3B3;color:var(--short-deep);}
.chip.warn{background:var(--warn-soft);border-color:#EBC98A;color:#8A5308;}
.chip.info{background:var(--info-soft);border-color:#B9C6F7;color:#1E3A8A;}
.chip.mini{font-size:.62rem;padding:2px 8px;}

/* ── Лестница зон A/B ── */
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
.src-tag{font-size:.58rem;letter-spacing:.5px;text-transform:uppercase;color:var(--warm);font-family:var(--mono);}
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
.lvl-line{font-size:.68rem;font-family:var(--mono);color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:4px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.lvl-line.hit{background:var(--warn-soft);border-color:#E3B96B;color:#7A4B06;font-weight:700;}
.lvl-line.off{color:var(--muted);}
.hit-banner{display:flex;align-items:center;gap:8px;background:linear-gradient(98deg,#FDF1D8,#FFF9EC);border:1px solid #E3B96B;border-left:4px solid var(--warn);border-radius:8px;padding:6px 10px;margin-bottom:8px;font-size:.74rem;color:#7A4B06;font-weight:600;font-family:var(--mono);}
.hit-banner .b{font-size:.9rem;}

/* ── Сводка по активам ── */
.sum-head{display:flex;gap:5px;align-items:center;margin:2px 0 4px;flex-wrap:wrap;}
.badge{font-family:var(--mono);font-size:.62rem;font-weight:700;border-radius:999px;padding:2px 8px;background:var(--surface2);color:var(--ink2);border:1px solid var(--line);}
.badge.hot{background:var(--warn-soft);border-color:#E3B96B;color:#7A4B06;}
.sum{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:3px 5px;max-height:264px;overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:#9AA9C4 var(--surface2);}
.sum::-webkit-scrollbar{width:8px;}
.sum::-webkit-scrollbar-track{background:var(--surface2);border-radius:8px;}
.sum::-webkit-scrollbar-thumb{border-radius:8px;background:linear-gradient(180deg,var(--info),var(--long));}
.sum-row{display:flex;align-items:center;gap:5px;padding:4px;border-bottom:1px dashed var(--line);font-size:.7rem;line-height:1.15;}
.sum-row:last-child{border-bottom:none;}
.sum-row.hot{background:linear-gradient(96deg,var(--warn-soft),rgba(253,241,216,0));border-radius:5px;border-bottom-color:#EBC98A;}
.sum-row .tk{font-family:var(--mono);font-weight:700;color:var(--ink);letter-spacing:.2px;}
.sum-row .cat{font-family:var(--mono);font-size:.6rem;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0;}
.sum-row .zn{font-size:.72rem;}
.sum-row .bell{font-family:var(--mono);font-size:.6rem;font-weight:700;color:#7A4B06;background:#FBE3B4;border:1px solid #E3B96B;border-radius:4px;padding:0 4px;white-space:nowrap;}
.sum-row .off{font-family:var(--mono);font-size:.58rem;color:var(--muted);background:var(--surface2);border-radius:4px;padding:0 4px;}
.sum-empty{font-size:.68rem;color:var(--muted);padding:6px 4px;font-family:var(--mono);}
.meta-note{font-family:var(--mono);font-size:.6rem;color:var(--warm);margin-top:4px;}

/* ── Радио-переключатели ── */
.stRadio div[role="radiogroup"]{gap:8px;}
.stRadio div[role="radiogroup"]>label{border-radius:8px;padding:6px 18px!important;font-weight:700;letter-spacing:.4px;transition:transform .12s ease,box-shadow .12s ease;}
.stRadio div[role="radiogroup"]>label:has(input[value="Call"]){background:var(--long-soft);border:2px solid var(--long);color:var(--long-deep);}
.stRadio div[role="radiogroup"]>label:has(input[value="Put"]){background:var(--short-soft);border:2px solid var(--short);color:var(--short-deep);}
.stRadio div[role="radiogroup"]>label:has(input[value="Call"]:checked){background:linear-gradient(100deg,var(--long),#12B981);color:#fff;box-shadow:0 5px 14px -7px rgba(14,159,110,.9);transform:translateY(-1px);}
.stRadio div[role="radiogroup"]>label:has(input[value="Put"]:checked){background:linear-gradient(100deg,var(--short),#F05252);color:#fff;box-shadow:0 5px 14px -7px rgba(224,36,36,.9);transform:translateY(-1px);}
.stRadio div[role="radiogroup"]>label p{font-size:.8rem;font-weight:700;}

/* ── Мобильная адаптация ── */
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
.strip .v{font-size:.78rem;}
.chip.mini{font-size:.58rem;padding:1px 6px;}
}
@media (max-width:360px){
.desk{grid-template-columns:118px 1fr;}
.lad-tick{font-size:.52rem;}
.app-title h1{font-size:.72rem;}
.app-title .sub{font-size:.5rem;}
.app-title .pulse{font-size:.52rem;padding:1px 6px;}
}
"""
