"""Simple token-based KWIC concordance search."""

from __future__ import annotations

import pandas as pd

from .preprocessing import (
    DEFAULT_PREPROCESSING_CONFIG,
    PreprocessingConfig,
    normalize_token,
    token_spans,
)


KWIC_COLUMNS = [
    "match_index",
    "token_position",
    "left_context",
    "keyword",
    "right_context",
]


def empty_kwic_result() -> pd.DataFrame:
    """Return an empty KWIC table with the stable export/display schema."""

    return pd.DataFrame(columns=KWIC_COLUMNS)


def kwic_search(
    text: str,
    query: str,
    window: int = 5,
    *,
    case_sensitive: bool = False,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> pd.DataFrame:
    """Find exact token matches and return token-window KWIC rows.

    The MVP accepts one token under the selected tokenization configuration.
    Stopword filtering is never applied to the KWIC stream. Context is made
    from neighboring corpus tokens, so punctuation and original spacing are
    omitted from the context columns.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Enter one keyword to search.")
    if not isinstance(window, int) or isinstance(window, bool) or window < 0:
        raise ValueError("The context window must be a non-negative integer.")

    cleaned_query = query.strip()
    query_spans = token_spans(cleaned_query, config)
    if (
        len(query_spans) != 1
        or query_spans[0].start != 0
        or query_spans[0].end != len(cleaned_query)
    ):
        raise ValueError(
            "The keyword must be one token under the current preprocessing settings."
        )

    query_token = query_spans[0].text
    comparable_query = (
        query_token if case_sensitive else normalize_token(query_token)
    )
    spans = token_spans(text, config)
    rows: list[dict[str, object]] = []

    for index, span in enumerate(spans):
        display_token = normalize_token(span.text) if config.lowercase else span.text
        comparable_token = span.text if case_sensitive else normalize_token(span.text)
        if comparable_token != comparable_query:
            continue

        left_start = max(0, index - window)
        right_end = min(len(spans), index + window + 1)
        while left_start < index and "\f" in text[spans[left_start].end:span.start]:
            left_start += 1
        while right_end > index+1 and "\f" in text[span.end:spans[right_end-1].start]:
            right_end -= 1
        rows.append(
            {
                "match_index": len(rows) + 1,
                "token_position": index + 1,
                "left_context": " ".join(
                    normalize_token(item.text) if config.lowercase else item.text
                    for item in spans[left_start:index]
                ),
                "keyword": display_token,
                "right_context": " ".join(
                    normalize_token(item.text) if config.lowercase else item.text
                    for item in spans[index + 1 : right_end]
                ),
            }
        )

    return pd.DataFrame(rows, columns=KWIC_COLUMNS)
