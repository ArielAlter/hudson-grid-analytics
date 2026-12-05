"""Streamlit entry point. Run from the repository root."""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.components.ui import style
from app.pages import views

st.set_page_config(page_title="HudsonGrid Analytics", page_icon="🌊", layout="wide")
style()
st.sidebar.markdown(
    '<div class="brand">◈ &nbsp; HudsonGrid</div><div class="subbrand">UTILITY ANALYTICS</div>',
    unsafe_allow_html=True,
)
pages = {
    "Regional intelligence": [
        (views.overview, "Executive overview", "dashboard"),
        (views.geography, "Geographic risk", "map"),
        (views.history, "Outage history", "timeline"),
    ],
    "Decision support": [
        (views.assess, "Risk assessment", "tune"),
        (views.maintenance, "Maintenance priorities", "assignment"),
    ],
    "Assurance": [
        (views.performance, "Model performance", "query_stats"),
        (views.health, "System health", "monitor_heart"),
    ],
}
nav = st.navigation(
    {
        section: [
            st.Page(fn, title=title, icon=f":material/{icon}:", url_path=fn.__name__)
            for fn, title, icon in group
        ]
        for section, group in pages.items()
    }
)
st.sidebar.divider()
st.sidebar.caption("Ariel Alter · Independent portfolio project. Unaffiliated with Central Hudson.")
nav.run()
