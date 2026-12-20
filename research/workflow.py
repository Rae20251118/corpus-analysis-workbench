"""A bounded LangGraph research job. Only routing flags enter checkpoints."""

from dataclasses import dataclass, field
import re
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langsmith import tracing_context
from core.programs import ProgramError

from .assistant import Frequency, Keywords, Kwic, Ngrams, Reply, Report
from .execution import TOOL_IDS, invoke_steps, validate
from .patterns import local_rule, is_task
from .measures import local_measure


def local_plan(question, has_reference, language="zh", window=5):
    """Propose reversible defaults for common tasks when no model is connected."""
    steps, missing, unsupported = [], [], []
    q = question.casefold()
    action = re.search(r"统计|计算|生成|列出|查找|找出|搜一下|筛选|筛出|检索|提取|对比|比较|分析一下|查看|"
                       r"\b(count|compute|list|run|show|find|compare|extract|search)\b", q)
    method = re.search(r"如何|怎么|为什么|什么是|怎样|是否|区别|怎么选|\b(how|why|what|which)\b", q)
    if (action or is_task(q)) and (not method or re.search(r"how often|how many|请统计", q)):
        measure = local_measure(question, language)
        if measure:
            steps.append(measure)
        rule = None if measure else local_rule(question, language)
        if rule and "kwic" not in q and "上下文" not in q:
            steps.append(rule)
        elif "构式" in q or "句型" in q or "construction" in q:
            missing.append("example")
        elif re.search(r"词频|词表|word ?list|word frequenc", q):
            steps.append(Frequency(tool="frequency"))
        if re.search(r"关键词(?:表|分析|对比)?|哪些词.{0,14}更常见|keyness|\bkeywords?\b", q) and "kwic" not in q:
            if not has_reference:
                unsupported.append("keywords")
            else:
                value = re.search(r"(?:最低词频|最小词频|minimum(?: frequency)?)\s*(\d+)", q)
                steps.append(Keywords(tool="keywords", minimum=int(value[1]) if value else 1))
        if "kwic" in q or "上下文" in q:
            node = re.search(r"(?:检索|查找|查看|kwic\s+(?:for\s+)?)\s*['“‘\"]?([a-z][a-z'’-]*)", q)
            if not node:
                node = re.search(r"([a-z][a-z'’-]*)['”’\"]?\s*的\s*(?:kwic|上下文)", q)
            span = re.search(r"(?:左右各|每侧|窗口为?|window(?: of)?)\s*(\d+)", q)
            if node and (not span or int(span[1]) <= 50) and node[1] != "kwic":
                steps.append(Kwic(tool="kwic", query=node[1].strip("'’"), window=int(span[1]) if span else window))
            else:
                missing.append("kwicParams")
        n = re.search(r"([123])[- ]?(?:gram|元组)", q)
        if n:
            steps.append(Ngrams(tool="ngrams", n=int(n[1])))
        if steps:
            report = local_report(q, steps[-1].tool, language)
            if report:
                steps.append(report)
    return Reply(advice=[], steps=steps, questions=missing, unsupported=unsupported)


def local_report(question, source, language):
    if not source:
        return None
    first = re.search(r"(?:前\s*|top\s*)([1-9]\d{0,5})", question, re.I)
    minimum = re.search(r"(?:至少|不少于|at least)\s*(\d+)\s*(?:次|times?)", question, re.I)
    groups, filters, criteria = [], [], []
    en = language == "en"
    if source == "metric":
        ascending = bool(re.search(r"升序|从低到高|从小到大|最低|ascending|lowest", question, re.I))
        if first or ascending or re.search(r"排序|降序|从高到低|从大到小|最高|descending|rank|highest", question, re.I):
            label = ("Ascending" if ascending else "Descending") if en else ("从低到高" if ascending else "从高到低")
            if first:
                label += (" · first " if en else " · 前 ") + first[1]
            return Report(tool="report", source=source, order="value", descending=not ascending,
                          limit=int(first[1]) if first else None, description=label)
    if source == "construction":
        for term, name, zh, english in [
            (r"(?:按|分)(?:不同)?(?:文件|材料)|by file", "document", "文件", "file"),
            (r"按(?:最后一个词|末词|名词)|by (?:last word|noun)", "last", "末词", "last word"),
            (r"按(?:首词|第一个词)|by first word", "first", "首词", "first word"),
            (r"按(?:间隔|中间词数|修饰词数)|by gap", "between", "中间词数", "intervening words"),
            (r"按(?:类别|分类)|by category", "category", "类别", "category"),
        ]:
            if re.search(term, question, re.I):
                groups.append(name)
                criteria.append(english if en else zh)
        # The construction view already provides the per-file table.
        if groups == ["document"] and not first:
            return None
    if minimum and source in ("frequency", "ngrams"):
        filters.append({"field":"frequency", "op":"ge", "value":int(minimum[1])})
        criteria.append(("at least " if en else "至少 ") + minimum[1] + (" hits" if en else " 次"))
    if first:
        criteria.append(("top " if en else "前 ") + first[1])
    if criteria:
        return Report(tool="report", source=source, filters=filters, group_by=groups,
                      limit=int(first[1]) if first else None,
                      description=("Summarize by " if en else "汇总结果 · ") + " · ".join(criteria))
    return None


