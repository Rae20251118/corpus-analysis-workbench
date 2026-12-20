"""Deterministic operations over existing analyses. No generated code or expressions."""
import pandas as pd

from .collocation import COLLOCATION_COLUMNS
from .concordance import KWIC_COLUMNS
from .constructions import RESULT_COLUMNS
from .frequency import FREQUENCY_COLUMNS
from .ngrams import NGRAM_COLUMNS


FIELDS = {
    "frequency": FREQUENCY_COLUMNS,
    "kwic": KWIC_COLUMNS,
    "construction": RESULT_COLUMNS,
    "ngrams": NGRAM_COLUMNS,
    "keywords": ["word", "target", "reference", "target_pmw", "ref_pmw", "G2"],
    "collocations": COLLOCATION_COLUMNS,
    "metric": ["document", "tokens", "measure", "value"],
}
TEXT = {"word", "keyword", "left_context", "right_context", "match", "sentence", "rule",
        "document", "page", "verdict", "reason", "first", "last", "n-gram", "Collocate", "category", "measure"}


def summarize(data, filters, group_by, order, descending, limit):
    frame = data.table if hasattr(data, "table") else data
    if "value" in frame and (order == "value" or "value" in group_by or any(c["field"]=="value" for c in filters)):
        # A file with no defined value cannot be ranked or compared as a zero.
        frame = frame[frame.value != "—"]
    for condition in filters:
        name, op, value = (condition[k] for k in ("field", "op", "value"))
        series = frame[name]
        if name in TEXT:
            series, value = series.astype(str).str.casefold(), str(value).casefold()
        if op in ("contains", "excludes"):
            mask = series.str.contains(value, regex=False, na=False)
            frame = frame[mask if op == "contains" else ~mask]
        elif op in ("starts", "ends"):
            frame = frame[(series.str.startswith if op == "starts" else series.str.endswith)(value)]
        else:
            frame = frame[getattr(series, op)(value)]
    if group_by:
        grouped = frame.groupby(group_by, dropna=False, sort=False)
        counts = grouped.size().rename("rows").to_frame()
        if "frequency" in frame and "frequency" not in group_by:
            counts["frequency"] = grouped.frequency.sum()
        frame = counts.reset_index()
        if "document" in group_by and hasattr(data, "sizes"):
            frame["pmw"] = frame.rows * 1e6 / frame.document.map(data.sizes)
    if order or group_by:
        frame = frame.sort_values(order or "rows", ascending=not descending, kind="stable")
    return frame.head(limit).copy() if limit else frame.copy()
