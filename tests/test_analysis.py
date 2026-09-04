import math

import pandas as pd
import pytest

from core.concordance import KWIC_COLUMNS, kwic_search
from core.frequency import calculate_stats, frequency_table, frequency_table_from_tokens
from core.tokenizer import tokenize


SAMPLE_TEXT = "The quick brown fox jumps over the lazy dog.\nThe fox is quick, and the dog is lazy."


def test_tokenizer_is_explicit_and_deterministic() -> None:
    assert tokenize("Don't re-enter 42 times.") == ["don't", "re", "enter", "times"]


def test_calculate_stats_matches_manual_expectations() -> None:
    stats = calculate_stats(SAMPLE_TEXT)

    assert stats.total_characters == len(SAMPLE_TEXT)
    assert stats.total_tokens == 18
    assert stats.unique_word_types == 10
    assert math.isclose(stats.type_token_ratio, 10 / 18)


def test_empty_corpus_has_zero_ratio() -> None:
    stats = calculate_stats("")

    assert stats.total_characters == 0
    assert stats.total_tokens == 0
    assert stats.unique_word_types == 0
    assert stats.type_token_ratio == 0.0


def test_frequency_table_sorts_by_frequency_then_word() -> None:
    table = frequency_table(SAMPLE_TEXT)

    assert list(table.columns) == [
        "rank",
        "word",
        "frequency",
        "relative_frequency",
    ]
    assert table.iloc[0][["word", "frequency"]].tolist() == ["the", 4]
    assert table.iloc[1][["word", "frequency"]].tolist() == ["dog", 2]
    assert table.iloc[2][["word", "frequency"]].tolist() == ["fox", 2]
    assert table.iloc[3][["word", "frequency"]].tolist() == ["is", 2]
    assert table.iloc[4][["word", "frequency"]].tolist() == ["lazy", 2]
    assert table.iloc[5][["word", "frequency"]].tolist() == ["quick", 2]


def test_frequency_table_limit_and_empty_input() -> None:
    assert len(frequency_table_from_tokens([], limit=10)) == 0
    assert len(frequency_table(SAMPLE_TEXT, limit=3)) == 3
    with pytest.raises(ValueError):
        frequency_table(SAMPLE_TEXT, limit=-1)


def test_kwic_returns_exact_case_insensitive_token_matches() -> None:
    table = kwic_search(SAMPLE_TEXT, "FOX", window=2)

    assert list(table.columns) == KWIC_COLUMNS
    assert len(table) == 2
    assert table.iloc[0]["left_context"] == "quick brown"
    assert table.iloc[0]["keyword"] == "fox"
    assert table.iloc[0]["right_context"] == "jumps over"
    assert table.iloc[1]["left_context"] == "dog the"
    assert table.iloc[1]["right_context"] == "is quick"


def test_kwic_does_not_match_a_substring_and_validates_query() -> None:
    assert kwic_search("cat scatter", "cat", window=0).shape[0] == 1
    assert kwic_search("cat scatter", "cat", window=0).iloc[0]["keyword"] == "cat"

    with pytest.raises(ValueError):
        kwic_search(SAMPLE_TEXT, "quick fox")

    with pytest.raises(ValueError):
        kwic_search(SAMPLE_TEXT, "quick!", window=2)


def test_kwic_supports_zero_context_window() -> None:
    table = kwic_search("One word, one.", "one", window=0)

    assert table["left_context"].tolist() == ["", ""]
    assert table["right_context"].tolist() == ["", ""]
