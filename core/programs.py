"""Checked, bounded analysis programs. Generated JS cannot directly publish a results table."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Annotated

from .preprocessing import base_tokens


class ProgramError(ValueError):
    """Only these fixed diagnostics may be sent for a repair."""


Word = Annotated[str, Field(min_length=1, max_length=80)]


class Probe(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    words: list[Word] = Field(min_length=1, max_length=100)
    tags: list[Word] = Field(default_factory=list, max_length=100)
    sizes: list[Annotated[int, Field(gt=0)]] = Field(default_factory=list, max_length=100)
    expected: list[list[int]] | float | None


class Program(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    body: str = Field(min_length=1, max_length=4000)
    tests: list[Probe] = Field(min_length=2, max_length=5)
    tagged: bool = False

    @model_validator(mode="after")
    def distinct_inputs(self):
        if len({(tuple(p.words),tuple(p.tags),tuple(p.sizes)) for p in self.tests}) != len(self.tests):
            raise ValueError("distinct inputs required")
        if any(p.sizes and sum(p.sizes) != len(p.words) for p in self.tests):
            raise ValueError("file sizes")
        if any(len(p.tags) != (len(p.words) if self.tagged else 0) for p in self.tests):
            raise ValueError("tag count")
        return self


def _run(program, rows):
    if not rows:
        return []
    wire = json.dumps({"body": program.body, "rows": rows}, ensure_ascii=False).encode()
    if len(wire) > 16_000_000 or len(rows) > 120_000:
        raise ProgramError("programSize")
    # Do not inherit provider configuration, proxies or user Python startup hooks.
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).with_name("isolated_worker.py"))],
            input=wire, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
            timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode == 3:
            raise ProgramError("programMissing")
        if result.returncode or len(result.stdout) > 4_000_000:
            raise ProgramError("programRuntime")
        values = json.loads(result.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, RecursionError, UnicodeError):
        raise ProgramError("programRuntime") from None
    if type(values) is not list or len(values) != len(rows):
        raise ProgramError("programOutput")
    return values


def _check(value, length, mode):
    if mode == "metric":
        if value is not None and (type(value) not in (int, float) or not abs(value) <= 1e15):
            raise ProgramError("programOutput")
        return
    if not isinstance(value, list) or len(value) > length*4:
        raise ProgramError("programOutput")
    seen = set()
    for span in value:
        if (not isinstance(span, list) or len(span) != 2 or any(type(i) is not int for i in span)
                or not 0 <= span[0] < span[1] <= length or tuple(span) in seen):
            raise ProgramError("programSpan")
        seen.add(tuple(span))


def preflight(program, mode):
    """Run independently of the actual study files, preserving the expected outputs during repair."""
    checks = program.tests
    for p in checks:
        _check(p.expected, len(p.words), mode)
    if mode == "metric":
        if not any(p.expected is not None for p in checks) or len({p.expected for p in checks}) < 2:
            raise ProgramError("programTests")
    elif not any(p.expected for p in checks) or not any(p.expected == [] for p in checks):
        raise ProgramError("programTests")
    values = _run(program, [(p.words, p.tags, p.sizes) for p in checks])
    for p, actual in zip(checks, values):
        _check(actual, len(p.words), mode)
        if mode == "metric" and actual is not None and p.expected is not None:
            equal = math.isclose(actual, p.expected, rel_tol=1e-6, abs_tol=1e-8)
        else:
            equal = actual == p.expected
        if not equal:
            raise ProgramError("programTests")


def run_checked(program, rows, mode):
    preflight(program, mode)
    results = _run(program, rows)
    for (words, *_), value in zip(rows, results):
        _check(value, len(words), mode)
    return results


def measurements(sections, config, name, program, unit="file"):
    """Compute a value per file or for the corpus, using unfiltered base tokens."""
    documents = {}
    for filename, _, text in sections:
        documents.setdefault(filename, []).extend(base_tokens(text, config))
    inputs = [(words, []) for words in documents.values()]
    if unit == "corpus":
        words = [w for doc in documents.values() for w in doc]
        inputs = [(words, [], [len(doc) for doc in documents.values()])]
        documents = {"Total": words}
    results = run_checked(program, inputs, "metric")
    rows = [(file, len(words), name, v if v is not None else "—")
            for (file, words), v in zip(documents.items(), results)]
    return pd.DataFrame(rows, columns=["document", "tokens", "measure", "value"])
