"""Target vs reference keyword ranking using the full 2x2 likelihood ratio."""

from collections import Counter
from math import log
import pandas as pd

from .preprocessing import base_tokens, PreprocessingConfig


def likelihood(a, b, n, m):
    """G² for token vs all remaining tokens, across two independent groups."""
    total = n + m
    score = 0.0
    for size, count in ((n, a), (m, b)):
        for observed, pooled in ((count, a+b), (size-count, total-a-b)):
            if observed:
                score += observed * log(observed * total / (size * pooled))
    return max(0.0, 2 * score)


def keyword_table(target: str, reference: str, config: PreprocessingConfig, minimum=1):
    left, right = (Counter(base_tokens(t, config)) for t in (target, reference))
    n, m = sum(left.values()), sum(right.values())
    if not n or not m:
        raise ValueError("reference")
    if type(minimum) is not int or minimum < 1:
        raise ValueError("minimum")
    rows = []
    for word, a in left.items():
        if a < minimum or (config.stopwords_enabled and word.casefold() in config.stopword_set):
            continue
        b = right[word]
        if a * m > b * n:
            rows.append((word, a, b, a * 1e6 / n, b * 1e6 / m, likelihood(a, b, n, m)))
    rows.sort(key=lambda r: (-r[5], -r[1], r[0]))
    return pd.DataFrame(rows, columns=["word", "target", "reference", "target_pmw", "ref_pmw", "G2"])
