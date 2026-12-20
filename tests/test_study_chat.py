import json
from base64 import b64encode
from io import BytesIO

from openpyxl import load_workbook
from research.models import ChatCompletions
from research.workbench import Workbench


def send(w, op, **data):
    w.dispatch({"op":op, **data})
    return w.view()


def ask(w, question):
    return send(w,"ask",question=question,autoRun=True)["job"]


def corpus(w, name, text, slot="target"):
    send(w,"corpus",slot=slot,name=name,append=True,data=b64encode(text.encode()).decode())


def test_followup_plot_and_export(tmp_path):
    w = Workbench(tmp_path)
    corpus(w,"a.txt","Blue skies.")
    corpus(w,"b.txt","Clouds in the sky.")
    assert "比较各篇文本长度" in ask(w,"帮我做统计分析")["inquiry"]["choices"]
    ask(w,"比较各篇文本长度")
    result = w.project.results["statistics"]
    assert result.summary["mean"]==3 and result.summary["documents"]==2
    ask(w,"画成图")
    assert w.project.results["plot"].table.value.tolist()==[2,4]
    ask(w,"改成点图，只看前 1 个")
    assert w.project.steps["plot"]["kind"]=="dot"
    book = load_workbook(BytesIO(w.project.export(["FigureData"])))
    assert book.sheetnames==["FigureData"] and book.active.max_row==2
    ask(w,"改成条形图")
    assert w.project.steps["plot"]["kind"]=="bar"


def test_two_samples(tmp_path):
    w = Workbench(tmp_path)
    corpus(w,"a.txt","may may rain")
    corpus(w,"b.txt","may rain","reference")
    ask(w,"统计分析")
    ask(w,"比较两组中的一个词")
    ask(w,"may")
    out = w.project.results["statistics"]
    assert out.table.hits.tolist()==[2,1] and "p_value" not in out.summary


def test_paper_selection_and_confirmation(tmp_path):
    w = Workbench(tmp_path)
    corpus(w,"a.txt","Blue skies.")
    w.store.ingest("One.txt",b"Methods. We calculated mean word length. The reported value was 90.","personal",800,100)
    w.store.ingest("Two.txt",b"Methods. We counted bigrams in the corpus.","personal",800,100)
    assert "One.txt" in ask(w,"复现论文研究方法")["inquiry"]["choices"]
    job = ask(w,"One.txt")
    assert job["status"]=="waiting" and "statistics" not in w.project.results
    send(w,"confirm",job=job["id"],approved=True)
    assert w.project.results["statistics"].summary["mean"]==4.5
    book = load_workbook(BytesIO(w.project.export(["ResearchSettings"])))
    record = json.loads(dict(book.active.values)["paper_method"])
    assert [i["file"] for i in record["passages"]]==["One.txt"]
    assert record["limitations"]


def test_model_guidance(tmp_path,monkeypatch):
    w = Workbench(tmp_path)
    corpus(w,"hidden.txt","Private example.")
    def complete(self,messages):
        payload=json.loads(messages[1]["content"])
        assert payload["study"]["kind"]=="statistics" and "Private example" not in str(payload)
        return json.dumps(dict(advice=[],unsupported=[],questions=["更关心哪方面？"],
                               choices=["每篇词数","每篇平均词长"],steps=[]))
    monkeypatch.setattr(ChatCompletions,"complete",complete)
    send(w,"connect",provider="local",model="simulated",base="http://localhost:11434/v1",secret="",json=True)
    assert ask(w,"统计分析")["inquiry"]["question"]=="更关心哪方面？"
    ask(w,"每篇词数")
    assert w.project.results["statistics"].summary["mean"]==2
