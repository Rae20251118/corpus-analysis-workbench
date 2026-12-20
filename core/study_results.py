"""Compute data behind conversational statistics and charts. No model-generated values."""
from collections import defaultdict
from dataclasses import dataclass
from math import erfc, sqrt
from statistics import mean, median, stdev

import pandas as pd

from .keywords import likelihood
from .preprocessing import base_tokens


@dataclass
class StudyResult:
    table: pd.DataFrame
    summary: dict


def statistics(sections, text, reference, config, measure, term=""):
    def tokens(raw):
        return base_tokens(raw, config)
    if measure == "compare":
        left, right = tokens(text), tokens(reference)
        n, m = len(left), len(right)
        key = term.lower() if config.lowercase else term
        if not n or not m or tokens(term) != [key]:
            raise ValueError("reference")
        a, b = left.count(key), right.count(key)
        data = pd.DataFrame([["target",n,a,a*1e6/n],["reference",m,b,b*1e6/m]],
                            columns=["group","tokens","hits","pmw"])
        score = likelihood(a,b,n,m)
        expected = min(n,m)*min(a+b,n+m-a-b)/(n+m)
        summary = dict(term=term, difference=(a/n-b/m)*1e6, G2=score, min_expected=expected)
        if expected >= 5:
            summary["p_value"] = erfc(sqrt(score/2))
        return StudyResult(data, summary)
    files = defaultdict(list)
    for name, _, raw in sections:
        files[name].extend(tokens(raw))
    rows = []
    for name, words in files.items():
        n = len(words)
        if not n:
            continue
        values = {"length":n, "word_length":sum(map(len,words))/n, "ttr":len(set(words))/n}
        rows.append([name,n,values[measure]])
    if not rows:
        raise ValueError("noTokens")
    values = [r[-1] for r in rows]
    summary = dict(documents=len(rows), mean=mean(values), median=median(values),
                   minimum=min(values), maximum=max(values), excluded=len(files)-len(rows))
    if len(values)>1:
        summary["sd"] = stdev(values)
    return StudyResult(pd.DataFrame(rows, columns=["document","tokens","value"]),summary)


def plot_data(result, source, limit):
    """Freeze the full set of plotted points for reproducible export and task switching."""
    if source=="markers":
        points = [(f"{x['layer']} · {x['label']} · {x['status']}", x["markers"])
                  for x in result.breakdown()]
        unit = "markers"
    elif source=="construction":
        points = [(r["document"],r["candidates"]) for r in result.summary()[1:]]
        unit = "candidates"
    else:
        df = getattr(result, "table", result)
        unit = next((c for c in ["rows","frequency","pmw","value","G2","FreqLR"] if c in df),None)
        if not unit:
            raise ValueError("chartSource")
        labels = [c for c in df if c not in {unit,"tokens","rank","relative_frequency","n","measure"}]
        if source!="report":
            labels = labels[:1]
        points = [(" · ".join(str(row[c]) for c in labels) or str(i+1),float(row[unit]))
                  for i,row in enumerate(df.head(limit).to_dict("records")) if isinstance(row[unit],(float,int))]
    if source in ("markers","construction"):
        points.sort(key=lambda r:-r[1])
    return StudyResult(pd.DataFrame(points[:limit],columns=["item","value"]),dict(unit=unit))
