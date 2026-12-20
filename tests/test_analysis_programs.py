"""Synthetic data only. Exercise the actual guest engine without external model calls."""
from base64 import b64decode, b64encode
from io import BytesIO
import json

from openpyxl import load_workbook
import pytest

from core.programs import Program, ProgramError, preflight, run_checked
from research.assistant import Construction, Metric
from research.models import ChatCompletions
from research.workbench import Workbench


def add(w, name, text):
    w.dispatch(dict(op="corpus", slot="target", name=name, append=True,
                    data=b64encode(text.encode()).decode()))


def ask(w, question, auto=True):
    w.dispatch(dict(op="ask", question=question, autoRun=auto))
    return w.view()


def model(w, monkeypatch, answers):
    w.dispatch(dict(op="connect", provider="local", base="http://localhost:1234/v1",
                    model="test", secret="", json=True))
    calls = []
    def fake(self, messages):
        calls.append(json.loads(messages[1]["content"]))
        return json.dumps(answers.pop(0))
    monkeypatch.setattr(ChatCompletions, "complete", fake)
    return calls


SPAN_CASES = [dict(words=["a","b","a"], expected=[[0,3]]), dict(words=["a","b","c"], expected=[])]
CORRECT = ("const out=[];for(let i=0;i+2<words.length;i++)"
           "if(words[i]===words[i+2] && words[i]!==words[i+1]) out.push([i,i+3]);return out;")


def plan(body):
    return dict(advice=[], questions=[], unsupported=[], steps=[
        dict(tool="construction", pattern="CUSTOM", description="Find ABA strings with distinct middle.",
             program=dict(body=body, tests=SPAN_CASES)),
        dict(tool="report", source="construction", description="Group by initial token.",
             group_by=["first"]),
    ])


def test_generated_extractor_repairs_once_then_groups(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    add(w,"private-name.txt","Secret text. No more no more. Yes yes yes.")
    add(w,"second.txt","Red or red. Red. Then red.")
    calls = model(w,monkeypatch,[plan("return [];"),{"body":CORRECT}])
    first = ask(w,"帮我筛选首尾相同、中间词不同的三词构式，按首词分组",False)
    assert first["job"]["status"] == "waiting" and len(calls) == 1
    assert "construction" not in first["counts"]
    v = ask(w,"继续做")
    assert v["job"]["status"] == "complete"
    assert v["job"]["stages"][-5:] == ["trial","repair","execute","check","deliver"]
    assert v["table"]["rows"] == [["no",1],["more",1],["red",1]]
    assert list(w.project.results["construction"].table.match) == ["No more no","more no more","Red or red"]
    assert len(calls) == 2 and calls[1]["failure"] == "programTests"
    assert "Secret" not in str(calls) and "private-name" not in str(calls)
    assert v["steps"]["construction"]["program"]["body"] == CORRECT
    assert w.project.job._repair is None


def test_failed_real_run_is_atomic_and_redacted(tmp_path, monkeypatch):
    w = Workbench(tmp_path)
    add(w,"study.txt","Private words here now.")
    ask(w,"统计“words”的频率")
    original = w.project.results["construction"]
    unsafe = "if(words.length===4) throw Error(words[0]);" + CORRECT
    calls = model(w,monkeypatch,[plan(unsafe),{"body":unsafe}])
    with pytest.raises(ProgramError,match="programRuntime"):
        ask(w,"帮我找重复构式")
    assert w.project.job.status == "failed"
    assert w.project.results["construction"] is original and "report" not in w.project.results
    assert len(calls) == 2 and "private" not in str(calls).lower()


def test_host_validates_actual_positions_and_has_no_host_bridge():
    body = ("if([typeof process,typeof require,typeof fetch,typeof std,typeof Date,typeof Math.random]"
            ".some(t=>t!=='undefined'))throw Error();"
            "if(words[0]==='bad')return [[0,999]];" + CORRECT)
    spec = Program(body=body,tests=SPAN_CASES)
    with pytest.raises(ProgramError,match="programSpan"):
        run_checked(spec,[(["bad"],[])],"construction")
    with pytest.raises(ProgramError,match="programTests"):
        preflight(Program(body="return [];", tests=SPAN_CASES),"construction")
    with pytest.raises(ValueError):
        Construction(tool="construction",pattern="CUSTOM",description="No program")
    with pytest.raises(ValueError):
        Metric(tool="metric",unit="corpus",name="N",description="Missing partitions",program=spec)


def test_offline_measures_and_export(tmp_path):
    w = Workbench(tmp_path)
    add(w,"short.txt","A b.")
    add(w,"long.txt","Time after time again.")
    result = ask(w,"逐篇计算 MATTR，窗口为 3")
    assert result["table"]["rows"][0][3] == "—"
    assert result["table"]["rows"][1][3] == pytest.approx(5/6,abs=1e-5)
    assert result["job"]["evidence"][0]["id"] == "mattr"
    ranked = ask(w, "按结果从高到低排序")
    assert ranked["tab"] == "report" and [r[0] for r in ranked["table"]["rows"]] == ["long.txt"]
    v = ask(w,"计算单现词占比")
    assert [r[-1] for r in v["table"]["rows"]] == [1,0.5]
    w.dispatch(dict(op="export",sheets=["Measures","ResearchSettings"]))
    wb = load_workbook(BytesIO(b64decode(w.download)))
    assert wb.sheetnames == ["Measures","ResearchSettings"]
    assert wb["Measures"]["D3"].value == 0.5
    params = dict(list(wb["ResearchSettings"].values)[1:])
    assert "tests" in json.loads(params["metric"])["program"]


def test_corpus_level_measure_includes_zero_hits(tmp_path):
    w = Workbench(tmp_path)
    add(w,"a.txt","blue blue")
    add(w,"b.txt","red red red red")
    out = ask(w,"请计算“blue”的离散度 DP")
    assert out["table"]["rows"][0][3] == pytest.approx(2/3,abs=1e-5)
    assert out["job"]["evidence"][0]["id"] == "dispersion"
    assert ask(w,"计算“green”的分散度")["table"]["rows"][0][3] == "—"


def test_runtime_limit_and_disabled_tool(tmp_path):
    with pytest.raises(ProgramError,match="programRuntime"):
        preflight(Program(body="while(true){}",tests=SPAN_CASES),"construction")
    w = Workbench(tmp_path)
    w.dispatch(dict(op="tools",enabled=["construction","kwic","frequency"]))
    assert ask(w,"逐篇计算平均词长")["job"]["status"] == "disabled"
