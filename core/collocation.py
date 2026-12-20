"""Deterministic single-token collocation analysis.

Collocation windows are calculated over the complete positional token stream
produced by :mod:`core.preprocessing`.  Stopword filtering, when enabled,
only removes candidate rows after those windows have been counted.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import math

import pandas as pd

from .preprocessing import (
    DEFAULT_PREPROCESSING_CONFIG,
    PreprocessingConfig,
    normalize_token,
    token_spans,
)


COLLOCATION_COLUMNS = [
    "Collocate",
    "FreqLR",
    "FreqL",
    "FreqR",
    "CorpusFreq",
    "MI",
    "TScore",
    "LogDice",
]

SORT_OPTIONS = ("LogDice", "MI", "TScore", "FreqLR", "FreqL", "FreqR")
WINDOW_MIN = 0
WINDOW_MAX = 10
ASSOCIATION_MEASURE_VERSION = "MI, T-score, and LogDice v1"


@dataclass(frozen=True)
class CollocationAnalysis:
    """Results and metadata for one collocation query."""

    table: pd.DataFrame
    node: str
    node_frequency: int
    corpus_size: int
    left_window: int
    right_window: int
    minimum_cooccurrence_frequency: int
    sort_by: str
    raw_cooccurrences: int

    @property
    def collocate_types(self) -> int:
        """Number of candidate types remaining in the displayed table."""

        return int(len(self.table))

    @property
    def displayed_cooccurrences(self) -> int:
        """Sum of FreqLR for rows remaining after display filters."""

        if self.table.empty:
            return 0
        return int(self.table["FreqLR"].sum())


def empty_collocation_table() -> pd.DataFrame:
    """Return an empty table with the stable collocation export schema."""

    return pd.DataFrame(columns=COLLOCATION_COLUMNS)


def _positive_number(value: float, name: str) -> float:
    if value <= 0:
        raise ValueError(f"{name} must be greater than 0.")
    return float(value)


def expected_frequency(r1: float, c1: float, n: float) -> float:
    """Calculate E11 = (R1 * C1) / N."""

    if n <= 0:
        raise ValueError("N must be greater than 0.")
    if r1 < 0 or c1 < 0:
        raise ValueError("R1 and C1 cannot be negative.")
    return (float(r1) * float(c1)) / float(n)


def mutual_information(o11: float, r1: float, c1: float, n: float) -> float:
    """Calculate base-2 MI = log2(O11 / E11)."""

    observed = _positive_number(o11, "O11")
    expected = _positive_number(expected_frequency(r1, c1, n), "E11")
    return math.log2(observed / expected)


def t_score(o11: float, r1: float, c1: float, n: float) -> float:
    """Calculate T-score = (O11 - E11) / sqrt(O11)."""

    observed = _positive_number(o11, "O11")
    expected = expected_frequency(r1, c1, n)
    return (observed - expected) / math.sqrt(observed)


def log_dice(o11: float, r1: float, c1: float, n: float) -> float:
    """Calculate LogDice = 14 + log2((2 * O11) / (R1 + C1))."""

    observed = _positive_number(o11, "O11")
    denominator = _positive_number(float(r1) + float(c1), "R1 + C1")
    # ``n`` is part of the public measure signature for consistency with the
    # other measures, but LogDice itself does not use corpus size.
    if n <= 0:
        raise ValueError("N must be greater than 0.")
    return 14.0 + math.log2((2.0 * observed) / denominator)


def calculate_association_measures(
    o11: float,
    r1: float,
    c1: float,
    n: float,
) -> dict[str, float]:
    """Return the reproducible association measures used by this MVP."""

    e11 = expected_frequency(r1, c1, n)
    return {
        "E11": e11,
        "MI": mutual_information(o11, r1, c1, n),
        "TScore": t_score(o11, r1, c1, n),
        "LogDice": log_dice(o11, r1, c1, n),
    }


def _validate_window(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer from {WINDOW_MIN} to {WINDOW_MAX}.")
    if not WINDOW_MIN <= value <= WINDOW_MAX:
        raise ValueError(f"{name} must be from {WINDOW_MIN} to {WINDOW_MAX}.")
    return value


def _validate_minimum_frequency(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("Minimum co-occurrence frequency must be an integer of at least 1.")
    return value


def _canonical_sort_by(sort_by: str) -> str:
    aliases = {"T-score": "TScore", "T score": "TScore"}
    canonical = aliases.get(sort_by, sort_by)
    if canonical not in SORT_OPTIONS:
        options = ", ".join(SORT_OPTIONS)
        raise ValueError(f"sort_by must be one of: {options}.")
    return canonical


def _token_value(token_text: str, config: PreprocessingConfig) -> str:
    return normalize_token(token_text) if config.lowercase else token_text


def _validated_node(node: str, config: PreprocessingConfig) -> str:
    if not isinstance(node, str) or not node.strip():
        raise ValueError("Enter one exact token as the collocation node.")

    cleaned = node.strip()
    spans = token_spans(cleaned, config)
    covers_query = len(spans) == 1 and spans[0].start == 0 and spans[0].end == len(cleaned)
    if not covers_query:
        count = len(spans)
        raise ValueError(
            "Collocation currently supports exactly one token node; "
            f"the query is parsed as {count} token(s) under the current preprocessing settings."
        )
    return _token_value(spans[0].text, config)


def _sort_table(table: pd.DataFrame, sort_by: str) -> pd.DataFrame:
    if table.empty:
        return table

    sort_columns: list[str] = []
    for column in (sort_by, "FreqLR", "Collocate"):
        if column not in sort_columns:
            sort_columns.append(column)
    ascending = [column == "Collocate" for column in sort_columns]
    return table.sort_values(
        by=sort_columns,
        ascending=ascending,
        kind="mergesort",
        ignore_index=True,
    )


def analyze_collocations(
    text: str,
    node: str,
    left_window: int = 5,
    right_window: int = 5,
    minimum_cooccurrence_frequency: int = 1,
    sort_by: str = "LogDice",
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> CollocationAnalysis:
    """Analyze exact-token collocates in an asymmetric positional window.

    The base token stream is built once and is never compressed.  For each
    occurrence of the node, every token in the left and right ranges is
    counted once.  Repeated collocate occurrences therefore count repeatedly,
    while the central node position is excluded naturally by the ranges.
    """

    left_window = _validate_window(left_window, "Left window")
    right_window = _validate_window(right_window, "Right window")
    if left_window == 0 and right_window == 0:
        raise ValueError("At least one of the left or right windows must be greater than 0.")
    minimum_cooccurrence_frequency = _validate_minimum_frequency(
        minimum_cooccurrence_frequency
    )
    sort_by = _canonical_sort_by(sort_by)

    node_key = _validated_node(node, config)
    spans = token_spans(text, config)
    tokens = [_token_value(span.text, config) for span in spans]
    corpus_size = len(tokens)
    corpus_frequencies = Counter(tokens)
    node_positions = [index for index, token in enumerate(tokens) if token == node_key]
    node_frequency = len(node_positions)

    directional_counts: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0])
    for node_position in node_positions:
        left_start = max(0, node_position - left_window)
        for position in range(left_start, node_position):
            if "\f" in text[spans[position].end:spans[node_position].start]:
                continue
            directional_counts[tokens[position]][0] += 1

        right_end = min(corpus_size, node_position + right_window + 1)
        for position in range(node_position + 1, right_end):
            if "\f" in text[spans[node_position].end:spans[position].start]:
                break
            directional_counts[tokens[position]][1] += 1

    raw_cooccurrences = sum(sum(counts) for counts in directional_counts.values())
    stopword_set = config.stopword_set
    rows: list[dict[str, object]] = []
    for collocate, (freq_left, freq_right) in directional_counts.items():
        if config.stopwords_enabled and normalize_token(collocate) in stopword_set:
            continue

        freq_lr = freq_left + freq_right
        if freq_lr < minimum_cooccurrence_frequency:
            continue

        corpus_frequency = corpus_frequencies[collocate]
        measures = calculate_association_measures(
            freq_lr,
            node_frequency,
            corpus_frequency,
            corpus_size,
        )
        rows.append(
            {
                "Collocate": collocate,
                "FreqLR": freq_lr,
                "FreqL": freq_left,
                "FreqR": freq_right,
                "CorpusFreq": corpus_frequency,
                "MI": measures["MI"],
                "TScore": measures["TScore"],
                "LogDice": measures["LogDice"],
            }
        )

    table = _sort_table(pd.DataFrame(rows, columns=COLLOCATION_COLUMNS), sort_by)
    return CollocationAnalysis(
        table=table,
        node=node_key,
        node_frequency=node_frequency,
        corpus_size=corpus_size,
        left_window=left_window,
        right_window=right_window,
        minimum_cooccurrence_frequency=minimum_cooccurrence_frequency,
        sort_by=sort_by,
        raw_cooccurrences=int(raw_cooccurrences),
    )


def collocation_table(
    text: str,
    node: str,
    left_window: int = 5,
    right_window: int = 5,
    minimum_cooccurrence_frequency: int = 1,
    sort_by: str = "LogDice",
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> pd.DataFrame:
    """Convenience wrapper returning only the collocation table."""

    return analyze_collocations(
        text=text,
        node=node,
        left_window=left_window,
        right_window=right_window,
        minimum_cooccurrence_frequency=minimum_cooccurrence_frequency,
        sort_by=sort_by,
        config=config,
    ).table


def collocation_settings_table(
    analysis: CollocationAnalysis | None,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> pd.DataFrame:
    """Build the auditable worksheet for one collocation run or no run."""

    status = "completed" if analysis is not None else "not_run"
    values: list[tuple[str, object]] = [
        ("Status", status),
        ("Node", analysis.node if analysis is not None else ""),
        ("NodeFrequency", analysis.node_frequency if analysis is not None else ""),
        ("CorpusSizeN", analysis.corpus_size if analysis is not None else ""),
        ("LeftWindow", analysis.left_window if analysis is not None else ""),
        ("RightWindow", analysis.right_window if analysis is not None else ""),
        (
            "MinimumCooccurrenceFrequency",
            analysis.minimum_cooccurrence_frequency if analysis is not None else "",
        ),
        ("SortBy", analysis.sort_by if analysis is not None else ""),
        (
            "RawWindowCooccurrences",
            analysis.raw_cooccurrences if analysis is not None else "",
        ),
        (
            "DisplayedCooccurrences",
            analysis.displayed_cooccurrences if analysis is not None else "",
        ),
        ("Lowercase", "enabled" if config.lowercase else "disabled"),
        ("IncludeNumbers", "included" if config.include_numbers else "excluded"),
        ("HyphenHandling", config.hyphen_handling),
        (
            "StopwordFiltering",
            "enabled" if config.stopwords_enabled else "disabled",
        ),
        ("AssociationMeasuresVersion", ASSOCIATION_MEASURE_VERSION),
        ("WindowDefinition", "Lx/Ry counts up to x tokens left and y tokens right"),
        (
            "CountingUnit",
            "Each actual collocate token occurrence in a node window counts once",
        ),
        (
            "StopwordBehavior",
            "Stopwords are removed only from candidate rows after base-window counting",
        ),
        ("Formula_E11", "(R1 * C1) / N"),
        ("Formula_MI", "log2(O11 / E11), base 2"),
        ("Formula_TScore", "(O11 - E11) / sqrt(O11)"),
        ("Formula_LogDice", "14 + log2((2 * O11) / (R1 + C1))"),
    ]
    return pd.DataFrame(values, columns=["Setting", "Value"])


__all__ = [
    "ASSOCIATION_MEASURE_VERSION",
    "COLLOCATION_COLUMNS",
    "CollocationAnalysis",
    "SORT_OPTIONS",
    "WINDOW_MAX",
    "analyze_collocations",
    "calculate_association_measures",
    "collocation_settings_table",
    "collocation_table",
    "empty_collocation_table",
    "expected_frequency",
    "log_dice",
    "mutual_information",
    "t_score",
]
