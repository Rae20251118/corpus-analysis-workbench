"""One local, atomically published vector file per uploaded document.

Built-in supplements and personal documents never modify the publisher index.
"""

from collections import Counter
from hashlib import blake2b, sha256
import json
import os
from pathlib import Path
import re
import tempfile

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .materials import prepare
from .retrieval import Evidence, terms
from .vectors import REVISION

SCOPES = ("personal", "supplements")


def pages(name, content):
    for _, page, text in prepare(name, content).sections():
        yield page, text


def split_document(name, content, size=800, overlap=100):
    if not 200 <= size <= 1200 or not 0 <= overlap <= min(300, size // 2):
        raise ValueError("overlap")
    splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", "。", "！", "？", ". ", "；", "，", " ", ""],
        keep_separator="end", chunk_size=size, chunk_overlap=overlap,
    )
    chunks = []
    for page, raw in pages(name, content):
        text = raw.replace("\r", "").replace("\x02", "").replace("\x00", "").strip()
        for part in splitter.split_text(text):
            if re.search(r"\w", part):
                chunks.append({"page": page, "text": part, "part": len(chunks) + 1})
    if not chunks:
        raise ValueError("noText")
    return chunks


def hashed_vectors(texts):
    """Offline fallback when the optional embedding model has not been installed."""
    rows = np.zeros((len(texts), 1024), dtype=np.float32)
    for row, text in zip(rows, texts):
        for word, count in Counter(terms(text)).items():
            bucket = int.from_bytes(blake2b(word.encode(), digest_size=4).digest(), "little")
            row[bucket % 1024] += 1 + np.log(count)
        row /= max(np.linalg.norm(row), 1e-9)
    return rows


class DocumentStore:
    def __init__(self, folder: Path):
        self.root = folder / "uploads"
        # A SHA-256 filename under a long Windows user profile can exceed MAX_PATH.
        if os.name == "nt":
            absolute = str(self.root.absolute())
            if len(absolute) + 82 >= 260 and not absolute.startswith("\\\\?\\"):
                self.root = Path("\\\\?\\UNC\\" + absolute[2:] if absolute.startswith("\\\\")
                                 else "\\\\?\\" + absolute)

    def _path(self, scope, uid):
        if scope not in SCOPES or not re.fullmatch("[0-9a-f]{64}", uid):
            raise ValueError("document")
        return self.root / scope / (uid + ".npz")

    def inventory(self):
        items = []
        for scope in SCOPES:
            for path in sorted((self.root / scope).glob("*.npz")):
                with np.load(path, allow_pickle=False) as data:
                    items.append(json.loads(str(data["metadata"])))
        return items

    def methods(self, meta, limit=5):
        """Rank only passages of the chosen paper. Keep the original page and chunk IDs."""
        with np.load(self._path(meta["scope"],meta["id"]), allow_pickle=False) as data:
            chunks = json.loads(str(data["chunks"]))
        ranked = []
        for c in chunks:
            score = 5*bool(re.search(r"研究方法|研究设计|数据分析|methodology|methods|procedure|data analysis",c["text"],re.I))
            score += len(set(re.findall(r"词频|语料|检验|词长|类符|标注|抽样|统计|frequency|corpus|annotat|word length|test|ttr|ngram",c["text"].lower())))
            if score:
                loc = (f"p. {c['page']} · " if c['page'] else "")+f"#{c['part']}"
                ranked.append((score,Evidence(f"{meta['id']}-{c['part']}",meta["scope"],meta["name"],
                                              "","",loc,c["text"])))
        return [e for _,e in sorted(ranked,key=lambda pair:-pair[0])[:limit]]

    def ingest(self, name, content, scope, size, overlap, encoder=None):
        uid = sha256(content).hexdigest()
        dest = self._path(scope, uid)
        if dest.exists():
            raise ValueError("duplicate")
        name = name.replace("\\", "/").split("/")[-1][:200]
        chunks = split_document(name, content, size, overlap)
        if encoder is None:
            vectors = hashed_vectors([c["text"] for c in chunks])
        else:
            vectors = np.vstack([encoder.encode([c["text"]])[0] for c in chunks]).astype("float32")
        if vectors.shape != (len(chunks), 1024) or not np.isfinite(vectors).all():
            raise ValueError("vectors")
        meta = {"id": uid, "name": name, "scope": scope, "count": len(chunks),
                "size": size, "overlap": overlap, "bytes": len(content),
                "model": REVISION if encoder else "hash", "dimensions": vectors.shape[1]}
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".tmp") as tmp:
            path = Path(tmp.name)
        try:
            with path.open("wb") as handle:
                np.savez_compressed(handle, metadata=json.dumps(meta, ensure_ascii=False),
                                    chunks=json.dumps(chunks, ensure_ascii=False), vectors=vectors)
            path.replace(dest)
        finally:
            path.unlink(missing_ok=True)
        return meta

    def delete(self, scope, uid):
        self._path(scope, uid).unlink(missing_ok=True)

    def search(self, question, encoder=None, limit=5, scopes=SCOPES, document_ids=None):
        requested = set(terms(question))
        if not requested:
            return []
        query = {}
        candidates = []
        for meta in self.inventory():
            if meta["scope"] not in scopes or (document_ids is not None and meta["id"] not in document_ids):
                continue
            with np.load(self._path(meta["scope"], meta["id"]), allow_pickle=False) as data:
                chunks = json.loads(str(data["chunks"]))
                key = meta["model"]
                if key not in query:
                    if key == "hash":
                        query[key] = hashed_vectors([question])[0]
                    elif encoder and key == REVISION:
                        query[key] = encoder.encode([question])[0]
                    else:
                        query[key] = None
                sims = data["vectors"] @ query[key] if query[key] is not None else np.zeros(len(chunks))
            for chunk, cosine in zip(chunks, sims):
                shared = requested.intersection(terms(chunk["text"]))
                coverage = len(shared) / len(requested)
                if not shared and (key == "hash" or cosine < 0.60):
                    continue
                if len(requested) > 4 and len(shared) == 1 and cosine < 0.47:
                    continue
                location = f"p. {chunk['page']} · " if chunk["page"] else ""
                part = chunk["part"]
                evidence = Evidence(
                    f"{meta['scope']}-{meta['id']}-{part}", meta["scope"], meta["name"],
                    "", "", location + f"#{part}", chunk["text"],
                )
                candidates.append((float(cosine) + coverage, evidence))
        return [e for _, e in sorted(candidates, key=lambda pair: -pair[0])[:limit]]
