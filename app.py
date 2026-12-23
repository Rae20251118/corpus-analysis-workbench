"""CorpusPilot desktop entry point."""
import streamlit as st

st.set_page_config(page_title="CorpusPilot", page_icon="📊", layout="wide",
                   initial_sidebar_state="collapsed")

from research import data_dir
from research.ui import render

# The prebuilt semantic index ships with the repository; fetch the ignored
# BGE-M3 weights on first run so OCR and vector retrieval work out of the box.
folder = data_dir()
if (folder / "vectors.ready").is_file() and not (folder / "bge-m3" / "model_quantized.onnx").is_file():
    from research.bootstrap import semantic_model
    try:
        with st.spinner("First run: downloading the BGE-M3 semantic model (~570 MB)…"):
            semantic_model(folder)
    except Exception:
        st.warning("Semantic model download failed; keyword retrieval stays available.")

st.markdown("""<style>
[data-testid=stHeader], [data-testid=stToolbar], #MainMenu, footer {display:none}
[data-testid=stMainBlockContainer] {max-width:none;padding:0;margin:0}
[data-testid=stMain] {overflow:hidden}
[data-testid=stVerticalBlock]{gap:0}
[data-stale=true]{opacity:1!important;transition:none!important}
</style>""", unsafe_allow_html=True)
render()
