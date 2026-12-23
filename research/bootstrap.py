"""Make the optional BGE-M3 semantic model available for a shipped vector index.

The repository ships the prebuilt passages, Chroma collection and tagger data
so the online demo has semantic retrieval without rebuilding the index. The
model itself (about 570 MB) is ignored by Git and fetched from the pinned
Hugging Face revision on first run.
"""

from pathlib import Path

from .build import ensure_file
from .vectors import BASE, FILES


def semantic_model(folder) -> bool:
    """Download any missing pinned BGE-M3 files into ``folder/bge-m3``.

    Returns True when both files are present. Raises when a download fails.
    """
    target = Path(folder) / "bge-m3"
    for name, checksum in FILES.items():
        ensure_file(target / Path(name).name, BASE + name, checksum, True)
    return True
