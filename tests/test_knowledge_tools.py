"""Hand-checkable counts, upload scope, source mapping and local indexing."""
from base64 import b64encode
from io import BytesIO
from math import log
import json
from unittest.mock import Mock

from docx import Document
import numpy as np
import pytest

from core.keywords import keyword_table, likelihood
from core.preprocessing import PreprocessingConfig
from research.documents import DocumentStore, split_document
from research.execution import registry, TOOL_IDS
from research.models import ChatCompletions
from research.retrieval import Evidence
from research.workbench import Workbench


def test_directional_keywords_and_denominators():
    cfg = PreprocessingConfig()
    df = keyword_table("red red blue blue", "blue blue green green", cfg, 2)
    assert df.word.tolist() == ["red"]
    assert df.target_pmw.tolist() == [500_000]
    assert df.ref_pmw.tolist() == [0]
    assert df.G2.iloc[0] == pytest.approx(2 * (2*log(2) + 2*log(2/3) + 4*log(4/3)))
    assert likelihood(1, 2, 4, 8) == 0
    assert keyword_table("up up", "up up", cfg).empty
    with pytest.raises(ValueError, match="reference"):
        keyword_table("red", "", cfg)
    tools = registry("red red blue blue", cfg, "blue blue green green")
    assert tuple(tools) == TOOL_IDS
    assert tools["keywords"].invoke({"minimum": 2}).equals(df)


def test_import_docx_table_and_paragraphs():
    doc = Document()
    doc.add_paragraph("Evidence from a test paragraph.")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "Sample trials"
    buf = BytesIO()
    doc.save(buf)
    chunks = split_document("test.docx", buf.getvalue())
    assert "Sample trials" in chunks[0]["text"] and "paragraph" in chunks[0]["text"]
    with pytest.raises(ValueError, match="overlap"):
        split_document("x.md", b"word", size=200, overlap=120)
    with pytest.raises(ValueError, match="noText"):
        split_document("file.txt", b"\n\t ")


def test_split_vectorize_delete_and_deduplicate(tmp_path):
    store = DocumentStore(tmp_path)
    data = b"corpuslogic replicable samples in focus. " * 20
    meta = store.ingest("paper.md", data, "personal", 200, 30)
    assert meta["count"] >= 4 and meta["dimensions"] == 1024
    assert meta["model"] == "hash"
    assert store.search("corpuslogic")[0].kind == "personal"
    with pytest.raises(ValueError, match="duplicate"):
        store.ingest("other.txt", data, "personal", 200, 30)
    dense = Mock()
    dense.encode.return_value = np.ones((1, 1024), dtype="float32") / 32
    other = store.ingest("sample.txt", data, "supplements", 200, 30, dense)
    assert dense.encode.call_count == other["count"] and other["model"] != "hash"
    assert store.search("corpuslogic", dense, scopes=["supplements"])[0].kind == "supplements"
    store.delete("personal", meta["id"])
    assert store.inventory() == [other]
    with pytest.raises(ValueError, match="document"):
        store.delete("../../", other["id"])
    with pytest.raises(ValueError, match="document"):
        store.delete("personal", "../paper")


def test_private_evidence_is_never_sent_without_consent(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    w.dispatch(dict(op="upload", name="local.txt", scope="personal",
                    data=b64encode(b"secretword choice of reference corpus").decode()))
    private = w.store.search("secretword")[0]
    source = Evidence("original", "guide", "Source", "", "", "p. 5", "Choose a reference corpus.")
    calls = []

    def respond(self, messages):
        calls.append(messages)
        return json.dumps({"advice": [{"text": "Review your sample.", "sources": [1]}],
                           "steps": [], "unsupported": [], "questions": []})

    monkeypatch.setattr(ChatCompletions, "complete", respond)
    w.dispatch(dict(op="connect", provider="deepseek", model="test", secret="fake", json=True))
    question = "How to choose a reference corpus?"
    reply = w.plan(question, [private, source])
    assert reply.advice[0].sources == [2]
    assert "secretword" not in str(calls) and "local.txt" not in str(calls)
    w.plan(question, [private])
    assert len(calls) == 1 and w.notice == "private"
    w.dispatch(dict(op="system", values={"share": True}))
    assert w.plan(question, [private, source]).advice[0].sources == [1]
    assert "secretword" in str(calls[1])


def test_tool_only_model_plan_pauses_before_invocation(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    monkeypatch.setattr(ChatCompletions, "complete", lambda *args: json.dumps({
        "advice": [], "steps": [{"tool": "keywords", "minimum": 2}],
        "unsupported": [], "questions": [],
    }))
    w.dispatch(dict(op="connect", provider="local", model="mock", secret="", json=True,
                    base="http://127.0.0.1:11434/v1"))
    w.dispatch(dict(op="ask", question="提取关键词表，最低词频 2"))
    job = w.project.job
    assert job.status == "waiting" and job.outputs == []
    w.dispatch(dict(op="confirm", job=job.uid, approved=True))
    assert w.view()["table"]["rows"][0][:3] == ["climate", 15, 1]



def test_discovery_stays_out_of_model_evidence(tmp_path):
    from research.catalog import discover

    row = {"title": "Unique reading suggestion", "doi": "https://doi.org/10.1234/item",
           "topics": ["搭配"], "year": 2021, "by": "Researcher"}
    (tmp_path / "catalog.json").write_text(json.dumps({"works": [row]}), encoding="utf-8")
    assert discover(tmp_path, "请推荐搭配分析论文") == [row]
    assert discover(tmp_path, "Find papers on collocation") == [row]
    assert discover(tmp_path, "搭配分析怎么设置窗口") == []
    w = Workbench(tmp_path)
    w.dispatch(dict(op="ask", question="请推荐搭配分析论文"))
    job = w.view()["job"]
    assert job["reading"] == [row]
    assert row["title"] not in str(job["evidence"])


def test_embedding_includes_the_final_window():
    from research.vectors import Encoder

    encoder = Encoder.__new__(Encoder)
    first, last = Mock(), Mock()
    first.overflowing = [last]
    encoder.tokenizer = Mock()
    encoder.tokenizer.encode_batch.return_value = [first]
    encoder._embed = Mock(side_effect=[np.array([[1., 0.]]), np.array([[0., 1.]])])
    result = encoder.encode(["long document"])
    assert np.allclose(result[0], [2**-.5, 2**-.5])
    assert encoder._embed.call_count == 2

