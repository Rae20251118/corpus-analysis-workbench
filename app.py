"""Streamlit UI for the local-first corpus analysis MVP."""

from __future__ import annotations

import hashlib

import streamlit as st

from core.concordance import empty_kwic_result, kwic_search
from core.collocation import SORT_OPTIONS, analyze_collocations, empty_collocation_table
from core.frequency import calculate_stats, frequency_table
from core.loader import CorpusValidationError, load_corpus_from_bytes
from core.ngrams import ngram_table
from core.preprocessing import (
    HYPHEN_PRESERVE,
    HYPHEN_SPLIT,
    PreprocessingConfig,
)
from export.excel import export_analysis_to_xlsx


st.set_page_config(page_title="Corpus Tool", page_icon="📚", layout="wide")


def main() -> None:
    st.title("Corpus Tool")
    st.caption(
        "Local-first English corpus statistics, frequencies, n-grams, KWIC, and Excel export"
    )

    with st.sidebar:
        st.header("Preprocessing")
        lowercase = st.checkbox("Lowercase tokens", value=True)
        include_numbers = st.checkbox("Include numeric tokens", value=False)
        hyphen_handling = st.radio(
            "Hyphen handling",
            options=[HYPHEN_SPLIT, HYPHEN_PRESERVE],
            index=0,
            format_func=lambda value: (
                "Split hyphenated words" if value == HYPHEN_SPLIT else "Preserve hyphenated words"
            ),
        )
        stopwords_enabled = st.checkbox("Filter English stopwords", value=False)
        config = PreprocessingConfig(
            lowercase=lowercase,
            include_numbers=include_numbers,
            hyphen_handling=hyphen_handling,
            stopwords_enabled=stopwords_enabled,
        )
        st.caption(
            "Stopwords filter frequency candidates and n-gram results only; "
            "they do not change corpus statistics or positional token order."
        )
        with st.expander("Current stopwords"):
            st.write(", ".join(config.stopwords))

    uploaded_file = st.file_uploader(
        "Upload a UTF-8 English corpus",
        type=["txt"],
        help="The MVP accepts one .txt file and decodes it strictly as UTF-8.",
    )
    if uploaded_file is None:
        st.info("Upload a .txt corpus to begin analysis.")
        return

    raw_content = uploaded_file.getvalue()
    try:
        corpus_text = load_corpus_from_bytes(raw_content, uploaded_file.name)
    except CorpusValidationError as exc:
        st.error(str(exc))
        return

    corpus_id = hashlib.sha256(raw_content).hexdigest()
    analysis_key = (corpus_id, config.as_key())
    if st.session_state.get("analysis_key") != analysis_key:
        st.session_state["analysis_key"] = analysis_key
        st.session_state["kwic_results"] = empty_kwic_result()
        st.session_state["kwic_query"] = ""
        st.session_state["collocation_analysis"] = None

    stats = calculate_stats(corpus_text, config)
    frequencies = frequency_table(corpus_text, config=config)
    kwic_results = st.session_state.get("kwic_results", empty_kwic_result())
    collocation_analysis = st.session_state.get("collocation_analysis")

    st.write(f"Loaded **{uploaded_file.name}** ({len(raw_content):,} bytes).")
    metric_columns = st.columns(4)
    metric_columns[0].metric("Total characters", f"{stats.total_characters:,}")
    metric_columns[1].metric("Total tokens", f"{stats.total_tokens:,}")
    metric_columns[2].metric("Unique word types", f"{stats.unique_word_types:,}")
    metric_columns[3].metric("Type-token ratio", f"{stats.type_token_ratio:.4f}")

    st.subheader("Current preprocessing settings")
    summary_records = config.as_records()[:4]
    st.markdown(
        "  \n".join(
            f"**{record['setting'].title()}**: {record['value']}"
            for record in summary_records
        )
    )

    with st.expander("Preprocessing assumptions", expanded=False):
        st.markdown(
            """
            - Characters are counted with Python `len()` on the decoded text, including whitespace and punctuation.
            - The exact token, punctuation, apostrophe, numeric, hyphen, and stopword definitions are documented in `README.md`.
            - Corpus statistics use the complete base token stream.
            - Stopwords filter frequency candidates and n-gram results only when explicitly enabled.
            - KWIC and positional n-gram windows use the base token stream, so stopwords remain in context and cannot create artificial adjacency.
            """
        )

    frequency_tab, ngram_tab, kwic_tab, collocation_tab, export_tab = st.tabs(
        [
            "Word frequencies",
            "N-grams",
            "KWIC concordance",
            "Collocations",
            "Excel export",
        ]
    )

    with frequency_tab:
        max_rows = max(1, len(frequencies))
        default_rows = min(100, max_rows)
        rows_to_show = st.number_input(
            "Rows to display",
            min_value=1,
            max_value=max_rows,
            value=default_rows,
            step=1,
        )
        st.write(f"{len(frequencies):,} unique types in deterministic frequency order.")
        st.dataframe(
            frequencies.head(int(rows_to_show)),
            use_container_width=True,
            hide_index=True,
        )

    with ngram_tab:
        selected_n = st.selectbox(
            "N-gram size",
            options=[1, 2, 3],
            format_func=lambda value: {1: "Unigram (n=1)", 2: "Bigram (n=2)", 3: "Trigram (n=3)"}[value],
        )
        ngrams = ngram_table(corpus_text, selected_n, config)
        st.write(f"{len(ngrams):,} distinct n-grams in deterministic frequency order.")
        st.dataframe(ngrams, use_container_width=True, hide_index=True)

    with kwic_tab:
        with st.form("kwic_search_form"):
            query = st.text_input(
                "Keyword",
                value=st.session_state.get("kwic_query", ""),
                placeholder="e.g. language",
                help="Search for one exact English word token, case-insensitively.",
            )
            window = st.number_input(
                "Context window (tokens on each side)",
                min_value=0,
                max_value=50,
                value=5,
                step=1,
            )
            submitted = st.form_submit_button("Search")

        if submitted:
            try:
                kwic_results = kwic_search(
                    corpus_text, query, window=int(window), config=config
                )
                st.session_state["kwic_results"] = kwic_results
                st.session_state["kwic_query"] = query.strip()
            except ValueError as exc:
                st.error(str(exc))

        if st.session_state.get("kwic_query"):
            st.write(
                f"{len(kwic_results):,} matches for **{st.session_state['kwic_query']}**."
            )
        else:
            st.write("Enter a keyword and click Search.")
        st.dataframe(kwic_results, use_container_width=True, hide_index=True)

    with collocation_tab:
        st.write(
            "Search one exact token in an asymmetric positional window. "
            "Stopwords, when enabled, are removed only from the displayed candidate rows."
        )
        with st.expander("Collocation measure definitions", expanded=False):
            st.markdown(
                """
                - `MI = log2(O11 / E11)` (base 2): useful for inspecting low-frequency specificity.
                - `T-score = (O11 - E11) / sqrt(O11)`: useful for frequency-stable association patterns.
                - `LogDice = 14 + log2((2 * O11) / (R1 + C1))`: a corpus-size-independent scaled score.
                - `E11 = (R1 * C1) / N`; `O11` is the candidate row's `FreqLR`.

                These are descriptive measures only; the MVP applies no significance threshold.
                """
            )
        with st.form("collocation_search_form"):
            collocation_node = st.text_input(
                "Node",
                placeholder="e.g. language",
                help=(
                    "The current MVP accepts exactly one token. A hyphenated query "
                    "is one token only when hyphen handling is set to preserve."
                ),
            )
            window_columns = st.columns(2)
            with window_columns[0]:
                left_window = st.number_input(
                    "Left window (L)", min_value=0, max_value=10, value=5, step=1
                )
            with window_columns[1]:
                right_window = st.number_input(
                    "Right window (R)", min_value=0, max_value=10, value=5, step=1
                )
            minimum_cooccurrence_frequency = st.number_input(
                "Minimum co-occurrence frequency",
                min_value=1,
                value=1,
                step=1,
                help="Filters displayed rows by FreqLR after all base windows are counted.",
            )
            sort_by = st.selectbox(
                "Sort by",
                options=list(SORT_OPTIONS),
                index=list(SORT_OPTIONS).index("LogDice"),
                format_func=lambda value: "T-score" if value == "TScore" else value,
            )
            collocation_submitted = st.form_submit_button("Analyze collocations")

        if collocation_submitted:
            try:
                collocation_analysis = analyze_collocations(
                    corpus_text,
                    collocation_node,
                    left_window=int(left_window),
                    right_window=int(right_window),
                    minimum_cooccurrence_frequency=int(minimum_cooccurrence_frequency),
                    sort_by=sort_by,
                    config=config,
                )
                st.session_state["collocation_analysis"] = collocation_analysis
            except ValueError as exc:
                st.error(str(exc))

        if collocation_analysis is None:
            st.info("Enter one node and click Analyze collocations.")
            st.dataframe(empty_collocation_table(), use_container_width=True, hide_index=True)
        else:
            if collocation_analysis.node_frequency == 0:
                st.warning(
                    f"The node **{collocation_analysis.node}** does not occur under the current settings."
                )
            summary_columns = st.columns(4)
            summary_columns[0].metric("Node", collocation_analysis.node)
            summary_columns[1].metric(
                "Node corpus frequency", f"{collocation_analysis.node_frequency:,}"
            )
            summary_columns[2].metric(
                "Window span",
                f"L{collocation_analysis.left_window}/R{collocation_analysis.right_window}",
            )
            summary_columns[3].metric(
                "Collocate types", f"{collocation_analysis.collocate_types:,}"
            )
            st.write(
                f"Displayed collocate token occurrences (FreqLR): "
                f"**{collocation_analysis.displayed_cooccurrences:,}**. "
                f"Stopword candidate filtering: **{'enabled' if config.stopwords_enabled else 'disabled'}**."
            )
            st.dataframe(
                collocation_analysis.table,
                use_container_width=True,
                hide_index=True,
            )

    with export_tab:
        st.write(
            "Download the complete frequency table, selected n-grams, most recent KWIC "
            "result, collocation result, and preprocessing configuration as one workbook."
        )
        workbook = export_analysis_to_xlsx(
            stats,
            frequencies,
            kwic_results,
            config=config,
            ngrams=ngrams,
            collocation_analysis=collocation_analysis,
        )
        st.download_button(
            "Download corpus analysis (.xlsx)",
            data=workbook,
            file_name="corpus_analysis.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


if __name__ == "__main__":
    main()
