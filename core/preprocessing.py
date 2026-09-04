"""Explicit, deterministic preprocessing configuration and token scanning."""

from __future__ import annotations

from dataclasses import dataclass
import re


HYPHEN_SPLIT = "split"
HYPHEN_PRESERVE = "preserve"

PUNCTUATION_BEHAVIOR = (
    "Punctuation delimits tokens; it is not deleted and never joins adjacent text. "
    "Periods and commas are retained only inside numeric forms such as 3.14 and 10,000."
)
APOSTROPHE_BEHAVIOR = (
    "Internal straight (') and curly (’) apostrophes stay inside alphabetic tokens."
)
TOKEN_DEFINITION = (
    "ASCII letters/alphanumeric sequences, with internal apostrophes; numeric forms "
    "may contain internal periods or commas; hyphens follow the selected hyphen rule."
)

# This is a deliberately small project-provided list. It is not imported from a
# third-party package, so its exact content is stable and auditable here.
DEFAULT_STOPWORDS = (
    "a",
    "am",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "been",
    "being",
    "but",
    "by",
    "for",
    "from",
    "he",
    "her",
    "here",
    "him",
    "his",
    "i",
    "if",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "our",
    "she",
    "that",
    "the",
    "their",
    "them",
    "there",
    "they",
    "this",
    "those",
    "to",
    "was",
    "we",
    "were",
    "with",
    "you",
    "your",
)


@dataclass(frozen=True)
class PreprocessingConfig:
    """All user-selectable preprocessing settings for one analysis run."""

    lowercase: bool = True
    include_numbers: bool = False
    hyphen_handling: str = HYPHEN_SPLIT
    stopwords_enabled: bool = False
    stopwords: tuple[str, ...] = DEFAULT_STOPWORDS

    def __post_init__(self) -> None:
        if not isinstance(self.lowercase, bool):
            raise TypeError("lowercase must be a boolean.")
        if not isinstance(self.include_numbers, bool):
            raise TypeError("include_numbers must be a boolean.")
        if not isinstance(self.stopwords_enabled, bool):
            raise TypeError("stopwords_enabled must be a boolean.")
        if self.hyphen_handling not in {HYPHEN_SPLIT, HYPHEN_PRESERVE}:
            raise ValueError(
                f"hyphen_handling must be '{HYPHEN_SPLIT}' or '{HYPHEN_PRESERVE}'."
            )
        if isinstance(self.stopwords, (str, bytes)):
            raise TypeError("stopwords must be an iterable of words, not a string.")

        normalized_stopwords: set[str] = set()
        for stopword in self.stopwords:
            if not isinstance(stopword, str):
                raise TypeError("Each stopword must be a string.")
            cleaned = stopword.strip().casefold()
            if cleaned:
                normalized_stopwords.add(cleaned)
        object.__setattr__(self, "stopwords", tuple(sorted(normalized_stopwords)))

    @property
    def stopword_set(self) -> frozenset[str]:
        """Return the canonical stopword set used for case-insensitive matching."""

        return frozenset(self.stopwords)

    def as_key(self) -> tuple[object, ...]:
        """Return a deterministic, hashable key for UI/session-state comparisons."""

        return (
            self.lowercase,
            self.include_numbers,
            self.hyphen_handling,
            self.stopwords_enabled,
            self.stopwords,
        )

    def as_records(self) -> list[dict[str, str]]:
        """Return a human-readable configuration record for export and display."""

        return [
            {"setting": "lowercase", "value": "enabled" if self.lowercase else "disabled"},
            {
                "setting": "numeric tokens",
                "value": "included" if self.include_numbers else "excluded",
            },
            {"setting": "hyphen handling", "value": self.hyphen_handling},
            {
                "setting": "stopword filtering",
                "value": "enabled" if self.stopwords_enabled else "disabled",
            },
            {"setting": "stopword list", "value": ", ".join(self.stopwords)},
            {
                "setting": "stopword filtering scope",
                "value": (
                    "Affects frequency candidate filtering and n-gram result filtering "
                    "after base windows are generated, "
                    "but does not alter the base positional token stream."
                ),
            },
            {
                "setting": "corpus statistics scope",
                "value": (
                    "Total tokens, types, and type-token ratio use the base token stream; "
                    "stopword filtering does not alter them."
                ),
            },
            {
                "setting": "positional analysis scope",
                "value": (
                    "KWIC and continuous n-grams use base token adjacency; future collocation "
                    "must use the same positional stream."
                ),
            },
            {"setting": "token definition", "value": TOKEN_DEFINITION},
            {"setting": "punctuation behavior", "value": PUNCTUATION_BEHAVIOR},
            {"setting": "apostrophe behavior", "value": APOSTROPHE_BEHAVIOR},
        ]


