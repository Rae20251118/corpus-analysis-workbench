"""The researcher describes a goal and can refine it without entering a taxonomy."""
import json
from base64 import b64encode

import pytest

from research.models import ChatCompletions
from research.workbench import Workbench


def send(w, op, **data):
    w.dispatch({"op":op, **data})
    return w.view()


def ask(w, question, **opts):
    return send(w, "ask", question=question, autoRun=True, **opts)


def setup_project(folder):
    w = Workbench(folder)
    send(w, "corpus", name="private-filename.txt", slot="target",
         data=b64encode("Private sentence. 我赞成这个方案。".encode()).decode())
    return w


def connect(w, monkeypatch, *answers):
    replies = iter(answers)
    calls = []

    def complete(self, messages):
        payload = json.loads(messages[1]["content"])
        calls.append(payload)
        return json.dumps(next(replies))

    monkeypatch.setattr(ChatCompletions, "complete", complete)
    send(w, "connect", provider="local", model="simulated", base="http://localhost:11434/v1", secret="", json=True)
    return calls


def reply(**kwargs):
    return {"steps":[], "questions":[], "advice":[], "unsupported":[], **kwargs}


Q = "帮我逐句标注文章的立场"
FOLLOW = reply(questions=["引语里的看法也要算吗？"], choices=["只看作者本人","引语也算"],
               rationale="建议把作者和被引述者分开。")
PLAN = reply(steps=[{"tool":"markers","description":"标出作者本人的立场，排除引语。",
                     "layers":[{"name":"作者立场","labels":["支持","反对"],
                                "guide":"只看明确评价。","include":"我支持","exclude":"他说"}]}])


def test_model_question_is_preserved_and_answer_guides_execution(tmp_path, monkeypatch):
    w = setup_project(tmp_path)
    calls = connect(w, monkeypatch, FOLLOW, PLAN,
                    {"items":[{"sid":1,"markers":[]},{"sid":2,"markers":[
                        {"text":"赞成","occurrence":1,"layer":"作者立场","label":"支持","reason":"直接评价"}]}]})
    first = ask(w, Q)
    assert first["job"]["status"] == "clarify" and not first["runs"]
    assert first["job"]["inquiry"]["choices"] == FOLLOW["choices"]
    v = ask(w, "按你的建议来", replyTo=first["job"]["id"])
    assert calls[1]["annotation"]["goal"] == Q
    assert calls[1]["annotation"]["decisions"] == [{"question":FOLLOW["questions"][0],"answer":"只看作者本人"}]
    assert calls[1]["annotation"]["decide"]
    assert "Private sentence" not in str(calls) and "private-filename" not in str(calls)
    assert not v["job"]["inquiry"] and v["runs"][0]["title"] == Q
    assert v["markers"]["remaining"] == 2 and len(calls) == 2
    with pytest.raises(ValueError, match="stale"):
        ask(w, "引语也算", replyTo=first["job"]["id"])
    result = send(w, "annotate", revision=w.revision, consent=True, all=True)
    assert result["markers"]["remaining"] == 0
    assert result["markers"]["summary"][0]["label"] == "支持"


def test_no_schema_homework_and_free_text_revision(tmp_path, monkeypatch):
    w = setup_project(tmp_path)
    revised = reply(steps=[dict(PLAN["steps"][0],description="引语分开统计")])
    calls = connect(w, monkeypatch, reply(questions=["请填写分类体系和类别"]), PLAN, revised)
    first = ask(w,Q)
    assert len(calls) == 2 and not first["job"]["inquiry"]
    answer = ask(w,"我还想单独比较受访者说的话", refine=True)
    assert calls[-1]["annotation"]["previous_method"][0]["layers"][0]["name"] == "作者立场"
    assert calls[-1]["annotation"]["goal"] == Q
    assert answer["steps"]["markers"]["description"] == "引语分开统计"


def test_offline_conversation_does_not_need_a_form(tmp_path):
    w = setup_project(tmp_path)
    v = ask(w,"帮我逐句标注这批材料")
    assert v["job"]["inquiry"]["choices"]
    v = ask(w,"作者是支持还是反对")
    assert "专家" in v["job"]["inquiry"]["question"]
    v = ask(w,"我只关心作者本人")
    assert len(v["runs"]) == 1
    assert v["steps"]["markers"]["layers"][0]["name"] == "作者的立场"
    v = ask(w,"引语也算，分开统计")
    assert len(v["steps"]["markers"]["layers"]) == 2
    v = ask(w,"改成只看作者本人")
    assert len(v["steps"]["markers"]["layers"]) == 1


def test_switch_tasks_and_connections_do_not_reuse_pending_answers(tmp_path, monkeypatch):
    w = setup_project(tmp_path)
    calls = connect(w, monkeypatch, FOLLOW, reply(steps=[{"tool":"frequency"}]))
    ask(w,Q)
    result = ask(w,"换个问题，帮我统计词频")
    assert result["tab"] == "frequency" and "annotation" not in calls[-1]
    calls = connect(w, monkeypatch, FOLLOW)
    ask(w,Q)
    assert not calls[0]["history"]


def test_second_clarification_uses_both_decisions(tmp_path, monkeypatch):
    w = setup_project(tmp_path)
    calls=connect(w,monkeypatch, FOLLOW, reply(questions=["只关心对政策的态度吗？"],choices=["只看政策","所有话题"]), PLAN)
    ask(w,Q)
    ask(w,"只看作者本人")
    v=ask(w,"我只对政策的评价感兴趣")
    assert len(calls[2]["annotation"]["decisions"]) == 2
    assert calls[2]["annotation"]["decide"] and v["job"]["status"] == "complete"
    assert not v["job"]["inquiry"]


def test_reconnect_only_sends_preview_after_explicit_action(tmp_path, monkeypatch):
    w = setup_project(tmp_path)
    connect(w,monkeypatch,FOLLOW,reply(questions=["需要区分话题吗？"],choices=["区分","一起看"]))
    ask(w,Q)
    ask(w,"只看作者本人")
    calls = connect(w,monkeypatch, PLAN)
    preview = w.view()["resumeGoal"]
    assert "只看作者本人" in preview and Q in preview and not calls
    assert "Private sentence" not in preview
    with pytest.raises(ValueError,match="stale"):
        send(w,"resumeGoal",revision=w.revision,consent=False)
    assert not calls
    v=send(w,"resumeGoal",revision=w.revision,consent=True,autoRun=True)
    assert calls[0]["question"] == preview and not calls[0]["history"]
    assert not v["resumeGoal"] and v["markers"]["remaining"] == 2


def test_clearing_or_replacing_a_draft_forgets_transfer(tmp_path, monkeypatch):
    w = setup_project(tmp_path)
    connect(w,monkeypatch,FOLLOW)
    ask(w,Q)
    send(w,"forget")
    assert w.view()["resumeGoal"] == Q
    assert not send(w,"clearChat")["resumeGoal"]
