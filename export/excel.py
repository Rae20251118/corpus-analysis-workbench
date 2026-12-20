"""Excel export for MVP analysis results."""

from __future__ import annotations

from io import BytesIO

import pandas as pd
import math
import unicodedata

from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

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
    keywords: pd.DataFrame | None = None,
    research_settings: dict | None = None,
    construction=None,
    materials=None,
    report=None,
    sheets=None,
    metric=None,
    markers=None,
    study=None,
    plot=None,
) -> bytes:
    """Return an .xlsx workbook with just the selected analysis sheets, in stable order."""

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

    tables = {
        "Statistics": statistics, "Frequencies": frequency_export, "KWIC": kwic_export,
        "Preprocessing": preprocessing, "Ngrams": ngram_export, "Collocations": collocation_export,
        "CollocationSettings": collocation_settings,
    }
    if keywords is not None:
        tables["Keywords"] = keywords
    if construction is not None:
        summary = pd.DataFrame(construction.summary())
        summary.loc[0, "document"] = "Total"
        tables.update(ConstructionCounts=summary, Examples=construction.table)
    if report is not None:
        tables["Report"] = report
    if metric is not None:
        tables["Measures"] = metric
    if markers is not None:
        tables.update(markers.sheets())
    if study is not None:
        tables["StudySummary"] = pd.DataFrame([study.summary])
        tables["StudyData"] = study.table
    if plot is not None:
        tables["FigureData"] = plot.table
    if materials:
        tables["Materials"] = pd.DataFrame(materials)
    if research_settings:
        tables["ResearchSettings"] = pd.DataFrame(research_settings.items(), columns=["setting", "value"])

    if sheets is not None and (not isinstance(sheets, list) or not sheets or
                               any(not isinstance(x, str) or x not in tables for x in sheets)):
        raise ValueError("sheets")
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, data in tables.items():
            if sheets is None or name in sheets:
                data.to_excel(writer, sheet_name=name, index=False)
                _style(writer.sheets[name])
    return output.getvalue()


def _width(text):
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def _style(sheet):
    """Fit short fields and wrap long excerpts, including mixed Chinese and English."""
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    sheet.sheet_view.showGridLines = False
    navy = PatternFill("solid", fgColor="25466F")
    stripe = PatternFill("solid", fgColor="EFF5FB")
    header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    center = Alignment(horizontal="center", vertical="center")
    numeric = Alignment(horizontal="right", vertical="center")
    wrapped = Alignment(vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 29
    widths = {}
    for col in sheet.iter_cols():
        title = col[0].value
        col[0].fill, col[0].font, col[0].alignment = navy, header, center
        cap = 80 if title in ("sentence", "value", "reason", "left_context", "right_context") else 48
        width = max(12, _width(title)+6)
        for cell in col[1:]:
            if isinstance(cell.value, str):
                # Keep user and model text literal, including formulas and Excel error strings.
                cell.data_type = "s"
                if width < cap:
                    width = max(width, max(map(_width, cell.value.split("\n")))+4)
                cell.alignment = wrapped
            else:
                cell.alignment = numeric
                if isinstance(cell.value, (float, int)):
                    fraction = title == "relative_frequency"
                    integer = isinstance(cell.value, int) and not fraction
                    cell.number_format = "0.0000%" if fraction else "#,##0" if integer else "#,##0.0000"
                    width = max(width, len(f"{cell.value:,.4f}")+3 if not integer else len(f"{cell.value:,}")+3)
            if cell.row % 2 == 0:
                cell.fill = stripe
        widths[col[0].column] = min(cap, width)
        sheet.column_dimensions[get_column_letter(col[0].column)].width = min(cap, width)
    for row in sheet.iter_rows(min_row=2):
        lines = max((sum(max(1, math.ceil(_width(s) / (widths[cell.column]-3)))
                         for s in cell.value.split("\n")) for cell in row if isinstance(cell.value, str)), default=1)
        sheet.row_dimensions[row[0].row].height = min(400, 7+16*lines)