DEFAULT_PREPROCESSING_CONFIG = PreprocessingConfig()


@dataclass(frozen=True)
class TokenSpan:
    """A token's original surface form and character offsets."""

    text: str
    start: int
    end: int


# Numeric forms are checked first so 3.14 and 10,000 remain one candidate.
# The second alternative handles words, alphanumeric strings, and hyphenated
# strings without treating punctuation between two words as joinable text.
WORD_TOKEN_PATTERN = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")
_NUMERIC_CANDIDATE = r"\d+(?:[.,]\d+)+"
_WORD_OR_ALNUM_CANDIDATE = (
    r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*(?:-[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*)*"
)
TOKEN_CANDIDATE_PATTERN = re.compile(
    rf"(?:{_NUMERIC_CANDIDATE}|{_WORD_OR_ALNUM_CANDIDATE})"
)


def normalize_token(token: str) -> str:
    """Return the canonical comparison form used when lowercase is enabled."""

    return token.casefold()


def _split_hyphenated_span(span: TokenSpan) -> list[TokenSpan]:
    if "-" not in span.text:
        return [span]

    pieces: list[TokenSpan] = []
    offset = 0
    for piece in span.text.split("-"):
        piece_start = span.start + offset
        pieces.append(TokenSpan(piece, piece_start, piece_start + len(piece)))
        offset += len(piece) + 1
    return pieces


def token_spans(
    text: str, config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG
) -> list[TokenSpan]:
    """Extract the base corpus token stream without stopword filtering.

    Stopword filtering intentionally does not happen here. KWIC needs the
    original token stream so stopwords remain visible in its context.
    """

    if not isinstance(text, str):
        raise TypeError("Corpus text must be a string.")
    if not isinstance(config, PreprocessingConfig):
        raise TypeError("config must be a PreprocessingConfig.")

    spans: list[TokenSpan] = []
    for match in TOKEN_CANDIDATE_PATTERN.finditer(text):
        candidate = TokenSpan(match.group(0), match.start(), match.end())
        pieces = (
            _split_hyphenated_span(candidate)
            if config.hyphen_handling == HYPHEN_SPLIT
            else [candidate]
        )
        for piece in pieces:
            if not config.include_numbers and any(char.isdigit() for char in piece.text):
                continue
            spans.append(piece)
    return spans


def preprocess_tokens(
    text: str,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
    *,
    apply_stopwords: bool | None = None,
) -> list[str]:
    """Return the analysis token stream under an explicit configuration."""

    if not isinstance(config, PreprocessingConfig):
        raise TypeError("config must be a PreprocessingConfig.")

    should_filter_stopwords = (
        config.stopwords_enabled if apply_stopwords is None else apply_stopwords
    )
    tokens: list[str] = []
    for span in token_spans(text, config):
        token = normalize_token(span.text) if config.lowercase else span.text
        if should_filter_stopwords and normalize_token(token) in config.stopword_set:
            continue
        tokens.append(token)
    return tokens


def base_tokens(
    text: str,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> list[str]:
    """Return the complete ordered token stream without stopword filtering."""

    return preprocess_tokens(text, config, apply_stopwords=False)


def analysis_tokens(
    text: str,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
) -> list[str]:
    """Return tokens for analyses that explicitly honor stopword filtering."""

    return preprocess_tokens(text, config, apply_stopwords=True)
