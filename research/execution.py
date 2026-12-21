"""Session-bound LangChain tools. Corpus strings and file paths are never tool arguments."""

from langchain.tools import tool
from langsmith import tracing_context

from core.collocation import analyze_collocations
from core.concordance import kwic_search
from core.frequency import frequency_table
from core.keywords import keyword_table
from core.constructions import search
from core.reporting import summarize
from core.study_results import statistics as compute_statistics, plot_data
from core.programs import Program, measurements
from core.ngrams import ngram_table
from core.preprocessing import PreprocessingConfig, base_tokens

from .assistant import Reply
from .markers import MarkerStudy, Markers

TOOL_IDS = ("frequency", "kwic", "keywords", "ngrams", "collocations", "construction", "report", "metric", "markers","statistics","plot")


def registry(text: str, config: PreprocessingConfig, reference: str = "", sections=None, available=None):
    @tool
    def frequency():
        """Count words under the selected preprocessing settings."""
        return frequency_table(text, config=config)

    @tool
    def kwic(query: str, window: int):
        """Find one exact token and its left and right context."""
        return kwic_search(text, query, window, config=config)

    @tool
    def keywords(minimum: int):
        """Rank overrepresented words using the reference corpus and G squared."""
        return keyword_table(text, reference, config, minimum)

    @tool
    def ngrams(n: int):
        """Count overlapping contiguous n-grams without compressing stopword positions."""
        return ngram_table(text, n, config)

    @tool
    def collocations(query: str, left: int, right: int, minimum: int, sort: str):
        """Measure collocations in an asymmetric window."""
        return analyze_collocations(
            text, query, left_window=left, right_window=right,
            minimum_cooccurrence_frequency=minimum, sort_by=sort, config=config,
        )

    @tool
    def construction(pattern: str, description: str, alternatives: list[str] | None = None,
                     categories: list[str] | None = None, program: dict | None = None):
        """Find candidate spans from a checked word and part-of-speech pattern."""
        return search(sections or [("target", 0, text)], pattern, config, alternatives or (),
                      Program.model_validate(program) if program else None)

    @tool
    def metric(name: str, description: str, program: dict, unit: str = "file"):
        """Calculate a checked, user-requested numeric measure separately for each document."""
        return measurements(sections or [("target", 0, text)], config, name, Program.model_validate(program), unit)

    @tool
    def report(source: str, description: str, filters: list[dict], group_by: list[str],
               order: str, descending: bool, limit: int | None):
        """Filter, aggregate and rank a previous result, without executing user code."""
        if not available or source not in available:
            raise ValueError("stale")
        return summarize(available[source], filters, group_by, order, descending, limit)

    @tool
    def markers(description: str, layers: list[dict]):
        """Prepare sentences locally. Review requires a separate consent event."""
        plan = Markers(description=description, layers=layers)
        existing = (available or {}).get("markers")
        if (existing and not existing.plan.layers and not existing.marks
                and existing.plan.description == description and plan.layers):
            from copy import copy
            result = copy(existing)
            result.plan = plan
            result.marks = {}
            result.table = existing.table.copy()
            return result
        return MarkerStudy(sections or [("target", 0, text)], plan)

    @tool
    def statistics(measure: str, term: str, description: str):
        """Summarize document measures or compare one word across corpora."""
        return compute_statistics(sections or [("target",0,text)],text,reference,config,measure,term)

    @tool
    def plot(source: str, kind: str, limit: int, description: str):
        """Build an exportable series from an existing result."""
        if not available or source not in available:
            raise ValueError("stale")
        return plot_data(available[source],source,limit)

    return {fn.name: fn for fn in (frequency, kwic, keywords, ngrams, collocations, construction, report, metric, markers, statistics, plot)}


def invoke_steps(reply, corpus, config, *, confirmed, reference="", enabled=TOOL_IDS, sections=None, previous=None):
    if confirmed is not True or not reply.executable or not corpus.strip():
        raise ValueError("需要有效语料、完整计划和用户确认。")
    available = dict(previous or {})
    tools = registry(corpus, config, reference, sections, available)
    if not all(s.tool in enabled and s.tool in tools for s in reply.steps):
        raise ValueError("disabled")
    with tracing_context(enabled=False):
        outputs = []
        for step in reply.steps:
            if (step.tool in ("report","plot") and step.source not in enabled or
                    getattr(step, "program", None) and "metric" not in enabled):
                raise ValueError("disabled")
            args = step.model_dump(exclude={"tool"})
            # `description` is an optional display-only field; the simple tools
            # below do not accept it as an argument.
            if step.tool in ("frequency", "kwic", "keywords", "ngrams", "collocations"):
                args.pop("description", None)
            result = tools[step.tool].invoke(args)
            outputs.append(result)
            available[step.tool] = result
        return outputs


def table_of(result):
    return result.table if hasattr(result, "table") else result


def execute(reply: Reply, corpus: str, config: PreprocessingConfig, *, confirmed: bool, **kwargs):
    return [table_of(r) for r in invoke_steps(reply, corpus, config, confirmed=confirmed, **kwargs)]


def validate(reply, results, text, config):
    tokens = base_tokens(text, config)
    if (not tokens and any(s.tool not in ("markers","plot") for s in reply.steps)) or len(results) != len(reply.steps):
        return False
    for step, result in zip(reply.steps, results):
        table = table_of(result)
        if table.isnull().any().any():
            return False
        if step.tool == "markers":
            if table.empty or not table.sid.is_unique or not table.sentence.str.strip().all():
                return False
        elif step.tool == "frequency":
            count = sum(not config.stopwords_enabled or w.casefold() not in config.stopword_set
                        for w in tokens)
            if int(table.frequency.sum()) != count:
                return False
        elif step.tool == "construction":
            if sum(result.sizes.values()) != len(tokens) or not table.hit.is_unique:
                return False
            if any(row.match not in row.sentence for row in table.itertuples()):
                return False
        elif step.tool == "metric":
            if int(table.tokens.sum()) != len(tokens) or not table.document.is_unique:
                return False
        elif step.tool == "kwic":
            if list(table.token_position) != [i+1 for i, w in enumerate(tokens)
                                               if w.casefold() == step.query.casefold()]:
                return False
        elif step.tool == "collocations":
            if not (table.FreqL + table.FreqR == table.FreqLR).all():
                return False
        elif step.tool == "keywords":
            if not ((table.target_pmw > table.ref_pmw) & (table.G2 >= 0)).all():
                return False
        elif step.tool == "ngrams":
            expected = sum(max(len(base_tokens(s, config))-step.n+1, 0) for s in text.split("\f"))
            total = int(table.frequency.sum())
            if total > expected or (not config.stopwords_enabled and total != expected):
                return False
    return True
