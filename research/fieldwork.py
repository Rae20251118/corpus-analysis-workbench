"""Pinned corpus research. Keep publisher data outside the personal upload collections."""
from dataclasses import replace
import json
import re
from . import data_dir, KNOWLEDGE
from .build import ensure_file
from .documents import DocumentStore
from .vectors import Encoder

PAPERS = {
    **json.loads((KNOWLEDGE / "research-papers.json").read_bytes()),
    "2024.law-1.2": (
        "Annotation Scheme for English Argument Structure Constructions Treebank",
        "Hakyung Sung & Kristopher Kyle (2024)",
        "cd27a5ca7666e73eace37521b0aa0b0d1426c19eec94483266f8e34f87aca713"),
    "2025.conll-1.24": (
        "Construction Identification and Disambiguation Using BERT: A Case Study of NPN",
        "Wesley Scivetti & Nathan Schneider (2025)",
        "1281a9044d8858afa07e55c32cb951f9f05f33fb6ab0ebe5fa1dd7355dd7b564"),
}


def build(folder):
    store = DocumentStore(folder/"fieldwork")
    indexed = {r["id"] for r in store.inventory()}
    encoder = None
    for key, (_, _, digest) in PAPERS.items():
        if digest in indexed:
            continue
        path = folder / "pdf" / (key+".pdf")
        ensure_file(path, f"https://aclanthology.org/{key}.pdf", digest, True)
        encoder = encoder or Encoder(folder)
        record = store.ingest(path.name, path.read_bytes(), "supplements", 850, 90, encoder)
        print(key, record["count"], flush=True)


def search(folder, question, encoder=None, limit=2, focus=()):
    store = DocumentStore(folder/"fieldwork")
    grouped = []
    for note in focus:
        key = note.url.rstrip("/").rsplit("/", 1)[-1]
        if key in PAPERS:
            query = " ".join(w for w in note.tags.split() if w.isascii()) + " " + question
            grouped += store.search(query, encoder, limit=1, document_ids={PAPERS[key][2]})
    prefix = ""
    if any(k in question.casefold() for k in ("构式", "句型", "句法", "双宾", "there be", "存现句")):
        prefix = "English argument structure construction identification annotation "
    if any(k in question.casefold() for k in ("歧义", "消歧", "名介名", "假阳性")):
        prefix = "NPN construction disambiguation distractors "
    results = []
    for item in grouped or store.search(prefix + question, encoder, limit=limit):
        key = item.title.removesuffix(".pdf")
        if key not in PAPERS:
            continue
        title, by, digest = PAPERS[key]
        if not item.id.startswith("supplements-"+digest+"-"):
            continue
        page = re.match(r"p\. (\d+)", item.locator)
        url = "https://aclanthology.org/" + key
        results.append(replace(item, title=title, kind="研究论文", by=by, page_id=item.id,
                               url=url+"/", pdf=url+".pdf#page="+page[1] if page else "",
                               license="CC BY 4.0"))
    return results[:limit]


if __name__ == "__main__":
    build(data_dir())