class Flags(TypedDict, total=False):
    route: str


@dataclass
class Job:
    question: str
    text: str = field(repr=False)
    reference: str = field(repr=False)
    config: object
    enabled: tuple = TOOL_IDS
    reply: Reply | None = None
    evidence: list = field(default_factory=list)
    stages: list = field(default_factory=list)
    outputs: list = field(default_factory=list, repr=False)
    status: str = "new"
    uid: str = field(default_factory=lambda: uuid4().hex)
    sections: list = field(default_factory=list, repr=False)
    previous: dict = field(default_factory=dict, repr=False)
    manual: bool = False
    recovery: str = ""
    brief: dict = field(default_factory=dict, repr=False)
    inquiry: dict = field(default_factory=dict)

    def start(self, retrieve, plan, *, manual=False):
        self._params = {"configurable": {"thread_id": self.uid}}
        self._retrieve = retrieve
        self._plan = plan
        self._manual = manual
        builder = StateGraph(Flags)
        for name, node in (("identify", self._identify), ("retrieve", self._search),
                           ("plan", self._propose), ("confirm", self._confirm),
                           ("execute", self._execute), ("check", self._check),
                           ("deliver", self._deliver)):
            builder.add_node(name, node)
        builder.add_edge(START, "identify")
        builder.add_edge("identify", "retrieve")
        builder.add_edge("retrieve", "plan")
        builder.add_conditional_edges("plan", lambda s: s["route"], {"continue": "confirm", "end": END})
        builder.add_conditional_edges("confirm", lambda s: s["route"], {"continue": "execute", "end": END})
        builder.add_edge("execute", "check")
        builder.add_edge("check", "deliver")
        builder.add_edge("deliver", END)
        self._graph = builder.compile(checkpointer=InMemorySaver())
        try:
            self._run({"route": "continue"})
        finally:
            # No model, credentials, or embedding service retained for resume.
            self._retrieve = self._plan = None
        return self

    def _run(self, event):
        try:
            with tracing_context(enabled=False):
                self._graph.invoke(event, self._params)
        except Exception:
            self.status = "failed"
            self.outputs.clear()
            raise

    def resume(self, approved: bool, repair=None):
        if self.status != "waiting" or type(approved) is not bool:
            raise ValueError("stale")
        self._repair = repair
        try:
            self._run(Command(resume=approved))
        finally:
            self._repair = None
        return self

    def _identify(self, state):
        self.stages.append("identify")
        return {}

    def _search(self, state):
        if not self._manual:
            self.evidence = self._retrieve(self.question)
            self.stages.append("retrieve")
        return {}

    def _propose(self, state):
        if not self._manual:
            self.reply = self._plan(self.question, self.evidence)
        self.stages.append("plan")
        if not self.reply or not self.reply.executable:
            self.status = ("clarify" if self.reply and (self.reply.questions or self.reply.unsupported)
                           else "answered" if self.evidence else "insufficient")
        elif any(s.tool not in self.enabled or s.tool in ("report","plot") and s.source not in self.enabled
                 or getattr(s, "program", None) and "metric" not in self.enabled
                 for s in self.reply.steps):
            self.status = "disabled"
        elif not self.text.strip():
            self.status = "needsCorpus"
        elif any(s.tool == "keywords" or getattr(s,"measure",None)=="compare" for s in self.reply.steps) and not self.reference.strip():
            self.status = "needsReference"
        else:
            self.status = "waiting"
        return {"route": "continue" if self.status == "waiting" else "end"}

    def _confirm(self, state):
        if not self._manual and interrupt({"job": self.uid}) is not True:
            self.status = "cancelled"
            return {"route": "end"}
        self.status = "approved"
        self.stages.append("confirm")
        return {"route": "continue"}

    def _execute(self, state):
        def execute():
            return invoke_steps(
                self.reply, self.text, self.config, confirmed=self.status == "approved",
                reference=self.reference, enabled=self.enabled, sections=self.sections, previous=self.previous,
            )
        generated = next((s for s in self.reply.steps if getattr(s, "program", None)), None)
        if generated:
            self.stages.append("trial")
        try:
            self.outputs = execute()
        except ProgramError as exc:
            if (not generated or not getattr(self, "_repair", None) or
                    str(exc) not in {"programRuntime","programOutput","programTests","programSpan"}):
                raise
            self.stages.append("repair")
            generated.program = self._repair(generated, str(exc))
            self.outputs = execute()
        self.stages.append("execute")
        return {}

    def _check(self, state):
        if not validate(self.reply, self.outputs, self.text, self.config):
            raise ValueError("quality")
        self.stages.append("check")
        return {}

    def _deliver(self, state):
        self.status = "complete"
        self.stages.append("deliver")
        return {}
