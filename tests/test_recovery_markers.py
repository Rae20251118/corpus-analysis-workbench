"""Regression tests for failed plans, multi-layer coding and privacy boundaries."""
from base64 import b64encode
from io import BytesIO
import json

from openpyxl import load_workbook
import pytest

from research.markers import sentences
from research.models import AssistantError, ChatCompletions
from research.retrieval import Evidence, Library
from research.workbench import Workbench


TASK = ("根据胡壮麟的据素理论Hu Zhuanglin’s model of evidentiality (Hu Zhuanglin, 1994a)和Martin的评价理论"
        "来处理语料，以每一句子为单位进行标记每一标记词，进行据素和评价理论里的多声介入系统来分类")
DECLINE = {"advice": [], "steps": [], "questions": ["现有语料约多少句子？"], "unsupported": ["other"]}


def send(w, op, **data):
    w.dispatch({"op": op, **data})
    return w.view()


def ask(w, q):
    return send(w, "ask", question=q, autoRun=True)


def corpus(folder, text="It may rain or it may clear. 据说这是真的。"):
    w = Workbench(folder)
    send(w, "corpus", name="private-name.txt", slot="target", data=b64encode(text.encode()).decode())
    return w


def mock_model(w, monkeypatch, *replies):
    calls = []
    iterator = iter(replies)

    def complete(self, messages):
        calls.append(json.loads(messages[1]["content"]))
        result = next(iterator)
        if isinstance(result, Exception):
            raise result
        return json.dumps(result)

    monkeypatch.setattr(ChatCompletions, "complete", complete)
    send(w, "connect", provider="local", base="http://localhost:11434/v1", model="test", secret="", json=True)
    return calls


def mark(layer=0, occurrence=1, text="may"):
    return {"text": text, "occurrence": occurrence,
            "layer": ("胡壮麟 · 据素", "Martin 与 White · 多声介入")[layer],
            "label": ("信度", "扩展／引发")[layer], "reason": "可能性判断"}


