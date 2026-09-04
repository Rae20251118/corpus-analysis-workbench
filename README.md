# Corpus Tool

`v0.1.0-alpha`

> A local-first, reproducible corpus analysis workbench for linguistic research.

## Overview

Corpus Tool is a small Python/Streamlit application for inspecting an English text corpus on a local machine. It keeps corpus loading, preprocessing, analysis, and export explicit so that a researcher can understand which token stream produced each result and reproduce it later.

The current release is intentionally an alpha repository: it focuses on a reliable single-corpus workflow rather than a large platform or a complete corpus-linguistics suite.

## Current Features

- UTF-8 `.txt` corpus loading with strict decoding and validation.
- Configurable, documented preprocessing.
- Corpus statistics: total characters, total tokens, unique word types, and type-token ratio.
- Deterministic word-frequency analysis.
- Exact-token KWIC concordance search.
- Overlapping unigram, bigram, and trigram analysis.
- Single-token collocation analysis with asymmetric positional windows.
- Directional collocation counts: `FreqL`, `FreqR`, and `FreqLR`.
- MI, T-score, and LogDice association measures.
- `.xlsx` export using pandas and openpyxl.
- Preprocessing and collocation reproducibility metadata in exported workbooks.
- Automated tests for loading, preprocessing, analysis, and workbook structure.

## Installation

Use Python 3.10 or newer. From a clean checkout:

```bash
# Replace these placeholders with the URL and directory name of your repository.
git clone REPOSITORY_URL
cd REPOSITORY_DIRECTORY
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS/Linux
source .venv/bin/activate
```

Install the project dependencies:

```bash
python -m pip install -r requirements.txt
```

The repository does not require a database, cloud service, account, API key, or external corpus service.

## Run

From the project directory, with the virtual environment active:

```bash
streamlit run app.py
```

Upload one English UTF-8 `.txt` file, select the preprocessing settings in the sidebar, and use the tabs for frequencies, n-grams, KWIC, collocations, and Excel export.

## Tests

Run the complete test suite with:

```bash
pytest -q
```

The repository-preparation check reported:

```text
38 passed
```

That number describes the current test suite at this release point; future changes may add or reorganize tests.

## Methodology

### Text and token layers

The application keeps three concepts separate:

1. **Raw text** is the strictly UTF-8-decoded content of the uploaded file. It is not silently normalized, repaired, or rewritten.
2. **Base token stream** is the complete ordered token sequence produced by the explicit preprocessing configuration. It is the source for corpus statistics, KWIC positions, n-gram adjacency, collocation windows, and corpus frequencies.
3. **Analysis filtering** is an optional later filter for frequency candidates, n-gram result rows, and collocation candidate rows. It must not mutate raw text or compress the base positional stream.

### Preprocessing contract

The default configuration is:

| Setting | Default | Exact behavior |
| --- | --- | --- |
| Lowercase | Enabled | Token forms are case-folded before comparison and display. `Dog`, `dog`, and `DOG` become `dog`. |
| Numeric tokens | Excluded | A candidate containing an ASCII digit is omitted after hyphen handling. |
| Hyphen handling | Split | ASCII hyphen-minus separates components. `well-known` becomes `well`, `known`. |
| Stopword filtering | Disabled | No stopword candidate is removed unless the user explicitly enables it. |

Internal straight (`'`) and curly (`’`) apostrophes are part of a token when they occur between token characters. Consequently, `don't`, `I'm`, and `student's` each remain one token. There is no separate apostrophe-removal setting.

Punctuation is a token boundary, not text that is deleted before scanning. Therefore `word,word` becomes two `word` tokens and never becomes `wordword`. Periods and commas can remain inside a numeric candidate when they occur between digit groups, so `3.14` and `10,000` are each one numeric candidate. Other punctuation delimits tokens without joining the text on either side.

The numeric rule is deliberately simple: after hyphen handling, any candidate containing an ASCII digit is numeric. With numbers excluded, `2026`, `3.14`, `10,000`, and `word2vec` are omitted. With numbers included, they are retained. Under the default split-hyphen mode, `COVID-19` becomes `COVID` and `19`; with numbers excluded, only `COVID` remains. With preserve-hyphen and numbers included, `COVID-19` remains one token.

The scanner is English-oriented and recognizes ASCII letter/alphanumeric sequences with internal apostrophes. Only the ASCII hyphen-minus has the special hyphen behavior; other dash characters are punctuation boundaries.

### Stopwords and positional integrity

Stopword filtering is disabled by default. The built-in list is a small project-defined English list, not imported from a third-party package:

```text
a, am, an, and, are, as, at, be, been, being, but, by, for, from,
he, her, here, him, his, i, if, in, is, it, me, my, of, on, or, our,
she, that, the, their, them, there, they, this, those, to, was, we,
were, with, you, your
```

When enabled:

- frequency analysis hides stopword candidates;
- n-gram analysis removes result rows containing a stopword after base windows are generated;
- collocation analysis removes stopword candidate rows after positional windows are counted;
- corpus statistics and KWIC remain based on the complete base stream.

