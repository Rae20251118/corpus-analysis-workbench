"""End-to-end checks on known small corpora, including opt-in model review."""
from base64 import b64encode, b64decode
from io import BytesIO
import json

from docx import Document
from openpyxl import load_workbook
from PIL import Image
import pytest

from core.constructions import compile_pattern, search
from core.preprocessing import PreprocessingConfig
from core.ngrams import ngram_table
from core.concordance import kwic_search
from core.collocation import analyze_collocations
from research import materials
from research.models import ChatCompletions
from research.retrieval import Library
from research.workbench import Workbench


def add(w, name, content, slot="target"):
    w.dispatch(dict(op="corpus", slot=slot, append=True, name=name, data=b64encode(content).decode()))


def ask(w, q):
    w.dispatch(dict(op="ask", question=q))
    job = w.project.job
    assert job.status == "waiting" and job.outputs == []
    w.dispatch(dict(op="confirm", job=job.uid, approved=True))
    assert w.project.job.status == "complete"


def test_materials_and_decoding(tmp_path):
    w = Workbench(tmp_path)
    doc = Document()
    doc.add_paragraph("There was a book.")
    buff = BytesIO()
    doc.save(buff)
    add(w, "a.docx", buff.getvalue())
    add(w, "b.txt", "There are two apples. There he is.".encode("utf-16"))
    assert w.view()["valid"] and not w.view()["sample"]
    assert len(w.view()["materials"]["target"]) == 2
    assert "there" in w.project.results["frequency"].word.values
    with pytest.raises(ValueError, match="duplicate"):
        add(w, "copy.docx", buff.getvalue())
    ask(w, "请统计there be构式的频率")
    result = w.view()
    assert [r["candidates"] for r in result["construction"]] == [2, 1, 1]
    assert result["construction"][0]["reviewed_pmw"] is None
    assert result["table"]["rows"][1][3] == "b.txt"
    for id_, action in [(1, "keep"), (2, "drop")]:
        w.dispatch(dict(op="mark", hit=id_, label=action, revision=w.revision))
    summary = w.view()["construction"][0]
    assert summary["included"] == 1 and summary["pending"] == 0
    assert summary["reviewed_pmw"] == pytest.approx(1_000_000/summary["tokens"])
    w.dispatch({"op":"export"})
    wb = load_workbook(BytesIO(b64decode(w.download)))
    assert wb["Examples"].max_row == 3 and wb["Materials"].max_row == 3
    assert wb["ConstructionCounts"]["D2"].value == 1
    w.dispatch(dict(op="removeCorpus", slot="target", id=result["materials"]["target"][0]["id"]))
    assert "construction" not in w.view()["counts"] and len(w.project.materials["target"]) == 1


def test_scan_and_image_do_not_require_user_conversion(tmp_path, monkeypatch):
    monkeypatch.setattr(materials, "recognize", lambda img: "There are\nflowers.")
    for kind in ("PNG", "PDF"):
        out = BytesIO()
        Image.new("RGB", (100, 120), "white").save(out, kind)
        item = materials.prepare("test."+kind, out.getvalue())
        assert item.scanned == 1 and item.text == "There are flowers."
        assert item.preview()["before"] == "There are\nflowers."


def test_reversible_cleanup(tmp_path, monkeypatch):
    def source(*_):
        for i in range(1, 4):
            yield i, f"RUNNING HEAD\nThere is a classi-\nfication example.\nPage {i}", False

    monkeypatch.setattr(materials, "extract", source)
    w = Workbench(tmp_path)
    add(w, "doc.pdf", b"fixture")
    item = w.project.materials["target"][0]
    assert item.changes["margins"] == 6
    assert item.text.count("classification") == 3 and "HEAD" not in item.text
    w.dispatch(dict(op="clean", slot="target", id=item.digest))
    assert "RUNNING HEAD" in w.project.text("target")
    assert "classi-\nfication" in w.project.text("target")


def test_no_cross_file_or_sentence_hits():
    text = "one there\fis a path. There is a plant."
    cfg = PreprocessingConfig()
    assert ngram_table(text, 2, cfg).set_index("n-gram").loc["there is","frequency"] == 1
    assert kwic_search(text, "there", 2, config=cfg).iloc[0].right_context == ""
    assert analyze_collocations(text, "there", 0, 1, config=cfg).raw_cooccurrences == 1
    found = search([("a", 1, "There."), ("b", 1, "Is a path. There! Is a plant.")], "there BE", cfg)
    assert found.table.empty


def test_general_patterns_repeat_and_overlap(monkeypatch):
    class Tagger:
        def tag(self, words):
            return [(word, "JJ" if word == "clear" else "NN") for word in words]
    monkeypatch.setattr("core.constructions.tagger", lambda: Tagger())
    cfg = PreprocessingConfig()
    sections = [("x", 4, "It is clear that I agree. From spring to summer. A a a. Not only him but also her.")]
    assert search(sections, "it BE ADV? ADJ that", cfg).table.match.tolist() == ["It is clear that"]
    assert search(sections, "from ANY to ANY", cfg).table.match.tolist() == ["From spring to summer"]
    assert search(sections, "not only * but also", cfg).table.match.tolist() == ["Not only him but also"]
    assert search(sections, "a a", cfg).table.match_start.tolist() == [0, 2]
    assert search(sections, "from|until spring", cfg).table.page.tolist() == [4]
    for pattern in ("*", "* BE", "x *", "(a+)+", ".*", "NOUN? ANY", "a " * 21):
        with pytest.raises(ValueError):
            compile_pattern(pattern)


