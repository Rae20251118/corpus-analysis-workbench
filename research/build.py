"""Rebuild the local library from pinned, openly licensed publications."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.request import urlopen

from . import KNOWLEDGE, data_dir


def digest(path: Path) -> str:
    h = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def ensure_file(path: Path, url: str, checksum: str, download: bool):
    if path.exists():
        if digest(path) != checksum:
            raise ValueError(f"Unexpected SHA-256 for {path}. Verify edition before indexing.")
        return
    if not download:
        raise FileNotFoundError(f"{path} missing. Run with --download to fetch pinned files.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    for attempt in range(3):
        try:
            with urlopen(url, timeout=120) as response, temp.open("wb") as target:
                for block in iter(lambda: response.read(256 * 1024), b""):
                    target.write(block)
            if digest(temp) != checksum:
                raise ValueError(f"Download did not match pinned edition: {url}")
            temp.replace(path)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def split_page(raw: str):
    """Keep physical page boundaries; prefer complete sentences for passages."""
    raw = unicodedata.normalize("NFKC", raw).replace("\r", "")
    raw = re.sub(r"[\u00ad\x02]\s*", "", raw)
    raw = re.sub(r"(?<=[a-z])-\s*\n(?=[a-z])", "", raw)
    raw = re.split(r"(?m)^\s*(?:\d+\.?\s*)?References\s*$", raw)[0]
    lines = [s.strip() for s in raw.splitlines() if not re.fullmatch(r"\s*\d*\s*", s)]
    lines = [s for s in lines if "@" not in s and not s.startswith("DOI: ")]
    text = re.sub(r"\s+", " ", " ".join(lines)).strip()
    while text:
        end = len(text)
        if end > 1250:
            cuts = list(re.finditer(r"(?<=[.!?])\s+", text[650:1160]))
            end = 650 + cuts[-1].start() if cuts else max(800, text.rfind(" ", 800, 1100))
        passage, text = text[:end].strip(), text[end:].lstrip()
        if len(passage) >= 90 and len(re.findall(r"\b[A-Za-z]{3,}\b", passage)) >= 10:
            yield passage


def extract(path: Path, source: dict):
    import pypdfium2 as pdfium

    first, last = source["pages"]
    with pdfium.PdfDocument(path) as pdf:
        if not 1 <= first <= last <= len(pdf):
            raise ValueError("Invalid PDF page range")
        headings = {}
        for mark in pdf.get_toc():
            dest = mark.get_dest()
            if dest and mark.level <= 2:
                headings[dest.get_index() + 1] = mark.get_title()
        section = ""
        for page_no in range(first, last + 1):
            section = headings.get(page_no, section)
            page = pdf[page_no - 1]
            try:
                raw = page.get_textpage().get_text_bounded()
            finally:
                page.close()
            for n, text in enumerate(split_page(raw), 1):
                yield {
                    "id": f"{source['id']}-{page_no}-{n}", "source": source["id"],
                    "page": page_no, "heading": section, "text": text,
                }


def build(folder: Path, download=False):
    manifest = (KNOWLEDGE / "sources.json").read_bytes()
    sources = json.loads(manifest)
    chunks = []
    for source in sources:
        path = folder / "pdf" / (source["id"] + ".pdf")
        ensure_file(path, source["pdf"], source["sha256"], download)
        rows = list(extract(path, source))
        if not rows:
            raise ValueError(f"No usable text extracted from {path}")
        print(source["id"], len(rows), flush=True)
        chunks.extend(rows)
    result = {"manifest": sha256(manifest).hexdigest(), "chunks": chunks}
    temp = folder / "passages.tmp"
    temp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, folder / "passages.json")
    print(f"{len(chunks)} passages from {len(sources)} sources.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="fetch missing licensed files")
    parser.add_argument("--vectors", action="store_true", help="build the BGE-M3/Chroma index")
    parser.add_argument("--low-memory", action="store_true", help="memory-map the pinned BGE model")
    args = parser.parse_args()
    if args.low_memory and not args.vectors:
        parser.error("--low-memory requires --vectors")
    folder = data_dir()
    build(folder, args.download)
    if args.vectors:
        from .vectors import index_passages

        index_passages(folder, args.download, args.low_memory)


if __name__ == "__main__":
    main()
