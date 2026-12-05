"""Streamlit entry point. Run from the repository root."""

import sqlite3
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.components.ui import style
from app.pages import views

st.set_page_config(
    page_title="HudsonGrid Analytics",
    page_icon=str(Path(__file__).parent / "assets/mark.png"),
    layout="wide",
)
style()
st.logo(
    str(Path(__file__).parent / "assets/wordmark.png"),
    size="large",
    icon_image=str(Path(__file__).parent / "assets/mark.png"),
)
pages = {
    "Regional intelligence": [
        (views.overview, "Executive overview", "dashboard"),
        (views.geography, "Geographic risk", "map"),
        (views.history, "Outage history", "timeline"),
    ],
    "Decision support": [
        (views.assess, "Storm Simulation Lab", "tune"),
        (views.maintenance, "Maintenance priorities", "assignment"),
    ],
    "Assurance": [
        (views.performance, "Model performance", "query_stats"),
        (views.health, "System health", "monitor_heart"),
        (views.about, "About HudsonGrid", "info"),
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
try:
    nav.run()
except (OSError, sqlite3.DatabaseError):
    import logging

    logging.getLogger(__name__).exception("Snapshot read failed")
    st.error(
        "The bundled snapshot could not be read. Restore the committed database or run python -m src.refresh."
    )
st.divider()
st.caption(
    "Independent portfolio project developed by Ariel Alter. Inspired by electric utility analytics use cases. Not affiliated with Central Hudson Gas & Electric."
)
