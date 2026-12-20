"""Optional, offline multilingual PDF search. No external embedding API."""

from hashlib import sha256
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import time

from .build import digest, ensure_file

REVISION = "4de13258303883538bd53b696b452bf8099f0858"
BASE = f"https://huggingface.co/Xenova/bge-m3/resolve/{REVISION}/"
MAPPED_DIGEST = "947eb088cad1fe3e0bf259c59b4eef139c615656ae58ca3f433cbe18ce2f6719"
FILES = {
    "tokenizer.json": "6710678b12670bc442b99edc952c4d996ae309a7020c1fa0096dd245c2faf790",
    "onnx/model_quantized.onnx": "0826f8c1ab9edf1801db86c61919d4d108e8bfc0b809ec823ad366882ff0b77d",
}


class Encoder:
    def __init__(self, folder: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model = folder / "bge-m3"
        self.tokenizer = Tokenizer.from_file(str(model / "tokenizer.json"))
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        self.tokenizer.enable_truncation(max_length=384)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = min(os.cpu_count() or 2, 6)
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        weights = model / "model_quantized.onnx"
        mapped = model / "mapped.onnx"
        if mapped.is_file():
            if digest(mapped) != MAPPED_DIGEST:
                raise ValueError("Unexpected memory-mapped model header")
            weights = mapped
            opts.enable_cpu_mem_arena = False
            opts.enable_mem_pattern = False
            opts.add_session_config_entry("session.disable_prepacking", "1")
        self.session = ort.InferenceSession(
            str(weights), opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts):
        import numpy as np

        batch = self.tokenizer.encode_batch(texts)
        if any(t.overflowing for t in batch):
            # Long uploaded chunks, particularly Chinese text, can span several
            # encoder windows. Include every window without raising peak memory.
            result = []
            for item in batch:
                windows = [item, *item.overflowing]
                pooled = np.mean([self._embed([window])[0] for window in windows], axis=0)
                result.append(pooled / max(np.linalg.norm(pooled), 1e-12))
            return np.stack(result)
        return self._embed(batch)

    def _embed(self, batch):
        import numpy as np

        inputs = {
            "input_ids": np.array([t.ids for t in batch], dtype=np.int64),
            "attention_mask": np.array([t.attention_mask for t in batch], dtype=np.int64),
        }
        hidden = self.session.run(None, inputs)[0]
        cls = hidden[:, 0, :]
        return cls / np.linalg.norm(cls, axis=1, keepdims=True).clip(min=1e-12)


def collection_id(folder):
    fingerprint = digest(folder / "passages.json") + REVISION + ":page-1"
    return "bge-" + sha256(fingerprint.encode()).hexdigest()[:20]


def database(folder):
    import chromadb
    from chromadb.config import Settings

    return chromadb.PersistentClient(
        path=str(folder / "chroma"), settings=Settings(anonymized_telemetry=False)
    )


def page_descriptors(passages):
    """Represent each page by its section, opening and distinctive recurring words."""
    pages = defaultdict(list)
    for passage in passages:
        pages[passage["id"].rsplit("-", 1)[0]].append(passage)
    counts = {}
    df = Counter()
    for key, items in pages.items():
        text = " ".join(item["text"] for item in items)
        counts[key] = Counter(re.findall("[a-z]{4,}", text.lower()))
        df.update(counts[key].keys())
    for key, items in pages.items():
        counts_here = counts[key]
        terms = sorted(counts_here, key=lambda w: -counts_here[w] ** 2 / (df[w] + 5))
        first = items[0]
        yield {"id": key, "text": f"{first['heading']} {first['text'][:230]} … {' '.join(terms[:16])}"}


def index_passages(folder, download, low_memory=False):
    for name, checksum in FILES.items():
        ensure_file(folder / "bge-m3" / Path(name).name, BASE + name, checksum, download)
    if low_memory:
        from .mapped import prepare

        prepare(folder)
    import numpy as np

    name = collection_id(folder)
    chunks = json.loads((folder / "passages.json").read_text("utf-8"))["chunks"]
    passages = list(page_descriptors(chunks))
    del chunks
    # Checkpoint every page. Release the encoder before loading the database on small laptops.
    cache = folder / (name + ".npy")
    matrix = np.lib.format.open_memmap(
        cache, mode="r+" if cache.exists() else "w+", dtype="float32", shape=(len(passages), 1024)
    )
    todo = [i for i, row in enumerate(matrix) if not np.isclose(np.linalg.norm(row), 1.0)]
    print(f"{name}: {len(todo)} new / {len(passages)} pages", flush=True)
    start = time.monotonic()
    if todo:
        encoder = Encoder(folder)
        for offset, i in enumerate(todo, 1):
            matrix[i] = encoder.encode([passages[i]["text"]])[0]
            if offset % 32 == 0 or offset == len(todo):
                matrix.flush()
                print(f"{offset}/{len(todo)} · {time.monotonic() - start:.1f}s", flush=True)
        del encoder
    collection = database(folder).get_or_create_collection(
        name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
    )
    for start in range(0, len(passages), 1000):
        collection.upsert(
            ids=[p["id"] for p in passages[start:start + 1000]],
            embeddings=matrix[start:start + 1000].tolist(),
        )
    if collection.count() != len(passages):
        raise ValueError("Vector count mismatch")
    marker = folder / "vectors.tmp"
    marker.write_text(name, encoding="utf-8")
    marker.replace(folder / "vectors.ready")


def ready(folder: Path) -> bool:
    marker = folder / "vectors.ready"
    return (marker.is_file() and (folder / "passages.json").is_file()
            and marker.read_text("utf-8") == collection_id(folder))


class VectorSearch:
    def __init__(self, folder, encoder=None):
        if not ready(folder):
            raise ValueError("Vector index does not match the current documents.")
        self.collection = database(folder).get_collection(
            collection_id(folder), embedding_function=None
        )
        self.encoder = encoder or Encoder(folder)

    def __call__(self, question):
        result = self.collection.query(
            query_embeddings=self.encoder.encode([question]).tolist(),
            n_results=min(24, self.collection.count()), include=["distances"],
        )
        return [(key, 1 - dist) for key, dist in zip(result["ids"][0], result["distances"][0])]
