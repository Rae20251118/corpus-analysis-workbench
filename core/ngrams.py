"""Deterministic contiguous unigram, bigram, and trigram analysis."""

from __future__ import annotations

from collections import Counter

import pandas as pd

from .preprocessing import (
    DEFAULT_PREPROCESSING_CONFIG,
    PreprocessingConfig,
    base_tokens,
    normalize_token,
)


NGRAM_COLUMNS = ["n", "n-gram", "frequency"]


def ngram_table(
    text: str,
    n: int,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> pd.DataFrame:
    """Count base-stream n-grams, optionally filtering complete results."""

    if not isinstance(n, int) or isinstance(n, bool) or n not in {1, 2, 3}:
        raise ValueError("n must be 1, 2, or 3.")

    # Generate windows from the complete positional stream first. Filtering a
    # stopword before this step would create adjacency that is absent in text.
    counts: Counter[str] = Counter()
    for document in text.split("\f"):
        tokens = base_tokens(document, config)
        for index in range(len(tokens) - n + 1):
            window = tokens[index : index + n]
            if config.stopwords_enabled and any(
                normalize_token(token) in config.stopword_set for token in window
            ):
                continue
            counts[" ".join(window)] += 1
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    rows = [
        {"n": n, "n-gram": ngram, "frequency": frequency}
        for ngram, frequency in ordered
    ]
    return pd.DataFrame(rows, columns=NGRAM_COLUMNS)


def empty_ngram_table() -> pd.DataFrame:
    """Return an empty n-gram table with the stable export/display schema."""

    return pd.DataFrame(columns=NGRAM_COLUMNS)
