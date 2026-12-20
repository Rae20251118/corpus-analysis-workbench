"""Session-scoped application controller. Only view() is sent to the UI."""
from base64 import b64decode, b64encode
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from functools import lru_cache
import hashlib
import json
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.concordance import empty_kwic_result
from core.frequency import calculate_stats, frequency_table
from core.preprocessing import PreprocessingConfig, preprocess_tokens
from core.reader import locate
from export.excel import export_analysis_to_xlsx
from . import ROOT, KNOWLEDGE
from .assistant import Construction, Reply, Report, advise, repair_program
from .catalog import discover
from .fieldwork import search as supplemental_search
from .documents import DocumentStore
from .materials import prepare
from . import studies
from .guidance import annotation_intent, combined, local_layers, new_request, prompt_for, recommended, refinement
from .markers import Markers, annotation_task, overview, preset, profiles, supplied_layers, design_method
from .patterns import action_request, is_task, review_examples
from .execution import TOOL_IDS, table_of
from .models import DEEPSEEK, DASHSCOPE, ChatCompletions, AssistantError
from .retrieval import Library, Evidence, focused_methods, planning_notes
from .vectors import Encoder, VectorSearch, ready
from .workflow import Job, local_plan, local_report


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    top: int = Field(5, ge=1, le=5)
    size: int = Field(800, ge=200, le=1200)
    overlap: int = Field(100, ge=0, le=300)
    tokens: int = Field(1600, ge=512, le=4096)
    window: int = Field(5, ge=0, le=50)
    semantic: bool = True
    share: bool = False

    @model_validator(mode="after")
    def valid(self):
        if self.overlap > self.size // 2:
            raise ValueError("overlap")
        return self


@lru_cache(maxsize=1)
def encoder(folder):
    return Encoder(folder)


@lru_cache(maxsize=1)
def library(folder, stamp):
    return Library(folder)


@lru_cache(maxsize=1)
def vectors(folder, marker):
    return VectorSearch(folder, encoder(folder))


def as_file(item):
    name = item["name"].replace("\\", "/").split("/")[-1][:200]
    return name, b64decode(item["data"], validate=True)


@dataclass
class Project:
    name: str
    sample: bool = False
    files: dict = field(default_factory=dict, repr=False)
    materials: dict = field(default_factory=dict, repr=False)
    config: PreprocessingConfig = field(default_factory=PreprocessingConfig)
    results: dict = field(default_factory=dict, repr=False)
    steps: dict = field(default_factory=dict)
    history: list = field(default_factory=list)
    turns: list = field(default_factory=list, repr=False)
    runs: list = field(default_factory=list, repr=False)
    selected_run: str = ""
    resume_goal: str = field(default="", repr=False)
    job: Job | None = field(default=None, repr=False)

    def text(self, slot):
        return self.files.get(slot, ("", ""))[1]

    def rebuild(self, slot):
        items = self.materials.get(slot, [])
        if items:
            self.files[slot] = (items[0].name, "\f".join(item.text for item in items))
        else:
            self.files.pop(slot, None)
            self.materials.pop(slot, None)

    def sections(self):
        if "target" in self.materials:
            return [part for m in self.materials["target"] for part in m.sections()]
        return [(self.files["target"][0], 0, self.text("target"))] if "target" in self.files else []

    def add(self, slot, name, content, append):
        item = prepare(name, content)
        if not calculate_stats(item.text, self.config).total_tokens and not (
                slot == "target" and re.search(r"[\u3400-\u9fff]", item.text)):
            raise ValueError("noTokens")
        items = self.materials.get(slot, []) if append else []
        if any(old.digest == item.digest for old in items):
            raise ValueError("duplicate")
        if any(old.name == name for old in items):
            item.name = f"{Path(name).stem} ({item.digest[:7]}){Path(name).suffix}"
        if self.sample:
            self.files.clear()
            self.turns.clear()
            self.history.clear()
            self.sample = False
            self.name = Path(name).stem[:60]
            self.config = PreprocessingConfig()
        self.materials[slot] = [*items, item]
        self.rebuild(slot)

    def refresh(self):
        text = self.text("target")
        self.stats = calculate_stats(text, self.config)
        self.overview = overview(self.sections())
        self.reference_size = calculate_stats(self.text("reference"), self.config).total_tokens
        freq = frequency_table(text, config=self.config)
        self.valid = bool(self.stats.total_tokens and freq.frequency.sum() == len(preprocess_tokens(text, self.config)))
        self.results = {"frequency": freq}
        self.runs.clear()
        self.selected_run = ""
        self.resume_goal = ""
        self.steps.clear()
        self.job = None

    def export(self, sheets=None):
        meta = {
            "target_sha256": hashlib.sha256(self.text("target").encode()).hexdigest(),
            "reference_sha256": hashlib.sha256(self.text("reference").encode()).hexdigest(),
            "reference_tokens": self.reference_size,
            "keyword_method": "Positive keywords only; full 2x2 G², base-token denominators",
            **{tool: json.dumps(step) for tool, step in self.steps.items()},
        }
        active = next((r for r in self.runs if r["id"]==self.selected_run),None)
        if active and active.get("method"):
            meta["paper_method"] = json.dumps(active["method"],ensure_ascii=False)
        return export_analysis_to_xlsx(
            self.stats, self.results["frequency"], self.results.get("kwic", empty_kwic_result()),
            self.config, self.results.get("ngrams"), self.results.get("collocations"),
            self.results.get("keywords"), meta,
            construction=self.results.get("construction"),
            markers=self.results.get("markers"),
            study=self.results.get("statistics"), plot=self.results.get("plot"),
            report=self.results.get("report"), metric=self.results.get("metric"), sheets=sheets,
            materials=[{"group": slot, "file": m.name, "sha256": m.digest, "ocr_pages": m.scanned,
                        "cleanup": json.dumps(m.changes) if m.cleaned else "original"}
                       for slot, items in self.materials.items() for m in items],
        )


