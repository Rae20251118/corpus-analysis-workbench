from pathlib import Path

import pytest

from core.loader import CorpusValidationError, load_corpus, load_corpus_from_bytes


def test_load_corpus_from_bytes_decodes_utf8_without_normalizing_text() -> None:
    content = "Café\r\nDon't stop."

    assert load_corpus_from_bytes(content.encode("utf-8"), "sample.TXT") == content


def test_load_corpus_rejects_non_txt_filename() -> None:
    with pytest.raises(CorpusValidationError):
        load_corpus_from_bytes(b"plain text", "sample.csv")


def test_load_corpus_rejects_invalid_utf8() -> None:
    with pytest.raises(CorpusValidationError):
        load_corpus_from_bytes(b"valid prefix\xff", "sample.txt")


def test_load_corpus_reads_a_local_file(tmp_path: Path) -> None:
    path = tmp_path / "tiny.txt"
    path.write_bytes("One two".encode("utf-8"))

    assert load_corpus(path) == "One two"
