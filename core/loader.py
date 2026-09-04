"""Corpus loading and validation."""

from __future__ import annotations

from pathlib import Path


class CorpusValidationError(ValueError):
    """Raised when an uploaded corpus does not meet the MVP file contract."""


def _validate_filename(filename: str) -> None:
    if not filename or not str(filename).lower().endswith(".txt"):
        raise CorpusValidationError("Please provide an English corpus as a .txt file.")


def load_corpus_from_bytes(content: bytes, filename: str) -> str:
    """Validate and decode a corpus without changing its decoded contents.

    UTF-8 decoding is strict. The returned string keeps the source line endings,
    whitespace, punctuation, and other decoded characters intact.
    """

    _validate_filename(filename)
    if not isinstance(content, (bytes, bytearray)):
        raise TypeError("Corpus content must be bytes.")

    try:
        return bytes(content).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CorpusValidationError(
            "The uploaded file is not valid UTF-8 and could not be analyzed."
        ) from exc


def load_corpus(path: str | Path) -> str:
    """Read and validate a local UTF-8 .txt corpus."""

    corpus_path = Path(path)
    return load_corpus_from_bytes(corpus_path.read_bytes(), corpus_path.name)
