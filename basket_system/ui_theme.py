"""Visual theme for the Streamlit dashboard: CSS, page headers and styled widgets."""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Inter', 'Segoe UI', sans-serif; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1280px; }

/* ---- sidebar ---- */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1e1b4b 0%, #312e81 100%);
}
section[data-testid="stSidebar"] * { color: #e0e7ff; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.15); }
section[data-testid="stSidebar"] code { background: rgba(255,255,255,.12); color: #fff; }
section[data-testid="stSidebar"] div[role="radiogroup"] { gap: 2px; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 9px 12px; border-radius: 10px; width: 100%; transition: background .15s;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: rgba(255,255,255,.08); }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: rgba(255,255,255,.18); font-weight: 600;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child { display: none; }
.brand { display:flex; align-items:center; gap:12px; margin: 4px 0 4px; }
.brand .logo { width:42px; height:42px; border-radius:12px; display:grid; place-items:center;
    font-size:22px; background: linear-gradient(135deg,#818cf8,#c084fc); }
.brand .name { font-weight:700; font-size:1.05rem; color:#fff; line-height:1.15; }
.brand .sub { font-size:.72rem; color:#a5b4fc; }

/* ---- page header ---- */
.page-hero {
    background: linear-gradient(120deg, #4f46e5 0%, #7c3aed 60%, #c026d3 120%);
    border-radius: 18px; padding: 26px 30px; margin-bottom: 1.4rem; color: #fff;
    box-shadow: 0 10px 30px rgba(79,70,229,.25);
}
.page-hero h1 { color:#fff; font-size: 1.75rem; font-weight: 700; margin:0; padding:0; }
.page-hero p { color: rgba(255,255,255,.85); margin: 6px 0 0; font-size: .95rem; }

/* ---- KPI cards ---- */
div[data-testid="stMetric"] {
    background: #fff; border: 1px solid #e6e8f2; border-radius: 14px;
    padding: 16px 18px; box-shadow: 0 2px 8px rgba(30,34,53,.04);
    border-left: 4px solid #6366f1;
}
div[data-testid="stMetric"] label, div[data-testid="stMetricLabel"] {
    color: #6b7194 !important; font-size: .78rem; text-transform: uppercase; letter-spacing: .04em;
}
div[data-testid="stMetricValue"] { font-weight: 700; color: #1e2235; }

/* ---- headings ---- */
h2, h3 { font-weight: 650 !important; color: #1e2235; letter-spacing: -.01em; }

/* ---- tabs ---- */
div[data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid #e3e6f2; }
button[data-baseweb="tab"] { border-radius: 10px 10px 0 0; padding: 8px 16px; font-weight: 500; }
button[data-baseweb="tab"][aria-selected="true"] { color: #4f46e5; font-weight: 600; background: #eef0ff; }

/* ---- cards: charts, dataframes, forms, expanders ---- */
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
div[data-testid="stDataFrame"], div[data-testid="stArrowVegaLiteChart"], div[data-testid="stVegaLiteChart"] {
    background:#fff; border:1px solid #e6e8f2; border-radius:14px; padding:8px;
    box-shadow: 0 2px 8px rgba(30,34,53,.04);
}
div[data-testid="stForm"] { background:#fff; border:1px solid #e6e8f2; border-radius:14px; }
details { background:#fff; border-radius:12px !important; border:1px solid #e6e8f2 !important; }

/* ---- buttons / inputs ---- */
.stButton > button, .stDownloadButton > button {
    border-radius: 10px; font-weight: 600; padding: .5rem 1.1rem; transition: all .15s;
    border: 1px solid #d5d9ee;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-1px); box-shadow: 0 4px 12px rgba(79,70,229,.2); border-color:#6366f1;
}
.stButton > button[kind="primary"] { background: linear-gradient(135deg,#4f46e5,#7c3aed); border:none; color:#fff; }
div[data-baseweb="input"], div[data-baseweb="select"] > div, textarea { border-radius: 10px !important; }
div[data-testid="stAlert"] { border-radius: 12px; }
</style>
"""


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "", icon: str = "") -> None:
    sub = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(f'<div class="page-hero"><h1>{icon} {title}</h1>{sub}</div>',
                unsafe_allow_html=True)


def brand() -> None:
    st.sidebar.markdown(
        '<div class="brand"><div class="logo">🛒</div><div><div class="name">Basket Analytics</div>'
        '<div class="sub">AI-Ready Data System</div></div></div>', unsafe_allow_html=True)
