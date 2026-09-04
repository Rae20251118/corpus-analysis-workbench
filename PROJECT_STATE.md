# Project state

Release target: `v0.1.0-alpha`

## Product goal

Build a local-first application for reproducible corpus-linguistics analysis. The product should make common corpus workflows easier while keeping corpus data and calculations on the user's machine.

## Current scope

The current incremental milestone supports:

- Uploading one UTF-8 English `.txt` corpus.
- Strict file validation and decoding.
- A configurable and reproducible preprocessing layer with separate raw, base-token, and analysis-filtering concepts.
- Total characters plus base-stream total tokens, unique word types, and type-token ratio.
- Deterministic word-frequency tables with optional analysis filtering.
- Deterministic unigram, bigram, and trigram tables generated from base-stream adjacency.
- Exact single-token KWIC concordance search with a configurable token window.
- Deterministic single-token collocation analysis with asymmetric `Lx/Ry` windows and MI, T-score, and LogDice measures.
- Excel export of results plus the preprocessing and collocation configuration used for the run.

## Architecture

- `app.py` contains the Streamlit interface, controls, result tabs, and session-state handling.
- `core/loader.py` validates `.txt` files and decodes UTF-8 input.
- `core/preprocessing.py` owns `PreprocessingConfig`, the deterministic token scanner, numeric and hyphen rules, stopword list, base token stream, and analysis filtering helpers.
- `core/tokenizer.py` preserves the original tokenizer entry points as a thin compatibility wrapper around `core/preprocessing.py`; tokenization returns the complete base stream.
- `core/frequency.py` calculates corpus statistics from the base stream and frequency tables from optionally filtered candidates.
- `core/ngrams.py` calculates ordinary overlapping contiguous n-grams from the base stream, then filters result rows containing stopwords when requested.
- `core/concordance.py` performs KWIC searches on the base positional token stream without stopword filtering.
- `core/collocation.py` performs exact single-token window counting and calculates the explicit E11, MI, T-score, and LogDice formulas from base-stream counts.
- `export/excel.py` converts pandas result tables and audit metadata into `Statistics`, `Frequencies`, `KWIC`, `Preprocessing`, `Ngrams`, `Collocations`, and `CollocationSettings` worksheets.
- `tests/` covers loading, preprocessing, statistics, frequencies, KWIC, n-grams, collocation counting and measures, and workbook structure; `sample_data/` contains a tiny verification corpus.

The boundaries leave room for future `keywords`, `dispersion`, `comparison`, `visualization`, and `interpretation` modules without putting those features into the current analysis modules or UI.

## Completed features

- Preserved the previous MVP upload, statistics, frequency, KWIC, and Excel workflows.
- Added explicit lowercase, numeric-token, hyphen, and stopword settings.
- Added a small auditable built-in English stopword list, visible in the UI and export.
- Separated raw text, the complete ordered base token stream, and analysis-only filtering.
- Kept stopword filtering out of corpus statistics and KWIC context construction.
- Generated n-grams from base adjacency before filtering result rows, preventing artificial bigrams.
- Added deterministic unigram, bigram, and trigram analysis.
- Added a `Preprocessing` worksheet recording configuration and fixed preprocessing assumptions.
- Added an `Ngrams` worksheet for the selected n-gram result.
- Added focused, hand-checkable tests for all new preprocessing and n-gram behavior.
- Added single-token collocation analysis with explicit asymmetric windows (`Lx/Ry`), directional counts, candidate-only stopword filtering, deterministic sorting, and three documented association measures.
- Added `Collocations` and `CollocationSettings` worksheets, including query settings, corpus counts, formulas, and measure-version metadata.
- Added hand-checkable collocation tests using `red car fast car red bike car red`, including edge positions, repeated nodes, and preprocessing interactions.
- Prepared the local repository for the first public alpha review with a version file and repository-level ignore rules; no remote or credentials were added.

## Default compatibility

The default configuration remains aligned with the previous MVP: lowercase enabled, numeric tokens excluded, hyphenated words split, and stopword filtering disabled. Corpus statistics always use the base token stream. KWIC continues to show stopwords in context even when frequency or n-gram result filtering is enabled.

## Next milestone

Run the first external/manual AntConc benchmark on the tiny collocation corpus using the same node, lowercase setting, and `Lx/Ry` window, then record any definition differences before adding another analysis family.

AntConc benchmark: pending external/manual validation.
