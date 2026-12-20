"""Conversation routing for numeric summaries, figures and paper-guided reruns."""
import re
from .assistant import Reply, Statistics, Plot, Frequency, Ngrams, Report, advise
from .models import AssistantError
from .guidance import recommended


CHART = r"画图|作图|绘图|制图|图表|画成|画个|可视化|柱状图|条形图|点图|折线图|饼图|直方图|\b(?:chart|plot|graph|visuali[sz]e)\b"
STATS = r"描述统计|描述性统计|统计分析|标准差|中位数|显著(?:性|差异)|差异.{0,6}显著|统计检验|比较.{0,16}(?:的频率|词频差异)|\b(?:statistics|significan\w*|standard deviation|median)\b"
PAPER = r"复现|复刻|照(?:着)?.{0,14}论文.{0,16}(?:分析|方法|做)|按.{0,12}论文.{0,10}(?:研究设计|方法)|\b(?:replicate|reproduce|replication)\b"


def route(q):
    if re.search(r"什么是|如何|为什么|怎么做|what is|how (?:do|to)",q,re.I):
        return ""
    for kind, pattern in (("paper",PAPER),("statistics",STATS+r"|回归分析|方差分析|t\s*检验|卡方检验|相关系数|比较.{0,10}两组|各篇文本长度|每篇词数|compare.{0,25}frequenc"),("plot",CHART)):
        if re.search(pattern,q,re.I):
            return kind
    return ""


def continue_study(prior, question, tab, proceed):
    kind = route(question)
    old = prior.brief.get("kind") if prior else None
    if old and prior.inquiry and (not kind or kind==old or question in prior.inquiry.get("choices",[])):
        answer = question
        if old!="paper" and prior.inquiry["choices"] and (recommended(question) or proceed):
            answer = prior.inquiry["choices"][0]
        return {**prior.brief,"decisions":(prior.brief["decisions"]+[
            {"question":prior.inquiry["question"],"answer":answer}])[-5:]}
    if old and prior.status in ("waiting","complete") and re.search(
            r"^(改成|换成|只看|改为|只要|再加|instead|change|top )",question,re.I):
        return {**prior.brief,"decisions":(prior.brief["decisions"]+[{"question":"","answer":question}])[-5:]}
    if tab=="plot" and re.search(r"^(只看|改成|换成|改为|top )",question,re.I):
        kind="plot"
    if kind:
        return dict(kind=kind,goal=question,decisions=[],source=tab)
    return {}


def paper_docs(store):
    docs = store.inventory()
    return [m for m in docs if m["scope"]=="personal"] or docs


def selected(store, query):
    docs = paper_docs(store)
    matches = [m for m in docs if m["name"].casefold() in query.casefold()]
    if len(matches)==1:
        return matches[0]
    if len(docs)==1 and not re.search(r"\.(?:pdf|docx?|txt|md)\b",query,re.I):
        return docs[0]
    return None


