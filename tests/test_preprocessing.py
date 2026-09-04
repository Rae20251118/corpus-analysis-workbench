import pandas as pd

from core.concordance import kwic_search
from core.frequency import calculate_stats, frequency_table
from core.ngrams import ngram_table
from core.preprocessing import HYPHEN_PRESERVE, HYPHEN_SPLIT, PreprocessingConfig
from core.preprocessing import analysis_tokens
from core.tokenizer import tokenize


def _frequency_map(table):
    return dict(zip(table["word"], table["frequency"]))


def test_lowercase_setting_controls_surface_forms() -> None:
    text = "Dog dog DOG"

    lowered = frequency_table(text, config=PreprocessingConfig(lowercase=True))
    preserved = frequency_table(text, config=PreprocessingConfig(lowercase=False))

    assert _frequency_map(lowered) == {"dog": 3}
    assert _frequency_map(preserved) == {"Dog": 1, "DOG": 1, "dog": 1}


def test_apostrophes_are_preserved_inside_english_tokens() -> None:
    assert tokenize("don't I'm student's") == ["don't", "i'm", "student's"]


def test_punctuation_delimits_without_joining_words() -> None:
    assert tokenize("word,word") == ["word", "word"]


def test_numeric_setting_handles_numeric_and_alphanumeric_forms() -> None:
    text = "2026 3.14 10,000 COVID-19 word2vec"

    excluded = tokenize(text, PreprocessingConfig(include_numbers=False))
    included = tokenize(text, PreprocessingConfig(include_numbers=True))

    assert excluded == ["covid"]
    assert included == ["2026", "3.14", "10,000", "covid", "19", "word2vec"]


def test_hyphen_setting_splits_or_preserves_compounds() -> None:
    text = "AI-assisted state-of-the-art well-known"

    split = tokenize(text, PreprocessingConfig(hyphen_handling=HYPHEN_SPLIT))
    preserved = tokenize(text, PreprocessingConfig(hyphen_handling=HYPHEN_PRESERVE))

    assert split == ["ai", "assisted", "state", "of", "the", "art", "well", "known"]
    assert preserved == ["ai-assisted", "state-of-the-art", "well-known"]


def test_stopword_filtering_is_explicit_and_does_not_change_kwic_context() -> None:
    text = "The cat and the dog"
    config = PreprocessingConfig(stopwords_enabled=True)

    assert tokenize(text, config) == ["the", "cat", "and", "the", "dog"]
    assert analysis_tokens(text, config) == ["cat", "dog"]
    assert _frequency_map(frequency_table(text, config=config)) == {"cat": 1, "dog": 1}

    kwic = kwic_search(text, "cat", window=1, config=config)
    assert kwic.iloc[0]["left_context"] == "the"
    assert kwic.iloc[0]["right_context"] == "and"


def test_ngrams_filter_results_without_compressing_base_stream() -> None:
    config = PreprocessingConfig(stopwords_enabled=True)
    table = ngram_table("cat and dog", 2, config)

    assert len(table) == 0
    assert "cat dog" not in table["n-gram"].tolist()


def test_corpus_statistics_use_base_stream_regardless_of_stopwords() -> None:
    text = "The cat and the dog"

    without_filter = calculate_stats(text, PreprocessingConfig(stopwords_enabled=False))
    with_filter = calculate_stats(text, PreprocessingConfig(stopwords_enabled=True))

    assert with_filter == without_filter
    assert with_filter.total_tokens == 5
    assert with_filter.unique_word_types == 4


def test_frequency_filtering_changes_only_the_analysis_candidates() -> None:
    text = "The cat and the dog"

    without_filter = _frequency_map(
        frequency_table(text, config=PreprocessingConfig(stopwords_enabled=False))
    )
    with_filter = _frequency_map(
        frequency_table(text, config=PreprocessingConfig(stopwords_enabled=True))
    )

    assert without_filter == {"the": 2, "cat": 1, "and": 1, "dog": 1}
    assert with_filter == {"cat": 1, "dog": 1}


def test_contiguous_bigrams_use_base_adjacency() -> None:
    text = "cat and dog"

    table = ngram_table(text, 2, PreprocessingConfig(stopwords_enabled=False))

    assert dict(zip(table["n-gram"], table["frequency"])) == {
        "cat and": 1,
        "and dog": 1,
    }


def test_kwic_is_identical_with_stopword_filtering_on_or_off() -> None:
    text = "The cat and the dog"
    without_filter = kwic_search(
        text, "cat", window=1, config=PreprocessingConfig(stopwords_enabled=False)
    )
    with_filter = kwic_search(
        text, "cat", window=1, config=PreprocessingConfig(stopwords_enabled=True)
    )

    pd.testing.assert_frame_equal(without_filter, with_filter)
    assert with_filter.iloc[0]["left_context"] == "the"
    assert with_filter.iloc[0]["right_context"] == "and"
