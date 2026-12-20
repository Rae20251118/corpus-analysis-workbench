"""Independent examples for multi-step planning, review, document drill-down and export."""
from base64 import b64decode, b64encode
from io import BytesIO
import json

import pytest
from openpyxl import load_workbook

from core.constructions import compile_pattern, search
from core.preprocessing import PreprocessingConfig
from research.assistant import Report
from research.models import AssistantError, ChatCompletions
from research.retrieval import Evidence
from research.workbench import Workbench


def event(w, op, **params):
    w.dispatch(dict(op=op, **params))
    return w.view()


def upload(w, name, text, slot="target"):
    return event(w, "corpus", append=True, slot=slot, name=name, data=b64encode(text.encode()).decode())


def connect(w):
    event(w, "connect", provider="local", base="http://localhost:11434/v1", model="test", secret="", json=True)


def response(*steps, advice=None, remaining=None):
    return json.dumps(dict(steps=steps, questions=[], unsupported=[], advice=advice or [], remaining=remaining or []))


def test_generic_slots_and_overlap():
    sections = [("test", 1, "From A to B. From one two to C. From one two three to D. From. To E.")]
    data = search(sections, "from ANY{0,2} to ANY", PreprocessingConfig(), ["from a to b"])
    assert list(data.table.match) == ["From A to B", "From one two to C"]
    assert list(data.table.between) == [2, 3]
    assert data.table.rule.nunique() == 1
    for invalid in ["word{1,0}", "word{0,0}", "word{1,13}", "ANY{0,3}", "word{0,3}?", ".*"]:
        with pytest.raises(ValueError):
            compile_pattern(invalid)


def test_followup_and_project_boundaries(tmp_path, monkeypatch):
    class Tagger:
        def tag(self, words):
            return [(w, {"a":"DT", "very":"RB", "good":"JJ", "new":"JJ", "finished":"VBN"}.get(w,"NN"))
                    for w in words]
    monkeypatch.setattr("core.constructions.tagger", lambda: Tagger())
    w = Workbench(tmp_path)
    upload(w, "one.txt", "Have a look. Have lunch. We had a very good time. Have a very good new idea. Have finished.")
    result = event(w, "ask", question="筛选have ＋3各以内修辞语+n的构式，比如have a look")
    assert result["job"]["status"] == "waiting"
    result = event(w, "ask", question="继续做")
    assert result["job"]["status"] == "complete"
    assert list(w.project.results["construction"].table.match) == ["Have a look", "Have lunch", "had a very good time"]
    v = event(w, "ask", question="改成最多 1 个", autoRun=True)
    assert v["counts"]["construction"] == 2
    v = event(w, "ask", question="按末词分组，只看前 2 个", autoRun=True)
    assert v["table"]["rows"] == [["look", 1], ["lunch", 1]]
    assert len(v["turns"]) == 3
    event(w, "new", name="Another study")
    assert event(w, "ask", question="继续")["notice"] == "noPrevious"
    assert not w.project.turns
    event(w, "switch", index=0)
    assert len(w.project.turns) == 3
    assert event(w, "clearChat")["turns"] == [] and w.view()["counts"]["report"] == 2