def test_prompt_reaches_two_layers_without_uploading_corpus(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    calls = mock_model(w, monkeypatch)
    v = ask(w, TASK)
    assert v["job"]["status"] == "complete" and v["tab"] == "markers"
    assert [len(x["labels"]) for x in v["steps"]["markers"]["layers"]] == [7, 8]
    assert v["markers"]["statuses"] == {"pending": 2}
    assert v["overview"] == {"documents": 1, "scripts": ["Han", "Latin"], "sentences": 2}
    assert {x["id"] for x in v["job"]["evidence"]} == {"hu-evidentiality", "martin-white-heterogloss"}
    assert not v["job"]["reading"] and not calls
    assert ask(w, "继续")["notice"] == "offerMarkers"
    with pytest.raises(ValueError, match="consent"):
        send(w, "annotate", consent=False, revision=w.revision)
    with pytest.raises(ValueError, match="stale"):
        send(w, "annotate", consent=True, revision=w.revision-1)
    assert not calls


def test_review_and_counts_are_grounded_in_each_sentence(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    suggestions = [mark(), mark(0, 2), mark(1, 2)]
    calls = mock_model(w, monkeypatch,
                       {"items": [{"sid": 1, "markers": suggestions, "uncertain": True}]},
                       {"items": [{"sid": 2, "markers": []}]})
    ask(w, TASK)
    v = send(w, "annotate", single=True, consent=True, revision=w.revision)
    assert "private-name" not in str(calls) and "据说" not in str(calls)
    assert len(calls[0]["sentences"]) == 1 and v["markers"]["statuses"] == {"uncertain": 1, "pending": 1}
    assert not any(x["confirmed_markers"] for x in v["markers"]["counts"])
    v = send(w, "confirmSentence", revision=w.revision, item={"sid": 1, "markers": suggestions})
    assert [x["start"] for x in v["markers"]["marks"][1]] == [3, 18, 18]
    assert [(x["confirmed_markers"], x["distinct_sentences"]) for x in v["markers"]["counts"]
            if x["confirmed_markers"]] == [(2, 1), (1, 1)]
    v = send(w, "annotate", revision=w.revision, consent=True)
    assert v["markers"]["statuses"] == {"confirmed": 1, "suggested": 1}
    assert calls[-1]["sentences"][0]["sid"] == 2
    book = load_workbook(BytesIO(w.project.export(["Markers", "MarkerCounts"])))
    assert book.sheetnames == ["Markers", "MarkerCounts"]
    assert book["Markers"].max_row == 4 and book["Markers"]["L3"].value == 19
    assert book["Markers"]["M3"].value == 21 and book["Markers"].freeze_panes == "A2"
    assert book["MarkerCounts"]["C6"].value == 2 and book["MarkerCounts"]["D6"].value == 1
    assert ask(w, TASK)["job"]["recovery"] == "replaceMarkers"
    assert w.project.results["markers"].marks[1]


@pytest.mark.parametrize("items", [
    [{"sid": 1, "markers": []}],
    [{"sid": 1, "markers": []}, {"sid": 1, "markers": []}],
    [{"sid": 1, "markers": [mark()]}, {"sid": 2, "markers": [mark()]}],
    [{"sid": 1, "markers": [mark(0, 3)]}, {"sid": 2, "markers": []}],
    [{"sid": 1, "markers": [mark(), mark()]}, {"sid": 2, "markers": []}],
    [{"sid": 1, "markers": [dict(mark(), label="fictional")]}, {"sid": 2, "markers": []}],
])
def test_invalid_batch_is_atomic(tmp_path, monkeypatch, items):
    w = corpus(tmp_path)
    mock_model(w, monkeypatch, {"items": items})
    ask(w, TASK)
    with pytest.raises(AssistantError):
        send(w, "annotate", revision=w.revision, consent=True)
    assert not w.project.results["markers"].marks
    assert w.view()["markers"]["statuses"] == {"pending": 2}


def test_manual_categories_on_chinese_only_corpus(tmp_path):
    w = corpus(tmp_path, "他也许会来。她反对。")
    v = ask(w, "逐句标注每处立场表达")
    assert not v["valid"] and v["table"]["total"] == 2
    assert v["steps"]["markers"]["layers"] == []
    send(w, "setLayers", revision=w.revision, layers=[{"name":"立场", "labels":["谨慎", "反对"]}])
    unit = {"text":"也许","occurrence":1,"layer":"立场","label":"谨慎"}
    with pytest.raises(ValueError, match="markerSpan"):
        send(w, "confirmSentence", revision=w.revision, item={"sid": 2, "markers": [unit]})
    send(w, "confirmSentence", revision=w.revision, item={"sid": 1, "markers": [unit]})
    assert send(w, "export", sheets=["Sentences"])["download"]
    with pytest.raises(ValueError, match="layers"):
        send(w, "setLayers", revision=w.revision, layers=[{"name":"Other", "labels":["X"]}])


def test_model_plans_other_layers_from_user_criteria(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    layers = [{"name":"语气", "labels":["可能","必要"]}, {"name":"来源", "labels":["自述","他述"]}]
    mock_model(w, monkeypatch, dict(DECLINE, questions=[], unsupported=[], steps=[
        {"tool":"markers", "description":"标记语气与信息来源", "layers":layers}]))
    v = ask(w, "请逐句标注语气（可能、必要）和来源（自述、他述）")
    assert v["tab"] == "markers" and v["markers"]["statuses"]["pending"] == 2
    assert v["steps"]["markers"]["layers"][1]["labels"] == ["自述","他述"]


def test_retry_decline_then_use_local_tool(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    calls = mock_model(w, monkeypatch, DECLINE, DECLINE)
    v = ask(w, "统计词频")
    assert len(calls) == 2 and calls[0]["materials"]["sentences"] == 2
    assert "private-name" not in str(calls) and "may rain" not in str(calls)
    assert v["job"]["status"] == "complete" and v["job"]["recovery"] == "local"
    assert v["job"]["reply"]["questions"] == [] and v["tab"] == "frequency"


def test_unsupported_is_bounded_and_does_not_display_noise(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    monkeypatch.setattr(w, "retrieve", lambda q: [Evidence("irrelevant","card","搭配","by","url","p1","text")])
    calls = mock_model(w, monkeypatch, DECLINE, DECLINE)
    question = "帮我计算跨段隐喻的语篇连贯强度"
    v = ask(w, question)
    assert v["job"]["recovery"] == "unsupported" and not v["job"]["evidence"] and not v["job"]["reading"]
    assert not v["job"]["reply"]["questions"] and not v["job"]["reply"]["steps"]
    assert ask(w, "继续做")["notice"] == "needsChange"
    assert len(calls) == 2 and w.project.job.question == question


def test_provider_failure_and_failed_review_preserve_progress(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    mock_model(w, monkeypatch, AssistantError("unavailable"), {"items":[{"sid":1,"markers":[mark()]}]},
               AssistantError("unavailable"))
    assert ask(w, "统计词频")["job"]["status"] == "complete"
    ask(w, TASK)
    send(w, "annotate", revision=w.revision, consent=True, single=True)
    with pytest.raises(AssistantError):
        send(w, "annotate", revision=w.revision, consent=True)
    assert w.view()["markers"]["statuses"] == {"suggested":1,"pending":1}


def test_no_materials_disabled_methods_and_knowledge(tmp_path):
    w = Workbench(tmp_path)
    send(w, "new", name="test")
    assert ask(w, TASK)["job"]["status"] == "needsCorpus"
    send(w, "tools", enabled=["frequency"])
    assert ask(w, TASK)["job"]["status"] == "disabled"
    assert not ask(w, "如何逐句标注多声介入？")["job"]["reply"]["steps"]
    assert Library(tmp_path).search("胡壮麟的据素理论")[0].id == "hu-evidentiality"


def test_sentence_boundaries():
    rows = list(sentences([("a",1,"Dr. Lin spent 3.5 hours. “Really?” 好！好！"),("b",0,"Last")]))
    assert [x[2] for x in rows] == ["Dr. Lin spent 3.5 hours.", "“Really?”", "好！", "好！", "Last"]


def test_custom_guide_never_sent_without_permission(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    calls = mock_model(w, monkeypatch)
    monkeypatch.setattr(w, "retrieve", lambda q: [
        Evidence("custom","personal","private","by","","p1","My own specification")])
    v = ask(w, "按我的分类逐句标注胡壮麟的据素")
    assert v["job"]["recovery"] == "privateGuide"
    assert not calls and not v["steps"]["markers"]["layers"]


def test_partial_plan_requires_explicit_remaining(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    task = "统计词频，并检验组间差异"
    partial = dict(DECLINE, steps=[{"tool":"frequency"}], questions=[],
                   remaining=["缺少分组信息，未做组间检验。"])
    calls = mock_model(w, monkeypatch, DECLINE, partial)
    result = ask(w, task)
    assert len(calls) == 2
    assert result["job"]["status"] == "complete"
    assert result["job"]["reply"]["remaining"] == partial["remaining"]


def test_retries_cannot_leak_text_or_send_to_a_new_model(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    calls = mock_model(w, monkeypatch, DECLINE, DECLINE)
    v = ask(w, "逐句标注每个隐喻标记词")
    assert v["tab"] == "markers" and v["job"]["recovery"] == "local"
    assert v["markers"]["statuses"] == {"pending": 2}
    assert "may rain" not in str(calls) and not v["steps"]["markers"]["layers"]
    assert not mock_model(w, monkeypatch)
    assert ask(w, "继续")["notice"] == "offerMarkers"


def test_evidence_failure_keeps_request_and_previous_results(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    ask(w, TASK)
    mock_model(w, monkeypatch, AssistantError("unavailable"))
    v = ask(w, "帮我预测每段的作者背景")
    assert v["job"]["recovery"] == "model" and v["job"]["status"] == "clarify"
    assert v["job"]["question"] == "帮我预测每段的作者背景"
    assert v["markers"]["statuses"] == {"screened":2}
    assert len(v["markers"]["summary"]) > 0


def test_batch_retries_and_exports_before_confirmation(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    calls = mock_model(w, monkeypatch, {"items":[]},
                       {"items":[{"sid":1,"markers":[mark(),mark(1)]}]},
                       {"items":[{"sid":2,"markers":[],"uncertain":True}]})
    ask(w, TASK)
    for _ in range(2):
        v = send(w, "annotate", all=True, consent=True, revision=w.revision)
    assert [len(x["sentences"]) for x in calls] == [2,1,1]
    assert v["markers"]["remaining"] == 0
    assert v["markers"]["statuses"] == {"suggested":1, "uncertain":1}
    assert len(v["markers"]["summary"]) == 2 and "模型标注" in v["excerpt"]
    book = load_workbook(BytesIO(w.project.export(["AnnotationSummary","Codebook"])))
    assert book["AnnotationSummary"].max_row == 3 and book["Codebook"].max_row == 3


def test_results_can_reopen_same_tool_and_keep_reviews(tmp_path):
    w = corpus(tmp_path)
    original = ask(w, TASK)
    send(w, "confirmSentence", revision=w.revision, item={"sid":1, "markers":[mark()]})
    job = ask(w, "逐句标注语气")["job"]
    send(w, "confirm", job=job["id"], approved=True)
    assert not w.project.results["markers"].plan.layers
    v = send(w,"openRun",id=original["selectedRun"],revision=w.revision)
    assert len(v["runs"]) == 2 and v["markers"]["statuses"]["confirmed"] == 1
    assert v["markers"]["marks"][1][0]["text"] == "may"
    assert not send(w,"clearCorpus")["runs"]


def test_independent_method_builder_checks_sources_and_examples(tmp_path, monkeypatch):
    w = corpus(tmp_path)
    ask(w,"逐句标注语气")
    method = {"layers":[{"name":"语气","labels":["推测","确定"],"guide":"判断说话者承诺程度",
                        "include":"也许是推测","exclude":"引述他人意见不计入"}],"evidence":[1]}
    calls = mock_model(w, monkeypatch, method, dict(method,evidence=[]))
    with pytest.raises(AssistantError):
        send(w,"designMethod",consent=True,revision=w.revision)
    v = send(w,"designMethod",consent=True,revision=w.revision)
    assert v["steps"]["markers"]["layers"][0]["include"] == "也许是推测"
    assert "may rain" not in str(calls) and "private-name" not in str(calls)


@pytest.mark.parametrize("answer,labels", [
    ("分为支持、中立、反对三类", [["支持","中立","反对"]]),
    ("来源：自述、转述\n语气：肯定、推测", [["自述","转述"], ["肯定","推测"]]),
    ("Tone: likely, necessary", [["likely","necessary"]]),
])
def test_chat_completes_missing_labels_without_resending(tmp_path, monkeypatch, answer, labels):
    w = corpus(tmp_path)
    task = "按我自己的判据标注每一个标记词"
    before = ask(w, task)
    calls = mock_model(w, monkeypatch)
    after = ask(w, answer)
    assert not calls and before["table"]["rows"] == after["table"]["rows"]
    assert [layer["labels"] for layer in after["steps"]["markers"]["layers"]] == labels
    assert after["steps"]["markers"]["description"] == task
    assert after["turns"][-1]["question"] == answer
