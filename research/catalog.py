"""Build a discovery-only OpenAlex catalog. Titles never enter the answer prompt."""

import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from . import data_dir

TOPICS = {
    "语料库语言学": "corpus linguistics",
    "学习者语料": "learner corpus",
    "搭配": "collocation",
    "关键词": "keyness",
    "语料设计": "corpus design",
    "频率与分布": "dispersion",
    "研究方法": "research methods",
    "语音与音系": "phonology",
    "形态学": "morphology",
    "句法": "syntax",
    "语义": "semantics",
    "语用": "pragmatics",
    "历时研究": "diachronic",
    "汉语语料": "Chinese corpus",
}


def discover(folder: Path, question: str, limit=3):
    """Return reading leads on request, separate from citable full-text evidence."""
    q = question.casefold()
    if not re.search(r"文献|论文|书目|参考书|综述|doi[.:/]|\b(papers?|reading|references?|literature|bibliography|articles?)\b", q):
        return []
    try:
        works = json.loads((folder / "catalog.json").read_bytes())["works"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    topics = {name for name, term in TOPICS.items() if name in q or term.casefold() in q}
    ignored = set("find list references reference about papers paper article articles literature suggest reading please studies".split())
    words = set(re.findall(r"[a-z]{4,}", q)) - ignored
    matches = []
    for work in works:
        if not re.fullmatch(r"https://doi\.org/10\.\d{4,9}/\S+", work["doi"]):
            continue
        text = (work["title"] + " " + work["by"]).casefold()
        score = 3 * len(topics.intersection(work["topics"])) + len(words.intersection(re.findall("[a-z]+", text)))
        if work["doi"].casefold().split("doi.org/")[1] in q:
            score += 100
        if score:
            matches.append((score, work))
    return [work for _, work in sorted(matches, key=lambda pair: -pair[0])[:limit]]


def fetch(topic: str):
    query = urlencode({
        "filter": "primary_topic.subfield.id:1203|3310,has_doi:true,title.search:" + topic,
        "per_page": 100, "sort": "cited_by_count:desc",
        "select": "id,title,publication_year,authorships,doi,open_access",
    })
    for attempt in range(4):
        try:
            with urlopen("https://api.openalex.org/works?" + query, timeout=45) as response:
                results = json.load(response)["results"]
            break
        except (OSError, json.JSONDecodeError) as exc:
            if getattr(exc, "code", None) in (400, 401, 403, 429) or attempt == 3:
                raise
            time.sleep(2 ** attempt)
    rows = []
    for work in results:
        doi = work.get("doi") or ""
        if not work.get("title") or not re.fullmatch(r"https://doi\.org/10\.\d{4,9}/\S+", doi):
            continue
        authors = [a["author"]["display_name"] or "" for a in work["authorships"]]
        rows.append({
            "title": work["title"], "doi": doi, "year": work["publication_year"],
            "by": ", ".join(authors[:4]) + (" et al." if len(authors) > 4 else ""),
            "oa": work["open_access"]["is_oa"], "openalex": work["id"],
        })
    return rows


def build(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / "catalog.json"
    records = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(fetch, TOPICS.values()))
    for label, rows in zip(TOPICS, groups):
        print(label, len(rows), flush=True)
        for row in rows:
            record = records.setdefault(row["doi"].casefold(), dict(row, topics=[]))
            record["topics"].append(label)
    if not records:
        raise ValueError("OpenAlex returned no results. Existing catalog preserved.")
    data = {"date": date.today().isoformat(), "source": "OpenAlex CC0",
            "works": list(records.values())}
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(dest)
    print("Unique DOIs:", len(records), "OA:", Counter(x["oa"] for x in records.values()))


if __name__ == "__main__":
    build(data_dir())
