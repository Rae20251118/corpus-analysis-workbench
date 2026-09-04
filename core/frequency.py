"""Corpus statistics and word-frequency analysis."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable

import pandas as pd

from .preprocessing import (
    DEFAULT_PREPROCESSING_CONFIG,
    PreprocessingConfig,
    base_tokens,
    normalize_token,
)


FREQUENCY_COLUMNS = ["rank", "word", "frequency", "relative_frequency"]


@dataclass(frozen=True)
class CorpusStats:
    """Basic reproducible statistics for one corpus."""

    total_characters: int
    total_tokens: int
    unique_word_types: int
    type_token_ratio: float


def calculate_stats(
    text: str, config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG
) -> CorpusStats:
    """Calculate statistics for the configured base token stream."""

    # Corpus size is defined by the complete base stream. Stopword filtering
    # is an analysis choice and must not redefine these corpus statistics.
    tokens = base_tokens(text, config)
    total_tokens = len(tokens)
    unique_word_types = len(set(tokens))
    type_token_ratio = (
        unique_word_types / total_tokens if total_tokens else 0.0
    )

    return CorpusStats(
        total_characters=len(text),
        total_tokens=total_tokens,
        unique_word_types=unique_word_types,
        type_token_ratio=type_token_ratio,
    )


def frequency_table_from_tokens(
    tokens: Iterable[str],
    limit: int | None = None,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> pd.DataFrame:
    """Build a deterministic frequency table from an iterable of tokens."""

    if limit is not None and (not isinstance(limit, int) or limit < 0):
        raise ValueError("limit must be a non-negative integer or None.")

    normalized_tokens: list[str] = []
    for token in tokens:
        normalized = normalize_token(token) if config.lowercase else token
        if config.stopwords_enabled and normalize_token(normalized) in config.stopword_set:
            continue
        normalized_tokens.append(normalized)
    counts = Counter(normalized_tokens)
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    if limit is not None:
        ordered = ordered[:limit]

    total_tokens = len(normalized_tokens)
    rows = [
        {
            "rank": rank,
            "word": word,
            "frequency": count,
            "relative_frequency": count / total_tokens if total_tokens else 0.0,
        }
        for rank, (word, count) in enumerate(ordered, start=1)
    ]
    return pd.DataFrame(rows, columns=FREQUENCY_COLUMNS)


def frequency_table(
    text: str,
    limit: int | None = None,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> pd.DataFrame:
    """Build a deterministic frequency table directly from corpus text."""

    return frequency_table_from_tokens(
        base_tokens(text, config),
        limit=limit,
        config=config,
    )
