"""Bilingual interface for conversational research, annotation and figures."""
from pathlib import Path

import streamlit as st

from . import data_dir
from .models import AssistantError
from core.programs import ProgramError
from .workbench import Workbench

HERE = Path(__file__).parent


def asset(name):
    return (HERE / name).read_text(encoding="utf-8-sig")


component = st.components.v2.component(
    "corpus_pilot", html='<div id="cp"></div>',
    css=asset("workbench.css"), js=asset("workbench.js"),
)


def receive():
    work = st.session_state.workbench
    event = st.session_state["pilot"].action
    if not event:
        return
    try:
        work.dispatch(event)
    except ProgramError as exc:
        work.notice = str(exc)
    except AssistantError as exc:
        work.notice = "modelError"
        if work.lang == "zh":
            work.notice = "modelError|" + str(exc)
    except PermissionError:
        work.notice = "storageError"
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Action %s failed (%s)", event.get("op"), type(exc).__name__)
        # Never return raw provider, file, or validation errors to the browser.
        code = str(exc) if type(exc) is ValueError else ""
        work.notice = code if code in {
            "format", "noText", "duplicate", "size", "overlap", "quality", "markerSpan", "layers",
            "noTokens", "stale", "vectors", "reference", "encrypted", "tagger", "pattern", "consent", "longExample",
        } else {"system": "overlap", "corpus": "corpusError", "manual": "params",
                "upload": "documentError", "ask": "taskError"}.get(event.get("op"), "error")


def render():
    if "workbench" not in st.session_state:
        st.session_state.workbench = Workbench(data_dir())
    component(key="pilot", data=st.session_state.workbench.view(),
              on_action_change=receive, height="content")