class Workbench:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.store = DocumentStore(self.folder)
        self.has_model = (self.folder / "bge-m3" / "model_quantized.onnx").is_file()
        self.settings = Settings(semantic=self.has_model)
        self.lang = "zh"
        self.enabled = TOOL_IDS
        self.provider = "offline"
        self.client = None
        self.download = None
        self.notice = ""
        self.revision = 0
        self.connection = 0
        self.source = None
        self.projects = [Project("", True, config=PreprocessingConfig(stopwords_enabled=True))]
        self.active = 0
        for slot, name in [("target", "climate.txt"), ("reference", "city.txt")]:
            self.project.files[slot] = (name, (ROOT / "sample_data" / name).read_text("utf-8"))
        self.reset()

    @property
    def project(self):
        return self.projects[self.active]

    def reset(self):
        self.project.refresh()
        self.tab, self.page, self.find = "frequency", 0, ""

    def forget(self):
        self.client, self.provider = None, "offline"
        self.connection += 1
        self.invalidate()

    def invalidate(self):
        for p in self.projects:
            # Only an explicit click can submit this visible summary to a new connection.
            if p.job and p.job.brief and (p.job.inquiry or p.job.status in ("waiting","needsCorpus")):
                parts = [p.job.brief["goal"]]
                for turn in p.job.brief["decisions"]:
                    parts.append((turn["question"]+" "+turn["answer"]).strip())
                p.resume_goal = "\n".join(parts)[:1200]
            p.job = None

    def _connect(self, event):
        provider = event["provider"]
        if provider == "offline":
            self.forget()
            return
        fixed = {"deepseek": DEEPSEEK, "qwen": DASHSCOPE}
        if provider not in (*fixed, "custom", "local"):
            raise ValueError("provider")
        base = fixed.get(provider, event.get("base", "").strip())
        candidate = ChatCompletions(base, event["model"].strip(), event["secret"].strip(),
                                    provider == "local", bool(event["json"]), self.settings.tokens)
        if event.get("test"):
            candidate.test_connection()
        self.invalidate()
        self.client, self.provider = candidate, provider
        self.connection += 1

    def _context(self):
        """Do not forward excerpts, names, model credentials or chat from a different connection."""
        p = self.project
        recent = [t for t in p.turns if t["connection"] == self.connection and t["question"]
                  and not t.get("paper")][-6:]
        return {**({("study" if p.job.brief.get("kind") else "annotation"):p.job.brief} if p.job and p.job.brief else {}),
                "history": [{**{k: t[k] for k in ("question", "status", "questions", "remaining")},
                             "steps": [{k:v for k,v in step.items() if k != "program"} for step in t["steps"]]}
                            for t in recent],
                "available": {k: len(table_of(out)) for k, out in p.results.items()
                              if k in self.enabled and k != "report" and (p.valid or k == "markers")},
                "has_materials": bool(p.overview["sentences"]), "materials": p.overview}

    def _followup_layers(self, question):
        study = self.project.results.get("markers")
        if self.tab != "markers" or not study or study.plan.layers or study.marks:
            return None
        layers = supplied_layers(question, self.lang)
        if layers:
            return Markers(description=study.plan.description, layers=layers)
        return None

    def _local(self, question):
        p = self.project
        if (p.job and p.job.brief) or annotation_intent(question):
            layers = [] if self._custom_guide(question) else preset(question, self.lang)
            if not layers and p.job and p.job.brief and (p.job.brief["decisions"] or re.search(
                    r"只看作者|只算作者|作者本人|引语也算|只找推测|only the author|include quoted", question, re.I)):
                layers = local_layers(p.job.brief, self.lang)
            description = question
            if layers and p.job and p.job.brief.get("decisions") and not preset(question,self.lang):
                description = ("Identify " if self.lang=="en" else "逐句判断") + "、".join(x.name for x in layers)
            step = Markers(description=description, layers=layers)
            return Reply(steps=[step], advice=[], questions=[], unsupported=[])
        plan = local_plan(question, bool(p.reference_size), self.lang, self.settings.window)
        if not plan.steps and not plan.unsupported:
            source = p.steps.get("report", {}).get("source") if self.tab == "report" else self.tab
            if source in p.results and source not in ("markers","plot","statistics"):
                report = local_report(question, source, self.lang)
                if report:
                    if self.tab == "report" and not re.search(r"重来|重新|去掉筛选|reset", question, re.I):
                        prior = Report.model_validate(p.steps["report"])
                        report = Report.model_validate({
                            **report.model_dump(),
                            "filters": [x.model_dump() for x in report.filters or prior.filters],
                            "group_by": report.group_by or prior.group_by,
                            "order": report.order or ("" if report.group_by else prior.order),
                            "descending": report.descending if report.order else prior.descending,
                            "limit": report.limit or prior.limit,
                            "description": (prior.description[:150]+" → "+report.description)[:350],
                        })
                    return Reply(steps=[report], questions=[], advice=[], unsupported=[])
        return plan

    def _result_excerpt(self, table):
        """A small, previewable summary. Never include file names, example text or contexts."""
        p = self.project
        if not table or not self.client or (not p.valid and self.tab != "markers"):
            return ""
        en = self.lang == "en"
        if self.tab == "markers":
            study = p.results["markers"]
            confirmed = int((study.table.status == "confirmed").sum())
            lines = [f"Human-confirmed sentences: {confirmed} / {len(study.table)}. Keep statuses separate." if en else
                     f"人工确认 {confirmed} 句，共 {len(study.table)} 句。不同状态分别报告，初筛和模型结果未经人工验证。"]
            populated = study.breakdown()
            states = {"confirmed":"人工确认","suggested":"模型标注","uncertain":"有疑问","screened":"规则初筛"}
            for x in populated[:10]:
                status = x["status"] if en else states[x["status"]]
                lines.append(f"{status} · {x['layer']} · {x['label']} · {x['markers']} "
                             + ("markers in " if en else "处，涉及 ") + str(x["sentences"])
                             + (" sentences" if en else " 句"))
            if len(populated) > 10:
                lines.append("Only the first 10 categories shown." if en else "仅列出前 10 个有记录的类别。")
            return "\n".join(lines)
        lines = ([f"{self.tab} · {table['total']} rows · {p.stats.total_tokens} corpus tokens"]
                 if en else [f"表内共 {table['total']} 行 · 语料共 {p.stats.total_tokens} 词"])
        if self.tab == "construction":
            total = p.results["construction"].summary()[0]
            keys = {"candidates":"候选","included":"计入","excluded":"排除","pending":"待核对"}
            lines = [f"{p.stats.total_tokens} corpus tokens" if en else f"语料共 {p.stats.total_tokens} 词",
                     " · ".join(f"{key if en else name}={total[key]}" for key,name in keys.items())]
            counts = p.results["construction"].table.category.value_counts()
            lines.extend(f"{name} = {count}" for name, count in counts.items() if name)
        else:
            blocked = {"sentence","document","match","reason","left_context","right_context","rule","match_start"}
            fields = [(i,k) for i,k in enumerate(table["columns"]) if k not in blocked]
            if not fields:
                return ""
            names = {"measure":"指标","value":"结果","tokens":"词数",
                     "word":"词项","frequency":"频次","pmw":"每百万词频次","rank":"排名","rows":"行数",
                     "category":"类别","keyword":"检索词","last":"末词","first":"首词","length":"词数",
                     "match_index":"序号","token_position":"词位","between":"中间词数","verdict":"核对结果",
                     "n-gram":"词组","Collocate":"搭配词","target":"目标组","reference":"参照组",
                     "ref_pmw":"参照组每百万词频次","target_pmw":"目标组每百万词频次","relative_frequency":"相对频率"}
            lines.append(" | ".join(k if en else names.get(k,k) for i,k in fields))
            for row in table["rows"][:10]:
                line = " | ".join(str(row[i])[:75] for i,k in fields)
                if sum(len(x)+1 for x in lines)+len(line) > 1200:
                    break
                lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _custom_guide(question):
        return bool(re.search(r"按我|我上传的(?:分类|判据|标准|编码表|文献|论文)|我的分类|自定义|改为|改成|只标|"
                              r"only mark|custom labels|my (?:coding|guidelines|codebook)", question, re.I))

    def retrieve(self, question):
        current = self.project.job
        if current and current.brief.get("kind"):
            doc = studies.selected(self.store,question) if current.brief["kind"]=="paper" else None
            return self.store.methods(doc) if doc else []
        if self._followup_layers(question):
            return []
        _, guides = profiles(question, self.lang)
        if guides and not self._custom_guide(question):
            # Specific theory guides outrank generic matches for "corpus" and "classification".
            return guides
        if annotation_intent(question) or (self.project.job and self.project.job.brief):
            return self.store.search(question, limit=self.settings.top) if self.store.inventory() else []
        # Keep everyday counting fast. Complex requests can consult matched methods during planning.
        consult_sources = re.search(r"参考|依据|文献|知识库|论文中|按照.+方法|based on|sources?|literature", question, re.I)
        if not consult_sources and ((not self.client and self._local(question).executable)
                                    or (self.client and action_request(question))):
            focus = planning_notes(self.folder, question)
            if not focus or not any("aclanthology.org/" in note.url for note in focus):
                return focus[:self.settings.top]
            try:
                dense = encoder(self.folder) if self.settings.semantic and self.has_model else None
                papers = supplemental_search(self.folder, question, dense, focus=focus, limit=1)
            except Exception:
                papers = supplemental_search(self.folder, question, focus=focus, limit=1)
            return (focus + papers)[:self.settings.top]
        focus = focused_methods(question)
        stamp = tuple(p.stat().st_mtime_ns if p.is_file() else 0 for p in (
            self.folder / "passages.json", KNOWLEDGE / "sources.json", KNOWLEDGE / "cards.json",
            KNOWLEDGE / "constructions.json", KNOWLEDGE / "research-methods.json",
            KNOWLEDGE / "research-papers.json"))
        lib = library(self.folder, stamp)
        limit = self.settings.top
        dense = self.settings.semantic and self.has_model
        try:
            rerank = None
            if dense and ready(self.folder):
                marker = (self.folder / "vectors.ready").read_text("utf-8")
                rerank = lambda q: vectors(self.folder, marker)(q)
            builtins = lib.search(question, limit=limit, vector_search=rerank)
            local = self.store.search(question, encoder(self.folder) if dense and self.store.inventory() else None,
                                      limit=limit)
            papers = supplemental_search(self.folder, question, encoder(self.folder) if dense else None, focus=focus)
        except Exception:
            if not dense:
                raise
            self.notice = "fallback"
            builtins = lib.search(question, limit=limit)
            local = self.store.search(question, limit=limit)
            papers = supplemental_search(self.folder, question, focus=focus)
        hits = focus[:1] + local[:1] + papers[:1] + focus[1:] + builtins[:2] + local[1:] + papers[1:] + builtins[2:]
        if not focus:
            hits = local[:1] + builtins[:1] + papers[:1] + builtins[1:2] + local[1:] + papers[1:] + builtins[2:]
        return list({doc.id: doc for doc in hits}.values())[:limit]

    def plan(self, question, evidence):
        if self.project.job and self.project.job.brief.get("kind"):
            return studies.plan(self,question,evidence)
        followup = self._followup_layers(question)
        if followup and not any(e.kind == "result" for e in evidence):
            return Reply(advice=[], questions=[], unsupported=[], steps=[followup])
        brief = self.project.job.brief if self.project.job else {}
        action = (bool(brief) or action_request(question)) and not any(e.kind == "result" for e in evidence)
        en = self.lang == "en"
        job = self.project.job

        def recovery(code):
            if job:
                job.recovery = code

        def local():
            reply = self._local(question)
            if action and not reply.steps and not reply.questions and not reply.unsupported:
                reply.unsupported = ["other"]
            return reply

        def recover(reason, failed=None):
            candidate = local()
            if action and (candidate.executable or candidate.unsupported == ["keywords"]):
                recovery("local" if candidate.executable else "reference")
                if failed and failed.remaining and not annotation_task(question):
                    candidate.remaining = failed.remaining
                elif not annotation_task(question) and candidate.executable and re.search(
                        r"以及|并且|再(?:做|比较|分析|检验)|显著性|相关性|回归|置信区间|\band\b|regression|significan", question, re.I):
                    candidate.remaining = ["Only the listed operations ran. Check any other requested comparisons or tests."
                                           if en else "仅执行了下列步骤。未列出的比较、检验或其他要求仍需处理。"]
                if not annotation_task(question):
                    evidence.clear()
                return candidate
            recovery(reason)
            if action or reason == "unsupported":
                evidence.clear()
            if not action:
                candidate = Reply(advice=[], questions=[], steps=[], unsupported=["other"])
            if failed:
                candidate.questions = failed.questions[:1]
                candidate.remaining = failed.remaining
            if not candidate.questions and not candidate.unsupported:
                candidate.unsupported = ["other"]
            return candidate

        if action and preset(question, self.lang) and not self._custom_guide(question) and not brief.get("decisions"):
            return local()
        if not self.client:
            candidate = local()
            if candidate.unsupported == ["other"]:
                recovery("offline")
                evidence.clear()
            return candidate
        visible = [i for i, d in enumerate(evidence, 1)
                   if self.settings.share or d.kind not in ("personal", "supplements")]
        allowed = [evidence[i-1] for i in visible]
        if action and annotation_task(question) and self._custom_guide(question) and evidence and not allowed:
            recovery("privateGuide")
            return local()
        if not allowed and evidence and not is_task(question) and not self.project.turns:
            self.notice = "private"
            return local()
        try:
            reply = advise(question, allowed, self.client, language=self.lang, context=self._context(),
                           has_reference=bool(self.project.reference_size), enabled=self.enabled,
                           task_only=not allowed, require_action=action)
        except AssistantError:
            if any(e.kind == "result" for e in evidence):
                raise
            return recover("model")
        if "other" in reply.unsupported:
            return recover("unsupported", reply)
        if brief and reply.questions:
            reply.advice = []
            return reply
        if action and brief and not any(s.tool == "markers" for s in reply.steps):
            return recover("unsupported", reply)
        # Source numbers in the model response refer only to the shared subset.
        for claim in reply.advice:
            claim.sources = [visible[i-1] for i in claim.sources]
        return reply

    def _finish(self, job):
        p = self.project
        if job.brief and job.reply:
            if job.status == "clarify" and job.reply.questions:
                job.inquiry = dict(question=job.reply.questions[0], choices=job.reply.choices, why=job.reply.rationale)
            elif job.status == "complete" and any(
                    s.tool == "markers" and not s.layers for s in job.reply.steps):
                job.inquiry = prompt_for(job.brief, self.lang)
                if any(item["question"] == job.inquiry["question"] for item in job.brief["decisions"]):
                    job.inquiry = dict(
                        question=("I’ve kept your requirements. Connect a model to design a method for this task."
                                  if self.lang=="en" else "你的要求已保留。连接模型后，我可以根据这些要求拟定具体方法。"),
                        why="", choices=[], needsModel=True)
        if job.status == "complete":
            for step, output in zip(job.reply.steps, job.outputs):
                if p.steps.get("report", {}).get("source") == step.tool:
                    p.steps.pop("report")
                    p.results.pop("report", None)
                p.results[step.tool] = output
                p.steps[step.tool] = step.model_dump()
            tools = [s.tool for s in job.reply.steps]
            self.tab, self.page, self.find = tools[-1], 0, ""
            if "markers" in tools and "plot" not in tools:
                self.tab = "markers"
                p.results["markers"].basis = [e.title+" · "+e.locator for e in job.evidence if e.kind=="guide"]
                if not self.client:
                    p.results["markers"].screen(self.lang)
            if "report" in tools and p.steps["report"]["source"] not in tools:
                tools.insert(0, p.steps["report"]["source"])
            if "plot" in tools and p.steps["plot"]["source"] not in tools:
                tools.insert(0,p.steps["plot"]["source"])
            if job.brief.get("decisions") and p.runs and p.runs[0]["id"] == p.selected_run:
                draft = p.runs[0]["results"].get("markers")
                if draft and not draft.plan.layers:
                    p.runs.pop(0)
            p.selected_run = job.uid
            method = None
            if job.brief.get("kind")=="paper":
                method = dict(passages=[dict(file=e.title,location=e.locator) for e in job.evidence],
                              steps=tools,limitations=job.reply.remaining)
            p.runs.insert(0, dict(id=job.uid, title=(job.brief["goal"] if job.brief else
                                job.question or p.steps[self.tab].get("description","")),
                                tab=self.tab, time=datetime.now().strftime("%H:%M"),method=method,
                                results={t:p.results[t] for t in tools}, steps={t:p.steps[t] for t in tools if t in p.steps}))
            del p.runs[30:]
        if not getattr(job, "manual", False):
            turn = {"id": job.uid, "question": job.question, "status": job.status,
                    "paper":job.brief.get("kind")=="paper",
                    "steps": [s.model_dump() for s in job.reply.steps] if job.reply else [],
                    "questions": ([job.inquiry["question"]] if job.inquiry else list(job.reply.questions) if job.reply else []),
                    "remaining": list(job.reply.remaining) if job.reply else [],
                    "advice": [a.text for a in job.reply.advice] if job.reply else [],
                    "counts": [len(table_of(x)) for x in job.outputs], "connection": self.connection}
            if p.turns and p.turns[-1]["id"] == job.uid:
                p.turns[-1] = turn
            else:
                p.turns.append(turn)
                del p.turns[:-40]
        if job.status != "waiting":
            p.history.insert(0, {"time": datetime.now().strftime("%H:%M"), "status": job.status,
                                 "question": job.question,
                                 "tools": [s.tool for s in job.reply.steps] if job.reply else []})
            del p.history[40:]

    def _job(self, question, reply=None, *, excerpt="", brief=None):
        p = self.project
        p.resume_goal = ""
        job = Job(question, p.text("target"), p.text("reference"), p.config, self.enabled, reply,
                  sections=p.sections(), previous=p.results)
        job.manual = reply is not None
        p.job = job
        job.brief = brief or {}
        retrieve = self.retrieve
        plan = self.plan
        if job.brief and job.brief["decisions"] and (job.brief.get("kind") or not self._followup_layers(question)):
            query = combined(job.brief)
            retrieve = lambda _: self.retrieve(query)
            plan = lambda _, evidence: self.plan(query, evidence)
        if excerpt:
            result = Evidence("current", "result", "当前分析结果", "", "", "当前项目" if self.lang == "zh"
                              else "Current project", excerpt, english_title="Current analysis")
            retrieve = lambda q: [result]
        try:
            job.start(retrieve, plan, manual=reply is not None)
        finally:
            self._finish(job)

    def _resume(self, job, approved):
        fix = (lambda step, why: repair_program(self.client, step, why)) if self.client else None
        try:
            job.resume(approved, repair=fix)
        finally:
            if job.status in ("failed", "complete", "cancelled"):
                self._finish(job)

    def _ask(self, question, auto_run=False, refine=False, resume=False):
        p = self.project
        previous = p.job
        proceed = re.fullmatch(
            r"(?:好(?:的)?|可以|请|那就|帮我)?\s*(?:继续(?:帮我)?(?:做|分析|执行|筛选|下去)?|接着做|"
            r"开始(?:分析|执行)?|按(?:这个|方案)做|执行|确认|行|好(?:的)?|可以|continue|proceed|go ahead|run it|yes)"
            r"[\s！!。,.，吧]*", question, re.I)
        brief = studies.continue_study(previous,question,self.tab,proceed)
        if brief:
            proceed = False
        elif previous and previous.brief and not previous.brief.get("kind") and previous.status in ("waiting","clarify","complete","needsCorpus") and (
                refine or question in previous.inquiry.get("choices", []) or
                not new_request(question) and (previous.inquiry or refinement(question))):
            prior = previous.inquiry
            answer = question
            if (proceed or recommended(question)) and prior.get("choices") and question not in prior["choices"]:
                answer = prior["choices"][0]
            decisions = previous.brief["decisions"] + [
                {"question":prior.get("question",""),"answer":answer}]
            brief = dict(goal=previous.brief["goal"], decisions=decisions[-5:],
                         decide=bool(proceed or recommended(question) or len(decisions)>=2))
            if previous.brief.get("previous_method"):
                brief["previous_method"] = previous.brief["previous_method"]
            if not prior and previous.reply:
                brief["previous_method"] = [s.model_dump() for s in previous.reply.steps if s.tool=="markers"]
            proceed = False
        elif resume or annotation_intent(question):
            brief = dict(goal=question, decisions=[], decide=False)
        if proceed:
            if not previous and self.tab == "markers" and p.results.get("markers"):
                self.notice = "offerMarkers"
                return
            if previous and previous.status == "waiting":
                self._resume(previous, True)
                return
            if previous and previous.status == "complete" and not previous.reply.remaining:
                # Reopen computed data, preserving decisions instead of running it again.
                self.tab, self.page, self.find = previous.reply.steps[-1].tool, 0, ""
                if self.tab == "markers":
                    self.notice = "offerMarkers"
                    return
                if self.client and any(s.tool == "construction" for s in previous.reply.steps) and (
                        p.results["construction"].table.verdict == "pending").any():
                    self.tab = "construction"
                    self.notice = "offerReview"
                    return
                self.notice = "alreadyDone"
                return
            recent = next((x for x in reversed(p.turns) if x["connection"] == self.connection
                           and x["status"] != "cancelled"), None)
            if recent and (not previous or previous.status != "cancelled"):
                if previous and previous.recovery and previous.status != "complete":
                    self.notice = "needsChange"
                    return
                question = recent["question"] if action_request(recent["question"]) else ((
                            "Run the analysis on my materials. " if self.lang == "en"
                             else "请分析我上传的材料，执行这个需求。") + recent["question"])[:1200]
            else:
                self.notice = "noPrevious"
                return
        elif not brief and not self.client and previous and previous.question:
            # Resolve common local refinements against the previous pattern or clarification.
            if previous.status == "clarify" and not is_task(question):
                question = (previous.question[:700] + " “" + question + "”")[:1200]
            elif re.search(r"改成|改为|换成|最多|至多|只算|只要|only|instead", question, re.I):
                number = re.search(r"(?:最多|至多|改成|改为|at most)\s*(\d{1,2})", question, re.I)
                if re.search(r"[+＋]\s*\d+\s*(?:个|各)?", previous.question) and (number or "原形" in question):
                    updated = (re.sub(r"([+＋]\s*)\d+", lambda m: m[1]+number[1], previous.question, count=1)
                               if number else previous.question)
                    question = (updated[:800] + " " + question)[:1200]
        self._job(question, brief=brief)
        job = p.job
        if job.status == "waiting" and p.results.get("markers") and p.results["markers"].marks and any(
                s.tool == "markers" for s in job.reply.steps):
            job.recovery = "replaceMarkers"
            return
        if auto_run and job.status == "waiting" and not self.notice and brief.get("kind")!="paper":
            # A new construction search would replace manual decisions. Ask first in that case.
            old = p.results.get("construction")
            replacing = any(s.tool == "construction" for s in job.reply.steps)
            if not (replacing and old is not None and (old.table.verdict != "pending").any()):
                self._resume(job, True)

    def dispatch(self, event):
        self.revision += 1
        self.notice, self.download = "", None
        self.source = None
        op = event["op"]
        p = self.project
        if op == "language":
            self.lang = "en" if event["lang"] == "en" else "zh"
        elif op == "new":
            name = event["name"].strip()[:60]
            if not name:
                raise ValueError("name")
            self.projects.append(Project(name))
            self.active = len(self.projects) - 1
            self.reset()
        elif op == "switch":
            index = int(event["index"])
            if not 0 <= index < len(self.projects):
                raise ValueError("project")
            self.active = index
            self.tab, self.page, self.find = "frequency", 0, ""
        elif op == "clearChat":
            p.resume_goal = ""
            p.turns.clear()
            p.history.clear()
            p.job = None
            for run in p.runs:
                run["title"] = ""
        elif op == "openRun":
            run = next((r for r in p.runs if r["id"] == event.get("id")), None)
            if not run or event.get("revision") != self.revision-1:
                raise ValueError("stale")
            p.job = None
            p.resume_goal = ""
            if p.steps.get("report", {}).get("source") in run["results"]:
                p.steps.pop("report")
                p.results.pop("report", None)
            p.results.update(run["results"])
            p.steps.update(run["steps"])
            self.tab, self.page, self.find = run["tab"], 0, ""
            p.selected_run = run["id"]
        elif op == "clearCorpus":
            p.materials.clear()
            p.files.clear()
            p.sample = False
            self.reset()
        elif op in ("corpus", "removeCorpus", "clean"):
            slot = event["slot"]
            if slot not in ("target", "reference"):
                raise ValueError("format")
            if op == "corpus":
                pending = p.resume_goal
                if p.job and p.job.brief.get("kind") and p.job.status in ("clarify","needsCorpus","waiting","needsReference"):
                    pending = combined(p.job.brief)
                name, content = as_file(event)
                p.add(slot, name, content, event.get("append") is True)
            elif event.get("id"):
                item = next((m for m in p.materials.get(slot, []) if m.digest == event["id"]), None)
                if item is None:
                    raise ValueError("stale")
                if op == "clean":
                    item.cleaned = not item.cleaned
                else:
                    p.materials[slot].remove(item)
                p.rebuild(slot)
            else:
                p.files.pop(slot, None)
                p.materials.pop(slot, None)
            self.reset()
            if op=="corpus" and pending and studies.route(pending):
                p.resume_goal = pending
        elif op in ("annotate", "confirmSentence", "setLayers", "designMethod"):
            study = p.results.get("markers")
            if (not study or self.tab != "markers" or "markers" not in self.enabled
                    or event.get("revision") != self.revision-1):
                raise ValueError("stale")
            if op == "designMethod":
                if not self.client or event.get("consent") is not True or study.plan.layers or study.marks:
                    raise ValueError("consent")
                sources = [s for s in self.retrieve(study.plan.description)
                           if self.settings.share or s.kind not in ("personal", "supplements")]
                study.plan, study.basis = design_method(self.client, study.plan.description, sources, self.lang)
                p.steps["markers"].update(study.plan.model_dump())
                if p.job and p.job.uid == p.selected_run and p.job.reply:
                    p.job.inquiry = {}
                    p.job.reply.steps = [study.plan if s.tool=="markers" else s for s in p.job.reply.steps]
                    if p.turns and p.turns[-1]["id"] == p.job.uid:
                        p.turns[-1].update(questions=[],steps=[s.model_dump() for s in p.job.reply.steps])
            elif op == "annotate":
                if event.get("consent") is not True or not self.client:
                    raise ValueError("consent")
                try:
                    study.suggest(self.client, self.lang, single=event.get("single") is True,
                                  retry=event.get("all") is True)
                except (AssistantError, ValueError) as exc:
                    study.issue = "long" if str(exc) == "longExample" else "retry"
                    raise
            elif op == "confirmSentence":
                study.confirm(event["item"])
            else:
                if (study.table.status.isin(["confirmed","suggested","uncertain"]).any()
                        or not event.get("layers")):
                    raise ValueError("layers")
                try:
                    study.plan = Markers(description=study.plan.description, layers=event["layers"])
                except ValueError:
                    raise ValueError("layers") from None
                study.table.loc[study.table.status=="screened","status"] = "pending"
                study.marks.clear()
                study.basis = None
                p.steps["markers"].update(study.plan.model_dump())
                if p.job and p.job.reply:
                    p.job.reply.steps = [study.plan if s.tool == "markers" else s for s in p.job.reply.steps]
        elif op == "expand":
            if self.tab != "construction" or "construction" not in p.steps or event.get("revision") != self.revision-1:
                raise ValueError("stale")
            old = p.steps["construction"]
            step = Construction(tool="construction", pattern="SENTENCE", description=old["description"],
                                categories=old.get("categories", []))
            self._job("", Reply(steps=[step], advice=[], questions=[], unsupported=[]))
        elif op in ("mark", "review"):
            result = p.results.get("construction")
            if not result or self.tab != "construction" or event["revision"] != self.revision-1:
                raise ValueError("stale")
            table = result.table
            categories = p.steps["construction"].get("categories", [])
            if op == "mark":
                hit, label = event["hit"], event["label"]
                if label not in ("keep", "drop", "pending") or hit not in table.hit.values:
                    raise ValueError("stale")
                category = event.get("category", "")
                if category not in (categories if categories and label == "keep" else [""]):
                    raise ValueError("stale")
                table.loc[table.hit == hit, ["verdict", "reason", "category"]] = [label, "", category]
            else:
                if event.get("consent") is not True or not self.client:
                    raise ValueError("consent")
                pending = table[table.verdict == "pending"]
                if event.get("all") is not True:
                    shown = {row[0] for row in self._table()["rows"]}
                    pending = pending[pending.hit.isin(shown)]
                pending = pending.head(12)
                examples = pending[["hit", "match", "sentence", "match_start"]].to_dict(orient="records")
                if not examples:
                    raise ValueError("stale")
                if any(len(x["sentence"]) > 3000 for x in examples):
                    raise ValueError("longExample")
                criterion = p.steps["construction"]["description"]
                for item in review_examples(self.client, criterion, examples, self.lang, categories):
                    label = {"keep": "modelKeep", "drop": "modelDrop", "uncertain": "uncertain"}[item.label]
                    table.loc[table.hit == item.hit, ["verdict", "reason", "category"]] = [
                        label, item.reason, item.category]
            if p.steps.get("report", {}).get("source") == "construction":
                from core.reporting import summarize
                spec = p.steps["report"]
                p.results["report"] = summarize(result, **{k: spec[k] for k in
                    ("filters", "group_by", "order", "descending", "limit")})
        elif op == "preprocess":
            p.config = PreprocessingConfig(**{k: event[k] for k in (
                "lowercase", "include_numbers", "hyphen_handling", "stopwords_enabled")})
            self.reset()
        elif op == "system":
            self.settings = Settings.model_validate({**self.settings.model_dump(), **event["values"]})
            if self.client:
                self.client = replace(self.client, token_budget=self.settings.tokens)
            self.invalidate()
        elif op == "tools":
            self.enabled = tuple(k for k in TOOL_IDS if k in event["enabled"])
            self.invalidate()
        elif op == "connect":
            self._connect(event)
        elif op == "forget":
            self.forget()
        elif op == "upload":
            name, content = as_file(event)
            self.store.ingest(name, content, event["scope"], self.settings.size, self.settings.overlap,
                              encoder(self.folder) if self.has_model else None)
            self.invalidate()
        elif op == "deleteDoc":
            self.store.delete(event["scope"], event["id"])
            self.invalidate()
        elif op == "discuss":
            if event.get("consent") is not True or event.get("revision") != self.revision-1:
                raise ValueError("consent")
            excerpt = self._result_excerpt(self._table())
            question = event["question"].strip()
            if not excerpt or not 0 < len(question) <= 1200:
                raise ValueError("stale")
            self._job(question, excerpt=excerpt)
        elif op == "resumeGoal":
            if not p.resume_goal or event.get("revision") != self.revision-1 or event.get("consent") is not True:
                raise ValueError("stale")
            self._ask(p.resume_goal, event.get("autoRun") is True, resume=True)
        elif op == "ask":
            question = event["question"].strip()
            if not 0 < len(question) <= 1200:
                raise ValueError("question")
            if event.get("replyTo") and (not p.job or p.job.uid != event["replyTo"]):
                raise ValueError("stale")
            self._ask(question, event.get("autoRun") is True, event.get("refine") is True)
        elif op == "manual":
            reply = Reply.model_validate({"advice": [], "questions": [], "unsupported": [],
                                          "steps": [event["step"]]})
            self._job("", reply)
        elif op == "confirm":
            if not p.job or event["job"] != p.job.uid:
                raise ValueError("stale")
            self._resume(p.job, event["approved"])
        elif op == "table":
            if event["tab"] not in TOOL_IDS:
                raise ValueError("format")
            self.tab = event["tab"]
            self.page = max(0, int(event.get("page", 0)))
            self.find = str(event.get("find", ""))[:100]
        elif op == "read":
            documents = [(m.name, m.text) for m in p.materials.get("target", [])]
            if not documents and "target" in p.files:
                documents = [p.files["target"]]
            self.source = locate(documents, p.config, event.get("term"),
                                 document=event.get("document", ""), position=event.get("position", 0),
                                 case_sensitive=not p.config.lowercase and event.get("exact") is True)
        elif op == "export":
            if not p.valid and "markers" not in p.results:
                raise ValueError("quality")
            self.download = b64encode(p.export(event.get("sheets"))).decode("ascii")
        else:
            raise ValueError("unknown")

    def _table(self):
        output = self.project.results.get(self.tab)
        if output is None:
            return None
        table = table_of(output)
        if self.tab == "frequency":
            table = table.copy()
            table["pmw"] = table.frequency * 1e6 / max(self.project.stats.total_tokens, 1)
            table = table.drop(columns=["relative_frequency"])
        if self.tab == "markers" and self.find in ("pending", "uncertain", "suggested", "confirmed","screened"):
            table = table[table.status == self.find]
        elif self.tab == "construction" and self.find == "needsReview":
            table = table[table.verdict.isin(["pending", "uncertain"])]
        elif self.tab == "construction" and self.find == "uncertain":
            table = table[table.verdict == "uncertain"]
        elif self.find:
            mask = table.astype(str).apply(lambda s: s.str.contains(self.find, regex=False, case=False))
            table = table[mask.any(axis=1)]
        length = 8 if self.tab == "markers" else 12 if self.tab == "construction" else 25
        page = min(self.page, max(0, (len(table)-1)//length))
        rows = table.iloc[page*length:page*length+length]
        return {"rows": json.loads(rows.to_json(orient="values", double_precision=12 if "value" in rows else 5)),
                "columns": list(rows.columns), "total": len(table), "page": page, "find": self.find}

    def view(self):
        p = self.project
        job = p.job
        message = None
        if job:
            message = {"id": job.uid, "question": job.question, "status": job.status, "stages": job.stages,
                       "recovery": job.recovery, "inquiry":job.inquiry, "kind":job.brief.get("kind",""),
                       "reading": [] if (job.brief or job.recovery or job.reply and job.reply.steps or
                                         any(e.kind in ("result", "guide") for e in job.evidence))
                                  else discover(self.folder, job.question),
                       "reply": job.reply.model_dump() if job.reply else None,
                       "evidence": [asdict(e) for e in job.evidence]}
        freq = p.results["frequency"]
        top = freq[~freq.word.str.lower().isin(p.config.stopword_set)] if len(freq) else freq
        config = asdict(p.config)
        config.pop("stopwords", None)
        collocation = p.results.get("collocations")
        categories = p.steps.get("construction", {}).get("categories", [])
        category_counts = (p.results["construction"].table.category.value_counts().to_dict() if categories else {})
        table = self._table()
        study = p.results.get("markers")
        marker_view = None
        if study:
            marker_view = {"statuses": study.table.status.value_counts().to_dict(), "issue": study.issue,
                           "counts": study.counts(), "summary":study.breakdown(), "basis":study.basis,
                           "remaining":len(study.pending()),
                           "locked":bool(study.table.status.isin(["confirmed","suggested","uncertain"]).any()),
                           "marks": {row[0]: study.marks.get(row[0], []) for row in table["rows"]}
                           if self.tab == "markers" else {}}
        return {
            "markers": marker_view, "overview": p.overview,
            "runs": [{k:r[k] for k in ("id","time","title","tab")} | {"tools":list(r["results"])} for r in p.runs],
            "selectedRun":p.selected_run,
            "resumeGoal": p.resume_goal,
            "resumeStudy":bool(studies.route(p.resume_goal)),
            "statSummary":p.results["statistics"].summary if "statistics" in p.results else None,
            "figure":({"points":p.results["plot"].table.values.tolist(),**p.results["plot"].summary}
                      if "plot" in p.results else None),
            "revision": self.revision, "lang": self.lang, "notice": self.notice, "download": self.download,
            "projects": [x.name for x in self.projects], "active": self.active, "sample": p.sample,
            "files": {k: {"name": v[0], "chars": len(v[1]), "preview": v[1][:480]} for k,v in p.files.items()},
            "materials": {k: [m.preview() for m in v] for k,v in p.materials.items()},
            "construction": p.results["construction"].summary() if "construction" in p.results else [],
            "categories": [{"name": c, "count": category_counts.get(c, 0)} for c in categories],
            "unreviewed": int((p.results["construction"].table.verdict == "pending").sum())
                          if "construction" in p.results else 0,
            "stats": asdict(p.stats), "valid": p.valid, "refSize": p.reference_size,
            "chart": top[["word", "frequency"]].head(5).values.tolist(), "config": config,
            "stopwords": sorted(p.config.stopword_set),
            "collocation": {"node": collocation.node_frequency, "raw": collocation.raw_cooccurrences,
                            "shown": collocation.displayed_cooccurrences,
                            "types": collocation.collocate_types} if collocation is not None else None,
            "enabled": self.enabled, "settings": {"share": self.settings.share, "window": self.settings.window},
            "provider": self.provider, "model": self.client.model if self.client else "",
            "endpoint": self.client.base if self.client else "",
            "jsonMode": self.client.json_mode if self.client else True,
            "docs": [{k: item[k] for k in ("id","name","scope")} for item in self.store.inventory()],
            "history": p.history, "turns": p.turns, "job": message, "source": self.source,
            "tab": self.tab, "table": table, "excerpt": self._result_excerpt(table), "steps": p.steps,
            "counts": {k: len(table_of(t)) for k,t in p.results.items()},
        }
