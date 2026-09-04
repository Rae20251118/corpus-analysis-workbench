import math

import pytest

from core.collocation import (
    analyze_collocations,
    calculate_association_measures,
    expected_frequency,
    log_dice,
    mutual_information,
    t_score,
)
from core.preprocessing import HYPHEN_PRESERVE, HYPHEN_SPLIT, PreprocessingConfig


TINY_CORPUS = "red car fast car red bike car red"


def test_association_measure_functions_are_direct_and_reproducible() -> None:
    expected_fast = 3 * 1 / 8

    assert expected_frequency(3, 3, 8) == pytest.approx(9 / 8)
    assert mutual_information(3, 3, 3, 8) == pytest.approx(math.log2(8 / 3))
    assert t_score(3, 3, 3, 8) == pytest.approx((3 - 9 / 8) / math.sqrt(3))
    assert log_dice(3, 3, 3, 8) == pytest.approx(14.0)
    assert calculate_association_measures(2, 3, 1, 8) == {
        "E11": pytest.approx(expected_fast),
        "MI": pytest.approx(math.log2(16 / 3)),
        "TScore": pytest.approx((2 - expected_fast) / math.sqrt(2)),
        "LogDice": pytest.approx(14.0),
    }


def test_tiny_corpus_counts_direction_and_corpus_frequency() -> None:
    result = analyze_collocations(TINY_CORPUS, "car", left_window=1, right_window=1)
    rows = result.table.set_index("Collocate")

    assert result.corpus_size == 8
    assert result.node_frequency == 3
    assert result.raw_cooccurrences == 6
    assert result.table["Collocate"].tolist() == ["red", "fast", "bike"]
    assert rows.loc["red", ["FreqL", "FreqR", "FreqLR", "CorpusFreq"]].tolist() == [
        1,
        2,
        3,
        3,
    ]
    assert rows.loc["fast", ["FreqL", "FreqR", "FreqLR", "CorpusFreq"]].tolist() == [
        1,
        1,
        2,
        1,
    ]
    assert rows.loc["bike", ["FreqL", "FreqR", "FreqLR", "CorpusFreq"]].tolist() == [
        1,
        0,
        1,
        1,
    ]
    assert (result.table["FreqL"] + result.table["FreqR"]).equals(
        result.table["FreqLR"]
    )


def test_window_boundaries_and_asymmetric_windows_are_safe() -> None:
    from_start = analyze_collocations("node a b", "node", left_window=0, right_window=2)
    from_end = analyze_collocations("a b node", "node", left_window=2, right_window=0)

    assert from_start.table.set_index("Collocate").loc["b", "FreqR"] == 1
    assert from_end.table.set_index("Collocate").loc["a", "FreqL"] == 1


def test_absent_node_returns_empty_result_with_metadata() -> None:
    result = analyze_collocations("one two", "missing", left_window=1, right_window=1)

    assert result.node_frequency == 0
    assert result.corpus_size == 2
    assert result.table.empty


def test_zero_on_both_sides_is_rejected() -> None:
    with pytest.raises(ValueError, match="At least one"):
        analyze_collocations("one two", "one", left_window=0, right_window=0)


def test_stopwords_are_filtered_after_base_window_counting() -> None:
    config = PreprocessingConfig(
        stopwords_enabled=True,
        stopwords=("and", "very"),
    )

    within_two = analyze_collocations(
        "cat and very big dog",
        "cat",
        left_window=0,
        right_window=2,
        config=config,
    )
    within_four = analyze_collocations(
        "cat and very big dog",
        "cat",
        left_window=0,
        right_window=4,
        config=config,
    )

    # Removing ``and`` and ``very`` must not make ``big`` or ``dog`` closer.
    assert within_two.table.empty
    assert within_four.table.set_index("Collocate").loc["big", "FreqR"] == 1
    assert within_four.table.set_index("Collocate").loc["dog", "FreqR"] == 1


def test_stopword_node_can_still_be_searched() -> None:
    config = PreprocessingConfig(stopwords_enabled=True)
    result = analyze_collocations("the cat", "the", left_window=0, right_window=1, config=config)

    assert result.node_frequency == 1
    assert result.table.iloc[0]["Collocate"] == "cat"


def test_repeated_node_occurrences_can_be_collocates() -> None:
    result = analyze_collocations("car car car", "car", left_window=1, right_window=1)

    row = result.table.set_index("Collocate").loc["car"]
    assert result.node_frequency == 3
    assert row["FreqLR"] == 4
    assert row["CorpusFreq"] == 3


def test_lowercase_setting_controls_node_matching() -> None:
    lowered = analyze_collocations(
        "Car car CAR", "car", left_window=1, right_window=1
    )
    preserved = analyze_collocations(
        "Car car CAR",
        "car",
        left_window=1,
        right_window=1,
        config=PreprocessingConfig(lowercase=False),
    )

    assert lowered.node_frequency == 3
    assert lowered.table.set_index("Collocate").loc["car", "FreqLR"] == 4
    assert preserved.node_frequency == 1
    assert set(preserved.table["Collocate"]) == {"Car", "CAR"}


def test_hyphenated_node_follows_current_hyphen_setting() -> None:
    preserved = analyze_collocations(
        "AI-assisted tools AI-assisted",
        "AI-assisted",
        left_window=1,
        right_window=1,
        config=PreprocessingConfig(hyphen_handling=HYPHEN_PRESERVE),
    )

    assert preserved.node_frequency == 2
    with pytest.raises(ValueError, match="exactly one token"):
        analyze_collocations(
            "AI-assisted tools",
            "AI-assisted",
            left_window=1,
            right_window=1,
            config=PreprocessingConfig(hyphen_handling=HYPHEN_SPLIT),
        )


def test_minimum_frequency_filters_display_rows_only() -> None:
    result = analyze_collocations(
        TINY_CORPUS,
        "car",
        left_window=1,
        right_window=1,
        minimum_cooccurrence_frequency=3,
    )

    assert result.corpus_size == 8
    assert result.node_frequency == 3
    assert result.raw_cooccurrences == 6
    assert result.displayed_cooccurrences == 3
    assert result.table["Collocate"].tolist() == ["red"]
