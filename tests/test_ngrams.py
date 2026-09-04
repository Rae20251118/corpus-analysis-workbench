from core.ngrams import ngram_table


def test_bigram_counts_are_overlapping_and_deterministic() -> None:
    table = ngram_table("I like cats I like dogs", 2)

    assert list(table.columns) == ["n", "n-gram", "frequency"]
    assert dict(zip(table["n-gram"], table["frequency"])) == {
        "i like": 2,
        "cats i": 1,
        "like cats": 1,
        "like dogs": 1,
    }
    assert table.iloc[0]["n-gram"] == "i like"
    assert table.iloc[0]["frequency"] == 2


def test_unigram_and_trigram_are_supported() -> None:
    text = "one two three four"

    assert len(ngram_table(text, 1)) == 4
    assert ngram_table(text, 3)["n-gram"].tolist() == [
        "one two three",
        "two three four",
    ]
