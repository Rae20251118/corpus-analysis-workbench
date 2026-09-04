"""Core corpus-analysis modules."""

from .concordance import kwic_search
from .frequency import CorpusStats, calculate_stats, frequency_table
from .loader import CorpusValidationError, load_corpus, load_corpus_from_bytes
from .ngrams import ngram_table
from .preprocessing import (
    DEFAULT_PREPROCESSING_CONFIG,
    PreprocessingConfig,
    analysis_tokens,
    base_tokens,
)

__all__ = [
    "CorpusStats",
    "CorpusValidationError",
    "DEFAULT_PREPROCESSING_CONFIG",
    "PreprocessingConfig",
    "analysis_tokens",
    "base_tokens",
    "calculate_stats",
    "frequency_table",
    "kwic_search",
    "load_corpus",
    "load_corpus_from_bytes",
    "ngram_table",
]
