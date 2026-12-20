# Project state

Release target: `v0.1.0-alpha`

## Bilingual research workbench

CorpusPilot now combines corpus analysis and a research assistant in one view.
Configuration covers a fixed linguistics role, optional per-session model connections,
local document collections and nine LangChain tools. The assistant can run local
plans automatically or pause for confirmation. Model review and sharing a result
excerpt require separate approval. Successful analyses feed the same tables and workbook
as direct actions. OpenAlex metadata is available for reading suggestions only.
See [setup and evidence handling](docs/research-assistant.md).

## Product goal

Build a local-first application for reproducible corpus-linguistics analysis. The product should make common corpus workflows easier while keeping corpus data and calculations on the user's machine.

## Current scope

The current incremental milestone supports:

- Tested JS programs for custom candidate extraction and numeric measures in a resource-limited QuickJS process. One repair is allowed with synthetic examples and a fixed diagnostic.
- Topic-guided retrieval of bilingual method notes and linked, page-level ACL research passages for both planning and advice.

- Importing groups of files, including PDFs, scans, Word documents and images.
- Chinese and English sentence annotation, checked spans, model-assisted codebooks, batch review and selective export. Word statistics use English tokens.
- Task-based result navigation keeps up to 30 successful runs per project for the current materials and preprocessing settings.
- Bounded recovery for failed plans, with a local fallback and the original question retained.
- Reversible text cleanup and OCR with source tracking.
- Model-proposed construction searches and explicitly approved example review.
- A configurable and reproducible preprocessing layer with separate raw, base-token, and analysis-filtering concepts.
- Total characters plus base-stream total tokens, unique word types, and type-token ratio.
- Deterministic word-frequency tables with optional analysis filtering.
- Deterministic unigram, bigram, and trigram tables generated from base-stream adjacency.
- Exact single-token KWIC concordance search with a configurable token window.
- Deterministic single-token collocation analysis with asymmetric `Lx/Ry` windows and MI, T-score, and LogDice measures.
- Excel export of results plus the preprocessing and collocation configuration used for the run.

## Architecture

- `app.py` mounts the Streamlit component in `research/ui.py`. The bilingual view and controller are in `research/workbench.js`, `research/workbench.css` and `research/workbench.py`.
- `research/documents.py` indexes local documents. `research/assistant.py` fixes the expert instructions. `research/execution.py` and `research/workflow.py` control tools and confirmation.
- `core/keywords.py` ranks overrepresented target words by G².
- `research/materials.py` reads raw files and stores extracted and cleaned text in session memory. `core/loader.py` retains the original strict TXT API.
- `core/constructions.py` interprets bounded patterns. `research/patterns.py` supports offline plans and model review. `research/fieldwork.py` indexes additional research papers.
- `core/preprocessing.py` owns `PreprocessingConfig`, the deterministic token scanner, numeric and hyphen rules, stopword list, base token stream, and analysis filtering helpers.
- `core/tokenizer.py` preserves the original tokenizer entry points as a thin compatibility wrapper around `core/preprocessing.py`; tokenization returns the complete base stream.
- `core/frequency.py` calculates corpus statistics from the base stream and frequency tables from optionally filtered candidates.
- `core/ngrams.py` calculates ordinary overlapping contiguous n-grams from the base stream, then filters result rows containing stopwords when requested.
- `core/concordance.py` performs KWIC searches on the base positional token stream without stopword filtering.
- `core/collocation.py` performs exact single-token window counting and calculates the explicit E11, MI, T-score, and LogDice formulas from base-stream counts.
- `export/excel.py` converts pandas result tables and audit metadata into `Statistics`, `Frequencies`, `KWIC`, `Preprocessing`, `Ngrams`, `Collocations`, `CollocationSettings`, and optional `ResearchSettings` and `Keywords` worksheets.
- `tests/` covers loading, preprocessing, statistics, frequencies, KWIC, n-grams, collocation counting and measures, and workbook structure; `sample_data/` contains a tiny verification corpus.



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

New projects use the original defaults. The example starts with stopword filtering enabled. New project settings are lowercase enabled, numeric tokens excluded, hyphenated words split, and stopword filtering disabled. Corpus statistics always use the base token stream. KWIC continues to show stopwords in context even when frequency or n-gram result filtering is enabled.

## Next milestone

Run the first external/manual AntConc benchmark on the tiny collocation corpus using the same node, lowercase setting, and `Lx/Ry` window, then record any definition differences before adding another analysis family.

AntConc benchmark: pending external/manual validation.