def test_model_can_design_new_rule_and_review_only_by_consent(tmp_path, monkeypatch):
    calls = []

    def complete(self, messages):
        calls.append(messages)
        if len(calls) == 1:
            return json.dumps(dict(advice=[], questions=[], unsupported=[], steps=[
                {"tool":"construction", "pattern":"between ANY and ANY",
                 "description":"Find a between-and relation."}]))
        return json.dumps({"items":[{"hit": 1, "label":"keep", "reason":"Two endpoints."}]})

    monkeypatch.setattr(ChatCompletions, "complete", complete)
    w = Workbench(tmp_path)
    add(w, "private-name.txt", b"Between dogs and cats. Secret unrelated material.")
    w.dispatch(dict(op="connect",provider="local",model="fake",secret="",base="http://localhost:11434/v1", json=True))
    monkeypatch.setattr(w, "retrieve", lambda q: [])
    ask(w, "找出 between 两端并列的构式")
    assert len(calls) == 1 and "dogs" not in str(calls[0])
    assert w.view()["counts"]["construction"] == 1
    with pytest.raises(ValueError, match="consent"):
        w.dispatch(dict(op="review",consent=False,revision=w.revision))
    assert len(calls) == 1
    w.dispatch(dict(op="review",consent=True,revision=w.revision))
    assert len(calls) == 2 and "dogs" in str(calls[1])
    assert "private-name" not in str(calls) and "Secret unrelated" not in str(calls)
    assert w.view()["construction"][0]["included"] == 1
    w.dispatch(dict(op="mark",hit=1,label="drop",revision=w.revision))
    assert w.view()["construction"][0]["included"] == 0


def test_notes_are_retrievable_and_have_sources(tmp_path):
    library = Library(tmp_path)
    for q, expected in [("there be 存在句", "existential"), ("OCR 扫描件识别错误", "ocr-quality"),
                        ("双宾语与格交替", "dative"), ("形式主语 it 外置", "extraposition")]:
        docs = library.search(q)
        assert any(doc.id == expected and doc.url.startswith("https://") for doc in docs)



def test_bulk_review_resumes_and_preserves_user_decisions(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    add(w, "input.txt", b"There is a house. " * 16)
    ask(w, "找出 there be 句型，按文件统计")
    w.dispatch(dict(op="mark", revision=w.revision, hit=1, label="drop"))
    w.dispatch(dict(op="connect", provider="local", base="http://127.0.0.1:18453/v1",
                    model="mock", secret="", json=True))
    sent = []

    def decide(self, messages):
        examples = json.loads(messages[1]["content"])["examples"]
        sent.append([e["hit"] for e in examples])
        return json.dumps({"items": [
            {"hit": e["hit"], "label": "uncertain" if e["hit"] == 4 else "keep", "reason": "Test"}
            for e in examples
        ]})

    monkeypatch.setattr(ChatCompletions, "complete", decide)
    for _ in range(2):
        w.dispatch(dict(op="review", revision=w.revision, all=True, consent=True))
    assert sent == [list(range(2, 14)), [14, 15, 16]]
    assert w.view()["unreviewed"] == 0
    w.dispatch(dict(op="table", tab="construction", find="uncertain"))
    assert w.view()["table"]["total"] == 1 and w.view()["table"]["rows"][0][0] == 4
    w.dispatch(dict(op="mark", revision=w.revision, hit=4, label="keep"))
    assert w.view()["table"]["rows"] == []
    counts = w.view()["construction"][0]
    assert (counts["pending"], counts["included"], counts["excluded"]) == (0, 15, 1)
    assert "expert" not in w.view() and set(w.view()["settings"]) == {"share","window"}


def test_failing_batch_is_atomic(tmp_path, monkeypatch):
    from research.models import AssistantError
    w = Workbench(tmp_path)
    add(w, "input.txt", b"There were cars. There are bikes.")
    ask(w, "统计 there be 句型")
    w.dispatch(dict(op="connect", provider="local", base="http://localhost:1234/v1",
                    model="mock", secret="", json=True))
    monkeypatch.setattr(ChatCompletions, "complete", lambda *args: json.dumps({
        "items": [{"hit": 1, "label": "keep", "reason": "OK"}]*2}))
    with pytest.raises(AssistantError):
        w.dispatch(dict(op="review", all=True, revision=w.revision, consent=True))
    assert w.view()["unreviewed"] == 2
    assert w.view()["construction"][0]["included"] == 0


def test_legacy_text_and_literal_spreadsheet_cells(tmp_path):
    assert materials.decode_text("小明 There is one.".encode("gbk")) == "小明 There is one."
    assert materials.decode_text("café isn’t a word".encode("cp1252")) == "café isn’t a word"
    w = Workbench(tmp_path)
    add(w, "=file.txt", b"=There is a result.")
    ask(w, "统计 there be 构式")
    w.dispatch(dict(op="export"))
    book = load_workbook(BytesIO(b64decode(w.download)))
    assert book["Examples"]["C2"].data_type == "s"
    assert book["Materials"]["B2"].data_type == "s"

