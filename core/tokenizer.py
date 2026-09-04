"""Compatibility entry points for deterministic tokenization."""

from __future__ import annotations

from .preprocessing import (
    DEFAULT_PREPROCESSING_CONFIG,
    TOKEN_CANDIDATE_PATTERN,
    WORD_TOKEN_PATTERN,
    PreprocessingConfig,
    TokenSpan,
    normalize_token,
    base_tokens,
    token_spans as preprocessing_token_spans,
)


# Kept as a compatibility alias for code that imported TOKEN_PATTERN from the
# original MVP. New code should use PreprocessingConfig and token_spans().
TOKEN_PATTERN = WORD_TOKEN_PATTERN


def token_spans(
    text: str, config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG
) -> list[TokenSpan]:
    """Return the base token stream; stopwords are never removed here."""

    return preprocessing_token_spans(text, config)


def tokenize(
    text: str, config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG
) -> list[str]:
    """Return the complete ordered token stream without stopword filtering."""

    return base_tokens(text, config)


__all__ = [
    "DEFAULT_PREPROCESSING_CONFIG",
    "PreprocessingConfig",
    "TOKEN_PATTERN",
    "TOKEN_CANDIDATE_PATTERN",
    "TokenSpan",
    "base_tokens",
    "normalize_token",
    "token_spans",
    "tokenize",
]
