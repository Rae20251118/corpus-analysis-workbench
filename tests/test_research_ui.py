"""Integration tests for the UI contract and session-local LangGraph flow."""
from base64 import b64encode, b64decode
from io import BytesIO
import json

import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from research import ROOT
from research.assistant import EXPERT_ROLE
from research.models import ChatCompletions
from research.workbench import Workbench


def send(w, op, **params):
    w.dispatch(dict(op=op, **params))
    return w.view()


def test_streamlit_boot(monkeypatch, tmp_path):
    monkeypatch.setenv("CORPUSPILOT_DATA", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert app.session_state.workbench.view()["sample"]


def test_key_isolation_and_explicit_submission(monkeypatch, tmp_path):
    calls = []

    def complete(self, messages, **kwargs):
        calls.append((self.base, self.model, self.key, messages))
        if kwargs.get("max_tokens") == 128:
            return '{"ok": true}'
        return json.dumps({
            "advice": [{"text": "Check genre.", "sources": [1]}],
            "steps": [], "questions": [], "unsupported": [],
        })

    monkeypatch.setattr(ChatCompletions, "complete", complete)
    w = Workbench(tmp_path)
    independent = Workbench(tmp_path)
    send(w, "language", lang="en")
    send(w, "connect", provider="deepseek", secret="demo-provider-1",
         model="deepseek-flash", json=True, test=True)
    assert len(calls) == 1 and "evidence" not in str(calls[0][3])
    send(w, "connect", provider="qwen", secret="demo-provider-2",
         model="qwen-plus", json=True, test=False)
    assert len(calls) == 1
    result = send(w, "ask", question="How to choose a reference corpus for keyword analysis?")
    assert calls[-1][1:3] == ("qwen-plus", "demo-provider-2")
    assert calls[-1][3][0]["content"].startswith(EXPERT_ROLE)
    assert "in English" in calls[-1][3][0]["content"]
    assert "demo-provider-" not in json.dumps(result)
    assert w.project.text("target") not in str(calls[-1][3])
    assert independent.client is None
    assert send(w, "forget")["model"] == ""
    assert w.client is None and w.project.job is None


@pytest.mark.parametrize("question", [
    "统计词频，再检索 climate 的 KWIC，左右各 3 词。",
    "Count word frequencies and find KWIC for climate with a window of 3.",
])
def test_confirm_and_export(tmp_path, question):
    w = Workbench(tmp_path)
    first = send(w, "ask", question=question)
    assert first["job"]["status"] == "waiting"
    assert first["job"]["stages"] == ["identify", "retrieve", "plan"]
    assert "kwic" not in first["counts"]
    uid = first["job"]["id"]
    last = send(w, "confirm", job=uid, approved=True)
    assert last["job"]["status"] == "complete"
    assert last["job"]["stages"][-4:] == ["confirm", "execute", "check", "deliver"]
    assert last["tab"] == "kwic" and last["counts"]["kwic"] == 15
    with pytest.raises(ValueError, match="stale"):
        send(w, "confirm", job=uid, approved=True)
    send(w, "manual", step={"tool": "keywords", "minimum": 2})
    wb = load_workbook(BytesIO(b64decode(send(w, "export")["download"])))
    assert wb["Keywords"]["A2"].value == "climate"
    assert wb["KWIC"].max_row == 16 and "ResearchSettings" in wb
    assert send(w, "language", lang="en")["download"] is None


def test_reject_stale_cancel_and_disabled(tmp_path):
    w = Workbench(tmp_path)
    question = "提取关键词，最低词频 2"
    uid = send(w, "ask", question=question)["job"]["id"]
    v = send(w, "confirm", job=uid, approved=False)
    assert v["job"]["status"] == "cancelled" and "keywords" not in v["counts"]
    send(w, "tools", enabled=["frequency"])
    assert send(w, "ask", question=question)["job"]["status"] == "disabled"
    uid = send(w, "ask", question="统计词频")["job"]["id"]
    send(w, "system", values={"size": 450, "overlap": 50})
    with pytest.raises(ValueError, match="stale"):
        send(w, "confirm", job=uid, approved=True)
    with pytest.raises(ValueError):
        send(w, "system", values={"expert": "override"})
    with pytest.raises(ValueError):
        send(w, "system", values={"overlap": 300})
    assert w.settings.overlap == 50


def test_projects_and_user_corpus(tmp_path):
    w = Workbench(tmp_path)
    original = w.view()["chart"]
    send(w, "new", name="Study")
    assert not w.view()["files"]
    text = (ROOT / "sample_data" / "sample_corpus.txt").read_bytes()
    send(w, "corpus", slot="target", name="test.txt", data=b64encode(text).decode())
    assert send(w, "manual", step={"tool": "keywords", "minimum": 1})["job"]["status"] == "needsReference"
    v = send(w, "manual", step={"tool": "kwic", "query": "fox", "window": 2})
    assert [row[1] for row in v["table"]["rows"]] == [4, 11]
    assert v["stats"]["total_tokens"] == 18
    v = send(w, "preprocess", **{**v["config"], "lowercase": False})
    assert v["job"] is None and "kwic" not in v["counts"]
    assert send(w, "switch", index=0)["chart"] == original
    v = send(w, "corpus", slot="target", name="test.txt", data=b64encode(text).decode())
    assert not v["sample"] and v["refSize"] == 0

