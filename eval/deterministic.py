"""Part B of the evaluation: deterministic corpus statistics with real data.

Runs the actual analysis functions in ``core/`` against the bundled sample
corpus and writes ``eval/deterministic.json``. No model or network is involved,
so the numbers are fully reproducible. Run with:

    python eval/deterministic.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.frequency import calculate_stats, frequency_table
from core.concordance import kwic_search
from core.ngrams import ngram_table
from core.collocation import analyze_collocations
from core.keywords import keyword_table
from core.preprocessing import DEFAULT_PREPROCESSING_CONFIG, base_tokens


def _rows(df, n=5):
    return df.head(n).to_dict(orient="records")


def _canonical(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def compute() -> dict:
    config = DEFAULT_PREPROCESSING_CONFIG
    target = (ROOT / "sample_data" / "climate.txt").read_text(encoding="utf-8")
    reference = (ROOT / "sample_data" / "city.txt").read_text(encoding="utf-8")

    stats = calculate_stats(target, config)
    freq = frequency_table(target, config=config)
    kwic = kwic_search(target, "climate", 5, config=config)
    bigrams = ngram_table(target, 2, config)
    colloc = analyze_collocations(
        target, "climate", left_window=5, right_window=5,
        minimum_cooccurrence_frequency=1, sort_by="LogDice", config=config,
    ).table
    keywords = keyword_table(target, reference, config, minimum=1)

    tokens = base_tokens(target, config)

    summary = {
        "config": {
            "lowercase": config.lowercase,
            "include_numbers": config.include_numbers,
            "hyphen_handling": config.hyphen_handling,
            "stopwords_enabled": config.stopwords_enabled,
        },
        "target_file": "sample_data/climate.txt",
        "reference_file": "sample_data/city.txt",
        "statistics": {
            "total_characters": stats.total_characters,
            "total_tokens": stats.total_tokens,
            "unique_word_types": stats.unique_word_types,
            "type_token_ratio": round(stats.type_token_ratio, 6),
        },
        "top_frequency": _rows(freq),
        "kwic_count": int(len(kwic)),
        "kwic_sample": _rows(kwic, 3),
        "top_bigrams": _rows(bigrams),
        "top_collocates": _rows(colloc),
        "top_keywords": _rows(keywords),
        "data_integrity": {
            "raw_characters_preserved": len(target),
            "base_tokens_from_text": len(tokens),
        },
    }
    summary["reproducibility_sha256"] = _canonical(summary)
    return summary


def main() -> None:
    out = ROOT / "eval" / "deterministic.json"
    first = compute()
    second = compute()
    first["reproducibility_sha256"] = _canonical(
        {k: v for k, v in first.items() if k != "reproducibility_sha256"}
    )
    second["reproducibility_sha256"] = _canonical(
        {k: v for k, v in second.items() if k != "reproducibility_sha256"}
    )
    first["reproducible"] = first["reproducibility_sha256"] == second["reproducibility_sha256"]
    out.write_text(json.dumps(first, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(
        {
            "statistics": first["statistics"],
            "top_frequency_words": [r["word"] for r in first["top_frequency"]],
            "kwic_count": first["kwic_count"],
            "top_bigrams": [r["ngram"] if "ngram" in r else r for r in first["top_bigrams"]],
            "top_collocates": [r.get("collocate") or r.get("Collocate") for r in first["top_collocates"]],
            "top_keywords": [r["word"] for r in first["top_keywords"]],
            "reproducible": first["reproducible"],
        },
        ensure_ascii=False, indent=2,
    ))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