def plan(work, q, evidence):
    p, en = work.project, work.lang=="en"
    brief = p.job.brief
    kind = brief["kind"]
    def t(zh,english):
        return english if en else zh
    def ask(question, choices=(), why=""):
        return Reply(advice=[],steps=[],unsupported=[],questions=[question],choices=list(choices),rationale=why)
    def run(steps, remaining=None):
        return Reply(advice=[],steps=steps,questions=[],unsupported=[],remaining=remaining or [])
    paper = kind=="paper"
    if paper:
        if not selected(work.store,q):
            names = [m["name"] for m in paper_docs(work.store)]
            return ask(t("你希望我参考哪篇论文？可以选文件或告诉我完整文件名。","Which paper should I follow? Choose a file or type its full name.")
                       if names else t("请先把参考论文添加到知识库，再用自己的语料复现。","Add a reference paper to the knowledge base first."),
                       [s for s in names if len(s)<=100][:3],t("论文提供方法，研究材料提供待分析的数据。","The paper supplies the method. Your corpus supplies the data."))
        if not evidence:
            return ask(t("没定位到方法段。请在知识库补充包含研究步骤的章节。","No method passage found. Add the relevant section to the library."))
    source = brief["source"]
    prior = p.steps.get("plot",{})
    if source=="plot":
        source=prior.get("source","frequency")
    text = "\n".join(x.text for x in evidence) if paper else q
    def has(pattern):
        return re.search(pattern,text,re.I)
    use_plot = bool(re.search(CHART,q,re.I)) or kind=="plot"
    steps, remaining = [], []
    if paper and work.client and work.settings.share:
        try:
            r = advise(q,evidence,work.client,language=work.lang,context=work._context(),
                       has_reference=bool(p.reference_size),enabled=work.enabled,require_action=True)
            if r.questions and not r.unsupported:
                r.questions=r.questions[:1]
                return r
            if r.executable and r.advice:
                r.remaining=(r.remaining+[t("已按方法片段拟定迁移方案。原始样本、预处理与论文数值仍需核对。",
                    "Adapted from the excerpts. Original sampling, preprocessing and reported values still require verification.")])[:4]
                return r
        except AssistantError:
            pass
    if not paper and has(r"饼图|折线图|直方图|pie chart|line chart|histogram") and not re.search(r"改用条形图|use bars",q,re.I):
        return ask(t("当前能直接生成条形图或点图，要改用条形图吗？","I can draw bars or dots. Use bars instead?"),
                   [t("改用条形图","Use bars")])
    if not paper and has(r"回归|方差分析|相关系数|t\s*检验|卡方|regression|anova|chi.square|correlation|t.test"):
        if not has(r"先做描述统计|start with descriptive"):
            return ask(t("这项检验还不能直接运行。先按文件做描述统计吗？","That test is unavailable. Start with file summaries?"),
                       [t("先做描述统计","Start with descriptive statistics")])
        remaining.append(t("尚未执行原定的推断检验。","Requested inferential test not run."))
    measure = None
    term = ""
    if not paper and has(r"两组|目标.{0,6}参照|显著|对比组|比较.{0,20}频率|two (groups|corpora)|significan|compare.{0,25}frequenc"):
        word = re.search(r"""["'“‘「]([a-zA-Z][a-zA-Z'’-]*)["'”’」]""",q)
        if not word:
            word = re.search(r"(?:比较|检验|单词|词语|word |compare )\s*([a-zA-Z][a-zA-Z'’-]*)",q,re.I)
        if not word:
            word = re.search(r"(?:^|\n)\s*([a-zA-Z][a-zA-Z'’-]*)\s*(?:$|在|的)",q)
        if not word or not re.fullmatch(r"[A-Za-z]+(?:['’-][A-Za-z]+)*",word[1]):
            return ask(t("想比较哪个英文词？直接回复一个词就可以。","Which English word should I compare?"),
                       why=t("我会计算两组的原始次数和每百万词频率，并检查样本是否适合检验。","I’ll compare counts and rates, then check whether a test is appropriate."))
        measure,term="compare",word[1]
    elif has(r"词长|word length"):
        measure="word_length"
    elif has(r"\bttr\b|类符形符|词汇多样性|type.token|lexical diversity"):
        measure="ttr"
    elif has(r"篇幅|各篇词数|文本长度|文档长度|每篇词数|document length|file length|word counts? per"):
        measure="length"
    names = {"length":t("每篇词数","Document length"),"word_length":t("每篇平均词长","Mean word length per file"),
             "ttr":t("每篇不同词形占比（TTR）","Type-token ratio per file"),
             "compare":t(f"比较 {term} 在目标和参照语料中的频率",f"Compare {term} across target and reference")}
    if measure:
        steps.append(Statistics(measure=measure,term=term,description=names[measure]))
        source="statistics"
    if has(r"词频表|高频词|word frequencies|frequency list|word frequency|词频") and not measure:
        steps.append(Frequency(tool="frequency"))
        source="frequency"
    if has(r"二元组|连续两词|bigrams?|2-grams?|三元组|trigrams?|3-grams?"):
        steps.append(Ngrams(tool="ngrams",n=3 if has(r"三元组|trigrams?|3-grams?") else 2))
        source="ngrams"
    if paper:
        if not steps:
            return ask(t("未找到本机可直接执行的步骤。可连接模型并允许共享论文片段，或补充更详细的方法章节。",
                         "No directly executable step found. Connect a model and allow excerpt sharing, or supply a more detailed method."))
        remaining.append(t("仅复用片段中识别出的指标，采用当前项目的预处理。未复核原论文的抽样、其他检验和数值。",
                           "Only identified measures are reused under current preprocessing. Sampling, other tests and original results are unverified."))
    unclear_plot = kind=="plot" and not p.selected_run and not brief["decisions"] and not has(r"标注|类别分布|当前|这张|annotation|current")
    if not steps and not paper and (kind=="statistics" or unclear_plot) and work.client:
        try:
            r = advise(q,[],work.client,language=work.lang,context=work._context(),
                       has_reference=bool(p.reference_size),enabled=work.enabled,
                       task_only=True,require_action=True)
            if r.questions and not r.unsupported and len(brief["decisions"])<2 and not any(
                    d["question"]==r.questions[0] for d in brief["decisions"]):
                r.questions,r.steps=r.questions[:1],[]
                return r
            if r.executable and r.steps and all(isinstance(s,(Statistics,Plot,Frequency,Ngrams)) for s in r.steps):
                if kind=="plot" and isinstance(r.steps[-1],Plot) or (
                        kind=="statistics" and any(isinstance(s,Statistics) for s in r.steps)
                        and (not use_plot or isinstance(r.steps[-1],Plot))):
                    return r
        except AssistantError:
            pass
    if not steps and unclear_plot:
        return ask(t("你想用图展示什么？","What should the chart show?"),
                   [t("高频词","Word frequencies"),t("每篇词数","Document length"),t("每篇平均词长","Mean word length per file")])
    if not steps and kind=="statistics":
        return ask(t("你希望从材料里看出什么？","What would you like to compare?"),
            [t("比较各篇文本长度","Compare document lengths"),t("看每篇平均词长","Mean word length per file"),
             t("比较两组中的一个词","Compare one word across two groups")],
            t("先看篇幅可以发现特别长或特别短的材料。","Document lengths help spot unusually long or short files."))
    if use_plot:
        if has(r"标注结果|标注分布|类别分布|annotation results"):
            source="markers"
        if source=="kwic" or (not steps and source not in p.results):
            return ask(t("这张表没有可直接绘制的数据。想先统计什么？","What should I count first?"),
                       [t("高频词","Word frequencies"),t("每篇词数","Document length")])
        if source=="markers" and (not p.results.get("markers") or not p.results["markers"].breakdown()):
            return ask(t("还没有标记结果。要先标注，还是换一组数据？","No annotation counts yet. What else should I plot?"))
        sizes = re.findall(r"(?:前|top\s*)\s*(\d+)",q,re.I)
        limit = int(sizes[-1]) if sizes else prior.get("limit",10) if brief["source"]=="plot" else 10
        if not 1<=limit<=30:
            return ask(t("一张图最多展示 30 项。先看前几项？","Up to 30 items fit. How many should I show?"),[t("前10项","Top 10"),t("前30项","Top 30")])
        styles = re.findall(r"点图|dot plot|条形图|柱状图|bars?|bar chart",q,re.I)
        dot = styles[-1].lower() in ("点图","dot plot") if styles else brief["source"]=="plot" and prior.get("kind")=="dot"
        steps.append(Plot(source=source,limit=limit,kind="dot" if dot else "bar",
                          description=t("生成点图" if dot else "生成条形图","Draw a dot plot" if dot else "Draw a bar chart")))
    return run(steps,remaining)
