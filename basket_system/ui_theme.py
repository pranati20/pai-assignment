"""Visual theme for the Streamlit dashboard: CSS, page headers and styled widgets."""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif; }
.stApp {
    background:
        radial-gradient(900px 500px at 85% -10%, rgba(45,212,191,.20), transparent 60%),
        radial-gradient(700px 500px at -5% 20%, rgba(251,146,60,.14), transparent 60%),
        #f6f9fc;
}
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1280px; }

/* ---- sidebar ---- */
section[data-testid="stSidebar"] {
    background: rgba(255,255,255,.80); backdrop-filter: blur(14px);
    border-right: 1px solid rgba(15,23,42,.08);
}
section[data-testid="stSidebar"] hr { border-color: rgba(15,23,42,.10); }
section[data-testid="stSidebar"] code { background: rgba(45,212,191,.16); color: #0f766e; }
section[data-testid="stSidebar"] div[role="radiogroup"] { gap: 3px; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 10px 14px; border-radius: 12px; width: 100%; transition: all .18s;
    border: 1px solid transparent; color: #475569;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background: rgba(15,23,42,.05); color: #0f172a;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: linear-gradient(90deg, rgba(45,212,191,.18), rgba(45,212,191,.03));
    border-color: rgba(45,212,191,.45); color: #0f172a; font-weight: 600;
    box-shadow: inset 3px 0 0 #2dd4bf;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child { display: none; }
.brand { display:flex; align-items:center; gap:12px; margin: 4px 0; }
.brand .logo { width:44px; height:44px; border-radius:14px; display:grid; place-items:center;
    font-size:22px; background: linear-gradient(135deg,#2dd4bf,#fb923c);
    box-shadow: 0 6px 20px rgba(45,212,191,.35); }
.brand .name { font-weight:800; font-size:1.05rem; color:#0f172a; line-height:1.15; letter-spacing:-.01em; }
.brand .sub { font-size:.72rem; color:#0f766e; letter-spacing:.06em; text-transform:uppercase; }

/* ---- page header ---- */
.page-hero {
    position: relative; overflow: hidden;
    background: linear-gradient(135deg, rgba(45,212,191,.16), rgba(251,146,60,.12) 70%, rgba(255,255,255,.7));
    border: 1px solid rgba(15,23,42,.08); border-radius: 22px;
    padding: 28px 32px; margin-bottom: 1.5rem;
    box-shadow: 0 12px 34px rgba(15,23,42,.10);
}
.page-hero::after { content:""; position:absolute; right:-60px; top:-60px; width:220px; height:220px;
    border-radius:50%; background: radial-gradient(circle, rgba(45,212,191,.35), transparent 70%); }
.page-hero h1 { font-size: 1.85rem; font-weight: 800; margin:0; padding:0; letter-spacing:-.02em;
    background: linear-gradient(90deg,#0f172a,#0f766e 60%,#c2410c); -webkit-background-clip:text;
    background-clip:text; -webkit-text-fill-color: transparent; }
.page-hero p { color: #475569; margin: 6px 0 0; font-size: .95rem; position:relative; z-index:1; }

/* ---- KPI cards ---- */
div[data-testid="stMetric"] {
    background: linear-gradient(160deg, rgba(255,255,255,.95), rgba(255,255,255,.65));
    border: 1px solid rgba(15,23,42,.08); border-radius: 18px; padding: 18px 20px;
    backdrop-filter: blur(10px); box-shadow: 0 8px 24px rgba(15,23,42,.08);
    transition: transform .2s, border-color .2s;
}
div[data-testid="stMetric"]:hover { transform: translateY(-3px); border-color: rgba(45,212,191,.5); }
div[data-testid="stMetricLabel"] { color: #475569 !important; font-size:.74rem;
    text-transform: uppercase; letter-spacing:.08em; }
div[data-testid="stMetricValue"] { font-weight: 800; letter-spacing:-.02em;
    background: linear-gradient(90deg,#0f766e,#c2410c); -webkit-background-clip:text;
    background-clip:text; -webkit-text-fill-color: transparent; }

/* ---- headings ---- */
h2, h3 { font-weight: 700 !important; letter-spacing: -.01em; }

/* ---- tabs ---- */
div[data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid rgba(15,23,42,.10); }
button[data-baseweb="tab"] { border-radius: 10px 10px 0 0; padding: 9px 16px; font-weight: 500; color:#475569; }
button[data-baseweb="tab"][aria-selected="true"] { color: #0f766e; font-weight: 700;
    background: rgba(45,212,191,.08); }

/* ---- cards ---- */
div[data-testid="stDataFrame"], div[data-testid="stArrowVegaLiteChart"], div[data-testid="stVegaLiteChart"] {
    background: rgba(255,255,255,.75); border:1px solid rgba(15,23,42,.08);
    border-radius: 18px; padding: 10px; box-shadow: 0 8px 24px rgba(15,23,42,.08);
}
div[data-testid="stForm"] { background: rgba(255,255,255,.75); border:1px solid rgba(15,23,42,.08); border-radius:18px; }
details { background: rgba(255,255,255,.75); border-radius:14px !important; border:1px solid rgba(15,23,42,.08) !important; }

/* ---- buttons / inputs ---- */
.stButton > button, .stDownloadButton > button {
    border-radius: 12px; font-weight: 600; padding: .5rem 1.2rem; transition: all .18s;
    background: #fff; border: 1px solid rgba(15,23,42,.18); color:#0f172a;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-2px); border-color:#14b8a6; box-shadow: 0 8px 22px rgba(20,184,166,.25);
}
.stButton > button[kind="primary"] { background: linear-gradient(135deg,#2dd4bf,#14b8a6 55%,#fb923c);
    border:none; color:#06201c; font-weight:700; }
div[data-baseweb="input"], div[data-baseweb="select"] > div, textarea { border-radius: 12px !important; }
div[data-testid="stAlert"] { border-radius: 14px; }
::-webkit-scrollbar { width:10px; height:10px; } ::-webkit-scrollbar-thumb { background:#cbd5e1; border-radius:8px; }
</style>
"""


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "", icon: str = "") -> None:
    sub = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(f'<div class="page-hero"><h1>{title}</h1>{sub}</div>',
                unsafe_allow_html=True)


def brand() -> None:
    st.sidebar.markdown(
        '<div class="brand"><div><div class="name">Basket Analytics</div>'
        '<div class="sub">AI-Ready Data System</div></div></div>', unsafe_allow_html=True)
