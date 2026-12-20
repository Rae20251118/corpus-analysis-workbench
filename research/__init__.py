"""Local evidence and optional model-assisted corpus research."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"


def data_dir() -> Path:
    """The cache is local to a checkout unless the operator chooses a data drive."""
    pointer = ROOT / ".corpuspilot-path"
    default = pointer.read_text(encoding="utf-8").strip() if pointer.is_file() else ".corpuspilot"
    return ROOT / Path(os.environ.get("CORPUSPILOT_DATA") or default).expanduser()