Stopwords therefore never create artificial adjacency. For `cat and dog`, the base bigrams are `cat and` and `and dog`, never `cat dog`. The same positional rule applies to KWIC context and collocation distance.

### Corpus statistics and frequency

Total characters is Python `len()` of the decoded raw text, including whitespace and punctuation. Total tokens and unique word types use the base token stream. Type-token ratio is:

```text
unique_word_types / total_tokens
```

and is `0.0` for an empty base stream. Frequency rows are counted from base tokens and may then be filtered for stopwords. They are sorted deterministically by descending frequency and ascending word.

### N-grams

The `N-grams` tab supports `n = 1`, `n = 2`, and `n = 3`:

- an n-gram is `n` adjacent tokens from the complete base stream;
- the window advances one token at a time, so occurrences overlap;
- the displayed value joins tokens with one space;
- results are sorted by descending frequency and ascending n-gram text;
- stopword filtering, when enabled, removes result rows containing stopwords after windows are generated.

No phrase detection, skip-grams, POS-based patterns, or association measures are used for n-grams.

### Collocation analysis

Collocation currently supports one exact token as the node. The query must parse as exactly one token under the active preprocessing settings. A stopword can still be searched as a node. For example, `well-known` is rejected as a node in split mode because it parses as two tokens, but it is valid in preserve mode.

A window is written as `Lx/Ry`. For each node occurrence, the application inspects up to `x` neighboring base-stream tokens to the left and `y` neighboring base-stream tokens to the right. The UI allows `0–10` on each side and defaults to `L5/R5`; `L0/R0` is rejected.

Each actual collocate token occurrence counts once for that node window. Repeated occurrences count repeatedly. The central node position is not counted as its own window item, but the same token at another position can be a collocate. `FreqL` and `FreqR` are counted separately, and `FreqLR = FreqL + FreqR`.

For every candidate row:

- `N` is the length of the complete base token stream;
- `R1` is the node frequency in that stream;
- `C1` is the candidate frequency in that stream;
- `O11` is the row's `FreqLR`.

The supported association measures are:

```text
E11     = (R1 * C1) / N
MI      = log2(O11 / E11)
T-score = (O11 - E11) / sqrt(O11)
LogDice = 14 + log2((2 * O11) / (R1 + C1))
```

`log2` is base 2, and the exported table uses the column name `TScore`. The application calculates and sorts these descriptive measures; it does not apply a significance threshold. The default sort is descending LogDice, with deterministic secondary sorting by descending `FreqLR` and ascending `Collocate`. The minimum co-occurrence frequency control filters displayed rows by `FreqLR` only after all base windows and counts have been computed.

## Reproducibility

Every analysis call receives an explicit `PreprocessingConfig`. The Streamlit page shows the current lowercase, numeric, hyphen, and stopword settings, and the source code documents the fixed punctuation, apostrophe, token, and stopword rules.

An exported workbook contains:

- `Statistics`
- `Frequencies`
- `KWIC`
- `Preprocessing`
- `Ngrams`
- `Collocations`
- `CollocationSettings`

`Preprocessing` records the full preprocessing configuration and assumptions. `CollocationSettings` records the node, `N`, `R1`, windows, minimum frequency, sort order, preprocessing choices, counting unit, and association-measure formulas/version. If collocation has not been run, the workbook still contains an empty `Collocations` sheet and records `Status = not_run`.

## Known Limitations

- The current workflow accepts a single `.txt` corpus at a time.
- The tokenizer is English-oriented and based on simple ASCII letter/alphanumeric rules.
- Collocation supports only a single-token node, not phrase nodes.
- There is no sentence-boundary model or sentence segmentation.
- Positional windows may cross sentence, punctuation, and line boundaries.
- POS tagging is not implemented.
- Lemmatization is not implemented.
- Multi-document or multi-file corpus support is not implemented yet.
- The built-in stopword list is small and custom stopword file upload is not yet implemented.
- Statistical phrase detection, skip-grams, additional association measures, and significance testing are outside this release.

## Validation Status

> AntConc benchmark: pending external/manual validation.

The project does not claim full compatibility with AntConc. The first planned comparison is a small manual benchmark using the same corpus, node, preprocessing settings, and `Lx/Ry` window.

## Roadmap

- AntConc benchmark
- Multi-file corpus support
- Keyword analysis
- Custom stopwords
- Richer concordance search

No roadmap item has a promised release date.

## Project Structure

```text
corpus-tool/
├── app.py
├── core/
│   ├── collocation.py
│   ├── concordance.py
│   ├── frequency.py
│   ├── loader.py
│   ├── ngrams.py
│   ├── preprocessing.py
│   └── tokenizer.py
├── export/
│   └── excel.py
├── sample_data/
├── tests/
├── AGENTS.md
├── PROJECT_STATE.md
├── README.md
├── VERSION
└── requirements.txt
```
