# CorpusPilot

`v0.1.0-alpha` · CorpusPilot research assistant preview

[![tests](https://github.com/RaeLin2121/CorpusPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/RaeLin2121/CorpusPilot/actions)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![python: 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

> A local-first, reproducible corpus analysis workbench for linguistic research.

**在线 Demo**：[corpuspilot.streamlit.app](https://corpuspilot.streamlit.app/)（部署方法见 [docs/deployment.md](docs/deployment.md)）
**中文使用说明**：[docs/research-assistant.md](docs/research-assistant.md)　·　**模型评测报告**：[MODEL_EVALUATION_REPORT.md](MODEL_EVALUATION_REPORT.md)

## Overview

CorpusPilot is a Python/Streamlit application for local English corpus analysis and sentence annotation of Chinese and English text. It keeps corpus loading, preprocessing, analysis, and export explicit so that a researcher can reproduce each result.

A project holds one target and an optional reference corpus. The dashboard, corpus controls and research assistant share the same project and analysis results.

![CorpusPilot workbench](docs/workbench.png)

## Current Features

- Batch import of PDF, Word (.docx and common unencrypted .doc), images, scans, text and Markdown.
- Local OCR and reversible layout cleanup with a side-by-side preview.
- Natural-language construction plans, file-level counts, highlighted examples and optional review.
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
- Local bilingual retrieval over editorial notes, with optional PDF passages, BGE-M3 and Chroma.
- Optional, session-only user-provided Chat Completions connections for source-linked advice and constrained analysis plans.
- Related OpenAlex records appear alongside literature requests. Metadata never enters the model evidence.
- Bilingual interface, a fixed linguistics role, eleven LangChain tools, and per-project conversational context.
- Conversational document statistics, two-corpus word rates, downloadable bar and dot charts, and confirmation-gated reuse of selected paper methods.
- Bounded replanning, local recovery, and explicit next steps when the requested analysis cannot be verified.
- Sentence annotation with independent coding layers, checked spans, automatic batches and counts separated by review status. Optional method drafts include examples and exclusion criteria.
- Switch between the 30 most recent successful research runs on the current materials.
- Describe an annotation goal in chat. The assistant can ask about one ambiguity at a time, propose a method with examples, and apply it to the corpus after consent.
- Clickable result words, full-text navigation, selective Excel export and grouped reports.
- PDF, DOCX, Markdown and plain text knowledge imports with local chunking, vectorization and deletion.
- Positive keyword ranking using the target and reference corpora.

## Installation

Use Python 3.10 or newer. From a clean checkout:

```bash
git clone https://github.com/RaeLin2121/CorpusPilot.git
cd CorpusPilot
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

Install the dependencies (including OCR for scans/images and the offline
BGE-M3/Chroma semantic retrieval):

```bash
python -m pip install -r requirements.txt
```

The repository ships the prebuilt semantic index (passages, Chroma collection and
tagger data), so OCR and vector retrieval work out of the box. The ignored
~570 MB BGE-M3 weights are downloaded on first run, or explicitly:

```bash
python -m research.build --download --vectors --low-memory
```

`requirements-rag.txt` remains as a compatibility alias.

Local corpus analysis and the packaged method notes work without an account or an API key.
To build the optional PDF, semantic and bibliography indexes, follow the [research assistant guide](docs/research-assistant.md).

## Run

From the project directory, with the virtual environment active:

```bash
streamlit run app.py
```

Use **研究工作台** to upload study files and ask a research question. **我的材料** manages study and comparison groups. **知识库** is for references, separate from the study corpus. The bottom-left control switches interface languages. Projects and model credentials last for the current session. Export results before reloading. Reference indexes persist on disk.

## Tests

Run the complete test suite with:

```bash
pytest -q
```

The core test suite uses a loopback HTTP fixture and simulated model responses. It needs no cloud credentials and makes no paid requests.

## Methodology

### Text and token layers

The application keeps three concepts separate:

1. **Source text** is extracted locally with page and file provenance. The study can use the extracted version or a cleaned copy. Legacy encodings are detected on a best-effort basis. Image and scanned-page text needs a check against the original.
2. **Base token stream** is the complete ordered token sequence produced by the explicit preprocessing configuration. It is the source for corpus statistics, KWIC positions, n-gram adjacency, collocation windows, and corpus frequencies.
3. **Analysis filtering** is an optional later filter for frequency candidates, n-gram result rows, and collocation candidate rows. It must not mutate raw text or compress the base positional stream.

### Construction searches

A connected model can propose multiple bounded patterns, category labels and a downstream report. Local mode supports common templates and quoted phrases. Searches use unfiltered English tokens, including function words. Accepted components include words, alternatives, optional tokens, inflection sets (BE/HAVE/DO), English POS tags and bounded gaps. A token may repeat from 0 to 12 times using a bounded range such as ADJ{0,3}. MOD includes determiners, possessives, numerals, adjectives and adverbs. SENTENCE selects one candidate per sentence fragment. Identical spans from multiple rules count once under the first matching rule. For a relation that the pattern syntax cannot express, a connected model can generate a sentence selector. The application validates its token offsets before retrieving any example text.

### Custom analysis programs

A planner can request a read-only calculation over words by document or across the target corpus, with document sizes for corpus-wide analysis. The local planner includes mean word length, hapax share by token count, moving-average type–token ratio and raw DP. No results are imputed for insufficient input. See [the user guide](docs/research-assistant.md) for definitions and examples.

The runner uses the pinned [QuickJS-NG Python binding](https://pypi.org/project/quickjs-ng/0.18.0.2/) in a separate short-lived process. The JS guest has no registered host functions, file or network interface, Python imports, provider credentials or document paths. It receives prepared word arrays and, for selectors that request them, POS tags. The runner limits input to 16 MB, each JS heap to 96 MiB, CPU time to 4 seconds per invocation, and each worker to 10 seconds of wall time. The parent validates every returned position or value. The tool can be disabled in settings. This is a local application, not a hardened multi-tenant execution service.

Programs run against synthetic checks first. On a failed check or computation the planner can revise only the program body once, using a fixed diagnostic, the original procedure and unchanged synthetic examples. These checks cannot guarantee that the proposed measure is scientifically appropriate. Review the formula and check examples against real data before drawing conclusions.

Local analysis runs automatically when the switch in the assistant is on. Turn it off to inspect each plan. The assistant retains up to 40 turns per project in session memory. Up to six recent requests, plans, clarifications and statuses on the same connection plus available table names and row counts can inform later requests. The separate result interpretation action previews its data before sharing. Reports filter before grouping, then rank and limit the output. Grouped row counts refer to the source table. Grouping a construction by file also provides rates based on the file's full token count.

A match cannot cross a file, page, line or sentence boundary. Punctuation-based sentence splitting can miss matches near abbreviations. At each starting token the matcher takes the shortest valid end and retains overlapping starts. Counts use base tokens as denominators. Candidate frequency and reviewed frequency are separate. Reports contain examples and their file, page where available, and one-based token position. This is a candidate search, not a full syntactic parser.

Only an explicit review submission sends matched excerpts to a model. Each batch is validated as a whole and previously resolved examples are skipped. The user can stop after a batch or override an individual decision. Keep uploaded references private unless the independent sharing setting is enabled.

### Preprocessing contract

New projects use the defaults below. The climate demo starts with stopword filtering enabled.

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

### Keywords

The two corpora use identical preprocessing. For each candidate, the 2×2 table counts the candidate and all other base tokens in each corpus. The score is twice the sum of observed counts times the natural log of observed over expected counts. Zero observations contribute zero. Only words with a higher target rate are shown, ranked by descending G², target count and then ascending spelling. The minimum applies to target frequency. The scores are exploratory, without multiple-testing correction. Per-million values use the full base-token counts. The workbook's relative-frequency column uses the filtered frequency total.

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

Select sheets in the export dialog. The current table is selected by default. The complete programmatic export includes the following sheets when available.

- `Statistics`
- `Frequencies`
- `KWIC`
- `Preprocessing`
- `Ngrams`
- `Collocations`
- `CollocationSettings`
- `ResearchSettings` for project exports, with corpus hashes and analysis parameters
- `Keywords` when a comparison has run
- `Materials` for upload hashes and cleanup choices
- `ConstructionCounts` and `Examples` after a construction search
- `Report` for filtered or grouped results
- `Measures` for custom document or corpus values, including missing results marked with a dash

`Preprocessing` records the full preprocessing configuration and assumptions. `CollocationSettings` records the node, `N`, `R1`, windows, minimum frequency, sort order, preprocessing choices, counting unit, and association-measure formulas/version. If collocation has not been run, the workbook still contains an empty `Collocations` sheet and records `Status = not_run`.

## Known Limitations

- Each study or comparison group can contain multiple files. File boundaries block cross-file windows.
- The tokenizer is English-oriented and based on simple ASCII letter/alphanumeric rules.
- Collocation supports only a single-token node, not phrase nodes.
- Sentence boundaries for constructions use punctuation and line breaks. Traditional KWIC, n-grams and collocations can cross sentence boundaries within a file.
- Positional windows may cross sentence, punctuation, and line boundaries.
- English POS matching uses the NLTK averaged perceptron tagger. Install its verified JSON data with `python -m research.language_data`.
- Lemmatization is not implemented.
- The built-in stopword list is small and custom stopword file upload is not yet implemented.
- Statistical phrase detection, skip-grams, additional association measures, and significance testing are outside this release.

## Validation Status

> AntConc benchmark: pending external/manual validation.

The project does not claim full compatibility with AntConc. The first planned comparison is a small manual benchmark using the same corpus, node, preprocessing settings, and `Lx/Ry` window.

## Model Evaluation

A reproducible DeepSeek evaluation follows the PRD acceptance targets (tool selection,
parameter extraction, structured output, task completion) on an 18-case, 7-category test set.
See [MODEL_EVALUATION_REPORT.md](MODEL_EVALUATION_REPORT.md) for real results and
[`eval/`](eval) to rerun it.

## Roadmap

- AntConc benchmark
- Custom stopwords
- Richer concordance search

No roadmap item has a promised release date.

## Project Structure

```text
CorpusPilot/
├── app.py
├── .corpuspilot/      # prebuilt semantic index and tagger data (model downloaded on first run)
├── research/          # provider boundary, planning, local tools and retrieval
├── knowledge/         # editorial notes and pinned publication metadata
├── docs/
│   ├── research-assistant.md
│   └── deployment.md   # Streamlit Community Cloud demo guide
├── core/
│   ├── collocation.py
│   ├── concordance.py
│   ├── constructions.py
│   ├── frequency.py
│   ├── keywords.py
│   ├── loader.py
│   ├── ngrams.py
│   ├── preprocessing.py
│   └── tokenizer.py
├── eval/              # model evaluation harness + deterministic baseline
│   ├── run_eval.py
│   ├── deterministic.py
│   └── testset.json
├── export/
│   └── excel.py
├── sample_data/
├── tests/
├── .github/workflows/ci.yml
├── AGENTS.md
├── LICENSE
├── MODEL_EVALUATION_REPORT.md
├── PROJECT_STATE.md
├── README.md
├── VERSION
├── requirements.txt
└── requirements-rag.txt
```