def test_model_recovers_from_citations_and_reuses_results(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    upload(w, "private-name.txt", "Rain fell. It was dry. More rain. SecretNote.")
    connect(w)
    monkeypatch.setattr(w, "retrieve", lambda q: [Evidence("id","card","title","by","url","p1","evidence")])
    replies = iter([
        response(advice=[{"text":"First inspect the examples.", "sources":[1]}]),
        response({"tool":"construction", "pattern":"rain", "alternatives":["dry"], "description":"Weather terms"},
                 {"tool":"report", "source":"construction", "group_by":["rule","document"],
                  "order":"rows", "description":"By expression and file"}, remaining=["Check interpretations."]),
        response({"tool":"report","source":"construction","filters":[{"field":"rule","op":"eq","value":"dry"}],
                  "description":"Only the dry examples"}),
        response({"tool":"frequency"}),
    ])
    requests = []

    def fake(self, messages):
        requests.append(json.loads(messages[1]["content"]))
        return next(replies)

    monkeypatch.setattr(ChatCompletions, "complete", fake)
    v = event(w,"ask", question="帮我比较这两种天气表达，并按材料给出结果", autoRun=True)
    assert v["job"]["status"] == "complete" and v["job"]["reply"]["remaining"]
    assert v["table"]["rows"] == [["rain","private-name.txt",2,250000],["dry","private-name.txt",1,125000]]
    assert len(requests) == 2
    v = event(w,"ask",question="只看第二种",autoRun=True)
    assert v["table"]["rows"][0][1] == "dry" and v["table"]["total"] == 1
    assert requests[-1]["history"][0]["steps"][0]["alternatives"] == ["dry"]
    assert "SecretNote" not in str(requests) and "private-name" not in str(requests)
    connect(w)
    event(w,"ask",question="统计词频")
    assert not requests[-1]["history"]


def test_sentence_classification_manual_override_and_export(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    upload(w, "article.txt", "I support it. I doubt it. No opinion.")
    connect(w)
    answers = iter([
        response({"tool":"construction","pattern":"SENTENCE","description":"Judge stance",
                  "categories":["agree","question"]}),
        json.dumps({"items":[{"hit":i,"label":"keep","category":"bad","reason":"unknown"} for i in (1,2,3)]}),
        json.dumps({"items":[{"hit":1,"label":"keep","category":"agree","reason":"support"},
                             {"hit":2,"label":"keep","category":"question","reason":"doubt"},
                             {"hit":3,"label":"drop","reason":"neutral"}]}),
    ])
    monkeypatch.setattr(ChatCompletions,"complete",lambda *args: next(answers))
    v = event(w,"ask",question="帮我给每句话标立场",autoRun=True)
    assert v["unreviewed"] == 3
    assert event(w,"ask",question="继续做")["notice"] == "offerReview"
    with pytest.raises(ValueError,match="consent"):
        event(w,"review",revision=w.revision,consent=False,all=True)
    with pytest.raises(AssistantError):
        event(w,"review",revision=w.revision,consent=True,all=True)
    assert w.view()["unreviewed"] == 3
    v = event(w,"review",revision=w.revision,consent=True,all=True)
    assert [x["count"] for x in v["categories"]] == [1,1]
    v = event(w,"mark",revision=w.revision,hit=2,label="keep",category="agree")
    assert [x["count"] for x in v["categories"]] == [2,0]
    wb = load_workbook(BytesIO(b64decode(event(w, "export", sheets=["Examples"])["download"])))
    assert wb.sheetnames == ["Examples"] and wb["Examples"].cell(3,wb["Examples"].max_column).value == "agree"


def test_reader_excel_and_multi_remove(tmp_path):
    w = Workbench(tmp_path)
    upload(w,"a.txt","One two three. ONE!")
    upload(w,"b.txt","🌿 One day, one evening.")
    upload(w,"ref.txt","Comparison only.", "reference")
    src = event(w,"read",term="one",position=7)["source"]
    assert src["name"] == "b.txt" and src["index"] == 1
    assert [x["count"] for x in src["documents"]] == [2,2]
    assert [src["text"][a:b] for a,b in src["ranges"]] == ["One","one"]
    assert event(w,"read",term="one",document="a.txt")["source"]["text"].endswith("ONE!")
    v = event(w,"export",sheets=["Frequencies"])
    assert v["source"] is None
    book = load_workbook(BytesIO(b64decode(v["download"])))
    assert book.sheetnames == ["Frequencies"]
    sheet = book.active
    assert sheet["B2"].value == "one" and sheet["C2"].value == 4
    assert sheet.freeze_panes == "A2" and sheet.auto_filter.ref == sheet.dimensions
    assert sheet.column_dimensions["D"].width >= 20 and sheet.row_dimensions[1].height > 20
    assert sheet["B1"].font.bold and sheet["D2"].number_format.endswith("%")
    for invalid in [[], ["unknown"]]:
        with pytest.raises(ValueError,match="sheets"):
            event(w,"export",sheets=invalid)
    event(w,"removeCorpus",slot="target",id=w.project.materials["target"][0].digest)
    assert len(w.project.materials["target"]) == 1
    event(w,"removeCorpus",slot="target")
    assert set(w.project.files) == {"reference"}
    event(w,"clearCorpus")
    assert not w.project.files and not w.project.materials


def test_report_schema_and_stale_results(tmp_path):
    for params in [dict(group_by=["shell"]),dict(order="invalid"),
                   dict(filters=[dict(field="word",op="gt",value=4)])]:
        with pytest.raises(ValueError):
            Report(tool="report",source="frequency",description="Summary",**params)
    w = Workbench(tmp_path)
    v = event(w,"ask",question="统计词频，只保留出现至少 3 次的前 2 个词",autoRun=True)
    assert [row[1] for row in v["table"]["rows"]] == ["climate","energy"]
    assert v["counts"]["report"] == 2
    event(w,"ask",question="改成前 5 个",autoRun=True)
    assert w.project.steps["report"]["filters"][0]["value"] == 3
    assert w.project.steps["report"]["limit"] == 5
    event(w,"manual",step={"tool":"frequency"})
    assert "report" not in w.project.results and "report" not in w.project.steps


def test_discussion_shares_only_the_confirmed_preview(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    upload(w, "confidential.txt", "No private clue. Here is another clue.")
    connect(w)
    calls = []

    def fake(self, messages):
        calls.append(json.loads(messages[1]["content"]))
        return response(advice=[{"text":"There are two matches.", "sources":[1]}])

    monkeypatch.setattr(ChatCompletions, "complete", fake)
    v = event(w,"manual",step={"tool":"kwic","query":"clue","window":3})
    assert "private" not in v["excerpt"] and "clue" in v["excerpt"]
    with pytest.raises(ValueError, match="consent"):
        event(w,"discuss",question="Can you explain?",revision=w.revision,consent=False)
    with pytest.raises(ValueError, match="consent"):
        event(w,"discuss",question="Can you explain?",revision=v["revision"],consent=True)
    assert not calls
    answer = event(w,"discuss",question="Can you explain?",revision=w.revision,consent=True)
    assert answer["job"]["status"] == "answered"
    assert calls[0]["evidence"][0]["text"] == v["excerpt"]
    assert "confidential" not in str(calls) and "private" not in str(calls)


def test_broadening_requires_current_search_and_preserves_files(tmp_path):
    w = Workbench(tmp_path)
    upload(w,"test.txt","One option. A second choice. A third idea.")
    event(w, "ask", question="列出“option”出现的位置", autoRun=True)
    assert w.view()["counts"]["construction"] == 1
    v = event(w, "expand", revision=w.revision)
    assert v["counts"]["construction"] == 3
    assert v["steps"]["construction"]["pattern"] == "SENTENCE"
    assert v["files"]["target"]["name"] == "test.txt"
    with pytest.raises(ValueError,match="stale"):
        event(w,"expand",revision=w.revision-1)
