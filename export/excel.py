"""Excel export for MVP analysis results."""

from __future__ import annotations

from io import BytesIO

import pandas as pd

from core.concordance import KWIC_COLUMNS
from core.collocation import (
    COLLOCATION_COLUMNS,
    CollocationAnalysis,
    collocation_settings_table,
    empty_collocation_table,
)
from core.frequency import CorpusStats, FREQUENCY_COLUMNS
from core.ngrams import NGRAM_COLUMNS, empty_ngram_table
from core.preprocessing import DEFAULT_PREPROCESSING_CONFIG, PreprocessingConfig


def _statistics_table(stats: CorpusStats) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"metric": "total_characters", "value": stats.total_characters},
            {"metric": "total_tokens", "value": stats.total_tokens},
            {"metric": "unique_word_types", "value": stats.unique_word_types},
            {"metric": "type_token_ratio", "value": stats.type_token_ratio},
        ],
        columns=["metric", "value"],
    )


def _preprocessing_table(config: PreprocessingConfig) -> pd.DataFrame:
    return pd.DataFrame(config.as_records(), columns=["setting", "value"])


def export_analysis_to_xlsx(
    stats: CorpusStats,
    frequencies: pd.DataFrame,
    kwic_results: pd.DataFrame,
    config: PreprocessingConfig = DEFAULT_PREPROCESSING_CONFIG,
    ngrams: pd.DataFrame | None = None,
    collocation_analysis: CollocationAnalysis | None = None,
) -> bytes:
    """Return an .xlsx workbook containing all current analysis results."""

    statistics = _statistics_table(stats)
    frequency_export = frequencies.reindex(columns=FREQUENCY_COLUMNS)
    kwic_export = kwic_results.reindex(columns=KWIC_COLUMNS)
    ngram_export = (ngrams if ngrams is not None else empty_ngram_table()).reindex(
        columns=NGRAM_COLUMNS
    )
    collocation_export = (
        collocation_analysis.table
        if collocation_analysis is not None
        else empty_collocation_table()
    ).reindex(columns=COLLOCATION_COLUMNS)
    preprocessing = _preprocessing_table(config)
    collocation_settings = collocation_settings_table(collocation_analysis, config)

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        statistics.to_excel(writer, sheet_name="Statistics", index=False)
        frequency_export.to_excel(writer, sheet_name="Frequencies", index=False)
        kwic_export.to_excel(writer, sheet_name="KWIC", index=False)
        preprocessing.to_excel(writer, sheet_name="Preprocessing", index=False)
        ngram_export.to_excel(writer, sheet_name="Ngrams", index=False)
        collocation_export.to_excel(writer, sheet_name="Collocations", index=False)
        collocation_settings.to_excel(writer, sheet_name="CollocationSettings", index=False)

        # Keep the small workbook convenient to inspect without introducing a
        # larger formatting layer.
        for worksheet in writer.book.worksheets:
            worksheet.freeze_panes = "A2"

    return output.getvalue()
