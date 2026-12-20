"""Fast tests run against the packaged cards without network access or a model."""

from hashlib import sha256
import json
from unittest.mock import Mock

import pytest

from core.preprocessing import PreprocessingConfig
from research import KNOWLEDGE
from research.assistant import AssistantError, Reply, advise
from research.build import ensure_file, split_page
from research.execution import execute
from research.retrieval import Library
from research.vectors import page_descriptors, ready


@pytest.fixture
def library(tmp_path):
    return Library(tmp_path)


@pytest.mark.parametrize(("question", "expected"), [
    ("怎样计算每百万词的标准化词频？", "normalize"),
    ("COHA 的历时变化", "diachronic"),
    ("CCL 的古代汉语语料", "ccl"),
    ("BNC2014 的口语转写", "bnc2014"),
    ("CLEC 适合失误分析吗？", "clec"),
    ("什么是语言学？", "linguistics"),
    ("北语 BCC 的频道", "bcc"),
    ("ICLE 的作文", "icle"),
    ("UD 依存关系标注", "ud"),
    ("去哪里查小语种语法书", "glottolog"),
    ("什么是 KWIC？", "kwic"),
    ("如何选 MI、T-score 和 LogDice？", "association"),
    ("如何设计一项比较两组新闻语料的研究？请说明抽样和标注步骤。", "sampling"),
    ("如何估计查全率与查准率？", "precision"),
    ("什么是会话含义？", "semantics"),
    ("What is an implicature?", "semantics"),
])
def test_retrieval(library, question, expected):
    hits = library.search(question, limit=3)
    assert expected in [h.id for h in hits]
    assert all(h.url.startswith("https://") and h.locator for h in hits)


def test_no_evidence_no_generation(library):
    model, dense = Mock(), Mock()
    for q in ("", "如何给汽车换轮胎", "量子力学和广义相对论", "what is the capital of france"):
        assert not library.search(q, vector_search=dense)
        with pytest.raises(AssistantError):
            advise(q, [], model)
    dense.assert_not_called()
    model.complete.assert_not_called()


def test_catalog_not_evidence_and_stale_manifest(tmp_path):
    (tmp_path / "catalog.json").write_text('{"works":[{"title":"mysteryword"}]}')
    assert not Library(tmp_path).search("mysteryword")
    (tmp_path / "passages.json").write_text('{"manifest":"old","chunks":[]}')
    with pytest.raises(ValueError, match="清单"):
        Library(tmp_path)
    (tmp_path / "vectors.ready").write_text("old")
    assert not ready(tmp_path)


def test_passage_identity_and_page_reranking(tmp_path):
    chunks = [
        {"id": f"kroeger2022-{n}-1", "source": "kroeger2022", "heading": "Presupposition",
         "page": n, "text": "Presupposition in a sentence."} for n in [56, 57]
    ]
    data = {"manifest": sha256((KNOWLEDGE / "sources.json").read_bytes()).hexdigest(), "chunks": chunks}
    (tmp_path / "passages.json").write_text(json.dumps(data))
    library = Library(tmp_path)
    assert library.pages == 2
    assert len(list(page_descriptors(chunks))) == 2
    hits = library.search("presupposition", vector_search=lambda _: [("kroeger2022-57", 0.8)])
    page = next(h for h in hits if h.page_id)
    assert page.page_id == "kroeger2022-57"
    assert page.pdf.endswith("#page=57") and page.license == "CC BY-SA 4.0"


def test_build_checks_checksum_and_removes_extraction_artifacts(tmp_path):
    path = tmp_path / "test.pdf"
    path.write_bytes(b"different edition")
    with pytest.raises(ValueError, match="SHA-256"):
        ensure_file(path, "https://example.org", "bad", False)
    text = "A useful inves\x02tigation of research ques-\ntions about language variation. " * 30
    rows = list(split_page(text + "\nReferences\n" + "unrelated content " * 15))
    assert len(rows) > 1 and all(len(r) <= 1250 for r in rows)
    assert "investigation of research questions" in rows[0]
    assert "unrelated" not in "".join(rows)


def response(steps, sources=None):
    return json.dumps({"advice": [{"text": "参考语境。", "sources": sources or [1]}],
                       "steps": steps, "questions": [], "unsupported": []})


@pytest.mark.parametrize("invalid", [
    "not JSON",
    response([], [16]),
    response([], [0]),
    response([{"tool": "shell"}]),
    response([{"tool": "frequency", "filename": "outside.txt"}]),
    response([{"tool": "kwic", "query": "fox", "window": True}]),
    response([{"tool": "kwic", "query": "fox", "window": 51}]),
    response([{"tool": "kwic", "query": "invented", "window": 2}]),
    response([{"tool": "ngrams", "n": 4}]),
    response([{"tool": "collocations", "query": "fox", "left": 0,
               "right": 0, "minimum": 2, "sort": "MI"}]),
])
def test_bad_plan_never_runs(invalid, library):
    model = Mock()
    model.complete.return_value = invalid
    with pytest.raises(AssistantError, match="两次"):
        advise("KWIC fox", library.search("kwic"), model)
    assert model.complete.call_count == 2


def test_confirmed_tools_and_minimal_chat_payload(library):
    steps = [
        {"tool": "frequency"}, {"tool": "kwic", "query": "fox", "window": 1},
        {"tool": "ngrams", "n": 2},
        {"tool": "collocations", "query": "fox", "left": 1, "right": 1, "minimum": 1, "sort": "FreqLR"},
    ]
    model = Mock()
    model.complete.side_effect = ["", response(steps)]
    q = "统计词频和二元组，查询 'fox' 的 KWIC 和左右 1 词的搭配，最低频次 1，按共现频次。"
    reply = advise(q, library.search(q), model)
    payload = json.loads(model.complete.call_args.args[0][1]["content"])
    assert set(payload) == {"question", "evidence"}
    assert 1 <= len(payload["evidence"]) <= 5
    corpus = "red FOX red fox privatecontent"
    assert "privatecontent" not in str(model.complete.call_args_list)
    with pytest.raises(ValueError, match="确认"):
        execute(reply, corpus, PreprocessingConfig(), confirmed=False)
    freq, kwic, ngrams, coll = execute(reply, corpus, PreprocessingConfig(), confirmed=True)
    assert freq["frequency"].sum() == 5
    assert list(kwic.token_position) == [2, 4]
    assert list(kwic.right_context) == ["red", "privatecontent"]
    assert ngrams.iloc[0]["n-gram"] == "red fox"
    assert coll.iloc[0]["Collocate"] == "red" and coll.iloc[0]["FreqLR"] == 3


def test_no_substitution_of_keywords_with_frequency(library):
    model = Mock()
    model.complete.return_value = response([{"tool": "frequency"}])
    answer = advise("提取关键词表", library.search("关键词"), model)
    assert answer.unsupported == ["keywords"] and not answer.executable
    incomplete = Reply.model_validate_json(response([{"tool": "frequency"}]))
    incomplete.questions.append("是否过滤停用词？")
    assert not incomplete.executable
