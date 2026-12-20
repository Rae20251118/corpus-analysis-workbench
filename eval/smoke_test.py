"""Smoke test for the evaluation harness, using a fake model and synthetic
answers. It verifies the scoring and report assembly without calling a real
model, so it costs nothing. The output is explicitly labelled DRY-RUN and is
never written to MODEL_EVALUATION_REPORT.md.

    python eval/smoke_test.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.run_eval import score, aggregate, build_report


class FakeModel:
    """Returns a valid Reply JSON for the simple cases to exercise the full
    advise() call path; only used to confirm wiring, not for scoring."""

    def __init__(self):
        self.calls = 0

    def complete(self, messages, **kwargs):
        self.calls += 1
        question = json.loads(messages[-1]["content"]).get("question", "")
        if question.startswith("统计词频"):
            return json.dumps({"advice": [], "steps": [{"tool": "frequency"}],
                               "questions": [], "unsupported": []}, ensure_ascii=False)
        if "帮我分析" in question or "比较两个词" in question:
            return json.dumps({"advice": [], "steps": [],
                               "questions": ["请问你想分析什么？"], "unsupported": []}, ensure_ascii=False)
        return json.dumps({"advice": [], "steps": [], "questions": [],
                           "unsupported": ["other"]}, ensure_ascii=False)


def synthetic_rows(cases):
    rows = []
    for c in cases:
        if c["expect"] == "steps":
            outcome = {
                "ok": True, "attempts": 1,
                "tools": c["expected_tools"],
                "params": {t: c.get("expected_params", {}).get(t, {}) for t in c["expected_tools"]},
                "questions": [], "unsupported": [], "executable": True,
            }
        elif c["expect"] == "questions":
            outcome = {"ok": True, "attempts": 1, "tools": [], "params": {},
                       "questions": ["请问你想分析什么？"], "unsupported": [], "executable": False}
        else:
            outcome = {"ok": True, "attempts": 1, "tools": [], "params": {},
                       "questions": [], "unsupported": ["other"], "executable": False}
        rows.append(score(c, outcome))
    return rows


def main():
    cases = json.loads((ROOT / "eval" / "testset.json").read_text(encoding="utf-8"))
    det = json.loads((ROOT / "eval" / "deterministic.json").read_text(encoding="utf-8"))

    rows = synthetic_rows(cases)
    metrics = aggregate(rows, cases)
    report = build_report(metrics, rows, det, "deepseek-chat (DRY-RUN)", "mock://")

    print("=== DRY-RUN metrics ===")
    for k, v in metrics.items():
        print(f"{k}: {v}")
    print("\n=== report head ===")
    print("\n".join(report.splitlines()[:14]))
    assert metrics["tool_selection_accuracy"] == 1.0, "tool scoring regression"
    assert metrics["param_extraction_accuracy"] == 1.0, "param scoring regression"
    assert "## 三、确定性统计真实数据" in report, "report section missing"
    print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
