"""CorpusPilot desktop entry point."""
import streamlit as st

st.set_page_config(page_title="CorpusPilot", page_icon="📊", layout="wide",
                   initial_sidebar_state="collapsed")
from research.ui import render

st.markdown("""<style>
[data-testid=stHeader], [data-testid=stToolbar], #MainMenu, footer {display:none}
[data-testid=stMainBlockContainer] {max-width:none;padding:0;margin:0}
[data-testid=stMain] {overflow:hidden}
[data-testid=stVerticalBlock]{gap:0}
[data-stale=true]{opacity:1!important;transition:none!important}
</style>""", unsafe_allow_html=True)
render()
