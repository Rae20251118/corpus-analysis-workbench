from io import BytesIO

import pandas as pd

from core.concordance import kwic_search
from core.collocation import analyze_collocations
from core.frequency import calculate_stats, frequency_table
from core.ngrams import ngram_table
from core.preprocessing import PreprocessingConfig
from export.excel import export_analysis_to_xlsx


def test_export_contains_all_mvp_result_sheets() -> None:
    text = "One fish, two fish."
    workbook_bytes = export_analysis_to_xlsx(
        calculate_stats(text),
        frequency_table(text),
        kwic_search(text, "fish", window=1),
        config=PreprocessingConfig(),
        ngrams=ngram_table(text, 2),
        collocation_analysis=analyze_collocations(text, "fish", left_window=1, right_window=1),
    )

    workbook = pd.ExcelFile(BytesIO(workbook_bytes), engine="openpyxl")
    assert workbook.sheet_names == [
        "Statistics",
        "Frequencies",
        "KWIC",
        "Preprocessing",
        "Ngrams",
        "Collocations",
        "CollocationSettings",
    ]

    statistics = pd.read_excel(workbook, sheet_name="Statistics")
    frequencies = pd.read_excel(workbook, sheet_name="Frequencies")
    kwic = pd.read_excel(workbook, sheet_name="KWIC")
    preprocessing = pd.read_excel(workbook, sheet_name="Preprocessing")
    ngrams = pd.read_excel(workbook, sheet_name="Ngrams")
    collocations = pd.read_excel(workbook, sheet_name="Collocations")
    collocation_settings = pd.read_excel(workbook, sheet_name="CollocationSettings")

    assert statistics.loc[statistics["metric"] == "total_tokens", "value"].iloc[0] == 4
    assert frequencies.loc[0, "word"] == "fish"
    assert len(kwic) == 2
    assert preprocessing.loc[preprocessing["setting"] == "lowercase", "value"].iloc[0] == "enabled"
    assert (
        preprocessing.loc[
            preprocessing["setting"] == "stopword filtering scope", "value"
        ].iloc[0]
        == "Affects frequency candidate filtering and n-gram result filtering after base windows are generated, but does not alter the base positional token stream."
    )
    assert ngrams.loc[0, "n-gram"] == "fish two"
    assert list(collocations.columns) == [
        "Collocate",
        "FreqLR",
        "FreqL",
        "FreqR",
        "CorpusFreq",
        "MI",
        "TScore",
        "LogDice",
    ]
    assert collocations.loc[0, "Collocate"] == "two"
    assert (
        collocation_settings.loc[
            collocation_settings["Setting"] == "Node", "Value"
        ].iloc[0]
        == "fish"
    )
    assert (
        collocation_settings.loc[
            collocation_settings["Setting"] == "AssociationMeasuresVersion", "Value"
        ].iloc[0]
        == "MI, T-score, and LogDice v1"
    )


def test_export_without_collocation_search_is_still_valid() -> None:
    text = "One fish."
    workbook_bytes = export_analysis_to_xlsx(
        calculate_stats(text),
        frequency_table(text),
        kwic_search(text, "fish", window=0),
    )

    workbook = pd.ExcelFile(BytesIO(workbook_bytes), engine="openpyxl")
    collocations = pd.read_excel(workbook, sheet_name="Collocations")
    settings = pd.read_excel(workbook, sheet_name="CollocationSettings")

    assert collocations.empty
    assert list(collocations.columns) == [
        "Collocate",
        "FreqLR",
        "FreqL",
        "FreqR",
        "CorpusFreq",
        "MI",
        "TScore",
        "LogDice",
    ]
    assert settings.loc[settings["Setting"] == "Status", "Value"].iloc[0] == "not_run"
