"""Local bilingual lexical retrieval with an optional page-level semantic signal."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from . import KNOWLEDGE

# Small, inspectable bilingual expansion for questions asked in Chinese.
ALIASES = {
    "语料库语言学": "corpus linguistics", "词频": "frequency frequencies",
    "归一化": "normalized", "标准化": "normalized", "论文怎么设计": "research design",
    "关键词": "keywords keyword", "参照": "reference corpus", "语境": "concordance",
    "索引行": "concordance kwic", "上下文": "kwic concordance", "搭配": "collocation collocates",
    "共现": "collocates", "互信息": "mutual information", "对数似然": "log likelihood",
    "显著": "significance testing", "卡方": "chi-square", "抽样": "sampling",
    "代表性": "representativeness", "体裁": "genre", "历时": "diachronic",
    "研究设计": "research design", "论文设计": "research design hypothesis",
    "研究问题": "hypothesis operationalization", "操作化": "operationalization",
    "查全率": "recall", "查准率": "precision", "召回率": "recall", "标注": "annotation",
    "语用": "pragmatics", "语义": "semantics", "会话含": "implicature",
    "预设": "presupposition", "蕴涵": "entailment", "隐喻": "metaphor",
    "时态": "tense", "情态": "modality", "构词": "morphology", "语素": "morpheme",
    "词素": "morpheme", "语序": "word order", "儿童": "child", "回指": "anaphoric",
    "照应": "anaphoric", "类符": "type", "形符": "token", "词汇丰富": "type token ratio",
    "语域": "register", "分布": "distribution", "检索式": "retrieval precision",
    "统计学": "statistics", "显著性": "significance", "搭配指标": "association measures",
    "语音": "phonetics", "音系": "phonology", "词汇量": "lexical diversity",
}
STOP = set("and the what how why is are of a an or in it for please can you my to do i with "
           "use using which should about does on from than that this be as by at have show me "
           "如何 怎么 什么 为什 么是 需要 哪些 哪个 可以 帮我 解释 一下 是否 区别 一个 研究 方法 "
           "选择 分析 进行 请问 语料 料库 数据 我想 怎样 比较 论文 语言 学习 有什 是什".split())

# A card can point to a reviewed supporting passage, even with no shared script.
ANCHORS = {
    "corpus": "stefanowitsch2020-72-3", "wordlist": "stefanowitsch2020-370-1",
    "reference": "stefanowitsch2020-370-1", "kwic": "stefanowitsch2020-66-3",
    "sampling": "stefanowitsch2020-44-2", "precision": "stefanowitsch2020-127-2",
    "annotation": "stefanowitsch2020-136-3", "design": "stefanowitsch2020-93-2",
    "methods": "stefanowitsch2020-77-1", "association": "bhalla2019-3-2",
    "statistics": "stefanowitsch2020-193-1", "morphology": "stefanowitsch2020-332-2",
    "collocation-paper": "bhalla2019-1-1", "wordorder-paper": "sauermann2018-1-1",
    "anaphora-paper": "wampler2021-1-1", "collocation": "stefanowitsch2020-231-2",
}


def terms(value: str):
    for part in re.findall(r"[a-z]+[0-9]*(?:-[a-z]+)*|[\u4e00-\u9fff]+", value.casefold()):
        if part.isascii():
            if part not in STOP and len(part) >= 2:
                yield part
        else:
            for i in range(len(part) - 1):
                if part[i:i+2] not in STOP:
                    yield part[i:i+2]


@dataclass(frozen=True)
class Evidence:
    id: str
    kind: str
    title: str
    by: str
    url: str
    locator: str
    text: str
    tags: str = ""
    license: str = ""
    page_id: str = ""
    pdf: str = ""
    english_title: str = ""


def method_notes():
    papers = json.loads((KNOWLEDGE / "research-papers.json").read_bytes())
    for note in json.loads((KNOWLEDGE / "research-methods.json").read_bytes()):
        if "paper" in note:
            key = note["paper"]
            by = papers[key][1]
            url = f"https://aclanthology.org/{key}/"
        else:
            by, url = note["by"], note["url"]
        yield Evidence(note["id"], "方法笔记", note["title"], by, url, note["locator"],
                       note["text"], note["tags"], english_title=note["en"])


def focused_methods(question):
    """High-specificity matches for planning, without loading the full page index."""
    q = question.casefold()
    tokens = set(terms(q))
    matches = []
    for item in method_notes():
        keywords = item.tags.split()
        direct = [k for k in keywords if not k.isascii() and k in q]
        exact = tokens.intersection(keywords)
        strong = exact.intersection({"mattr","dp","tle","fce","xcomp","ccomp","parseme","icnale",
                                     "childes","talkbank","hedging","hedges","vmwe","checklist","dispersion"})
        if direct or strong or len(exact) >= 2:
            matches.append((sum(map(len, direct))+5*len(strong)+len(exact), item))
    return [item for _,item in sorted(matches, key=lambda v: -v[0])[:2]]


def planning_notes(folder, question):
    primary = focused_methods(question)
    if len(primary) >= 2:
        return primary
    q = question.casefold()
    tokens = set(terms(q))
    specific = {"kwic", "mi", "pmi", "logdice", "ttr", "coha", "coca", "clec", "bnc", "icle",
                "ud", "npn", "dative", "ditransitive", "extraposition", "passive", "collocations"}
    ranked = []
    for doc in load(folder, include_passages=False):
        if doc in primary:
            continue
        tags = set(doc.tags.split())
        hits = [x for x in tags if not x.isascii() and len(x) >= 3 and x in q]
        score = sum(map(len, hits)) + 4 * len(tags & tokens & specific)
        if doc.id == "existential" and re.search(r"there\s*\+?\s*(be|is|are)\b", q, re.ASCII):
            score += 5
        if score:
            ranked.append((score, doc))
    return (primary + [doc for _,doc in sorted(ranked, key=lambda item: -item[0])])[:2]


def load(folder: Path, include_passages=True):
    raw = (KNOWLEDGE / "sources.json").read_bytes()
    sources = {s["id"]: s for s in json.loads(raw)}
    notes = json.loads((KNOWLEDGE / "cards.json").read_bytes())
    references = notes["references"]
    for source in sources.values():
        references[source["id"]] = [source["by"], "https://doi.org/" + source["doi"]]
    for note in notes["cards"]:
        author, link = references[note["source"]]
        yield Evidence(
            note["id"], note["kind"], note["title"], author, link, note["locator"],
            note["text"], note["tags"],
        )
    for item in json.loads((KNOWLEDGE / "constructions.json").read_bytes()):
        yield Evidence(item["id"], "方法笔记", item["title"], item["by"], item["url"], item["locator"],
                       item["text"], item["tags"], english_title=item["en"])
    yield from method_notes()
    for item in json.loads((KNOWLEDGE / "annotation-guides.json").read_bytes()):
        yield Evidence(item["id"], "guide", item["title"][0], item["by"], item["url"], item["locator"],
                       item["guide"][0] + " " + " · ".join(item["labels"][0]), item["tags"], english_title=item["title"][1])
    if not include_passages:
        return
    path = folder / "passages.json"
    if not path.is_file():
        return
    data = json.loads(path.read_bytes())
    if data["manifest"] != sha256(raw).hexdigest():
        raise ValueError("文献清单已更新，请重新运行 python -m research.build。")
    for item in data["chunks"]:
        source = sources[item["source"]]
        page = item["page"]
        yield Evidence(
            item["id"], source["kind"], source["title"], source["by"],
            "https://doi.org/" + source["doi"],
            f"PDF 第 {page} 页 · {item['heading']}".rstrip(" ·"), item["text"],
            license=source["license"], page_id=item["id"].rsplit("-", 1)[0],
            pdf=source["pdf"] + f"#page={page}",
        )


class Library:
    def __init__(self, folder: Path):
        self.docs = list(load(folder))
        self.tf = []
        self.df = Counter()
        self.topics = set(terms(" ".join(ALIASES.values())))
        for doc in self.docs:
            context = doc.locator if doc.page_id else f"{doc.title} {doc.english_title} {doc.tags} {doc.tags}"
            self.topics.update(t for t in terms(context + " " + doc.title) if t.isascii())
            counts = Counter(terms(doc.text + " " + context))
            self.tf.append(counts)
            self.df.update(counts.keys())
        self.sizes = [sum(row.values()) for row in self.tf]
        self.avg = sum(self.sizes) / len(self.docs)
        self.pages = len({d.page_id for d in self.docs if d.page_id})
        self.position = {d.id: i for i, d in enumerate(self.docs)}

    def search(self, question, limit=5, vector_search=None):
        """Rank passages by BM25, reward exact tags, then fuse the two candidate lists."""
        question = question.strip().casefold()
        if not question or limit <= 0:
            return []
        direct = set(terms(question))
        expansion = set(terms(" ".join(v for k, v in ALIASES.items() if k in question)))
        # A word that occurs only inside a textbook example is weak evidence of the topic.
        if not expansion and not direct.intersection(self.topics) and not any(
            t in question for d in self.docs if d.tags for t in d.tags.split()
            if not t.isascii() and t not in STOP
        ):
            return []
        weights = {}
        for term in sorted(direct | expansion):
            if self.df[term]:
                idf = math.log(1 + (len(self.docs) - self.df[term] + 0.5) / (self.df[term] + 0.5))
                weights[term] = idf * (1 if term in direct else 0.65)
        scores = {}
        for i, (doc, row) in enumerate(zip(self.docs, self.tf)):
            normalizer = 1.2 * (0.25 + 0.75 * self.sizes[i] / self.avg)
            score = sum(w * row[k] * 2.2 / (row[k] + normalizer)
                        for k, w in weights.items() if k in row)
            exact = sum(1 for t in doc.tags.split()
                        if (t in direct if t.isascii() else t in question))
            if doc.tags and not exact and not direct.intersection(terms(doc.title + " " + doc.tags)):
                continue
            if score and (exact or any(k in row and self.df[k] < len(self.docs) * 0.35
                                       for k in weights)):
                scores[i] = score + exact * 6
        # Keep unrelated queries out of generation, even if a vector index always has a neighbour.
        if not scores:
            return []
        semantic = {}
        if vector_search:
            enriched = question + " " + " ".join(sorted(expansion))
            semantic = {key: rank for rank, (key, sim) in enumerate(vector_search(enriched))
                        if sim >= 0.43}
        order = sorted(scores, key=scores.get, reverse=True)
        ranked = {}
        for rank, i in enumerate(order):
            doc = self.docs[i]
            dense_rank = semantic.get(doc.page_id)
            ranked[i] = 1 / (12 + rank) + (0.70 / (12 + dense_rank) if dense_rank is not None else 0)
        # Keep a strongly matching Chinese method note first when available.
        anchor = None
        if self.docs[order[0]].tags:
            ranked[order[0]] += 0.10
            anchor = self.position.get(ANCHORS.get(self.docs[order[0]].id))
            if anchor is not None:
                ranked[anchor] = 0.15
                scores[anchor] = scores[order[0]]
        result = []
        seen = set()
        sources = Counter()
        best = self.docs[order[0]]
        named_guides = direct.intersection({"coca", "coha", "bnc", "bnc2014", "ccl", "bcc", "icle", "clec", "ud"})
        if best.tags:
            allowed = {self.docs[i].url for i in order if self.docs[i].tags
                       and scores[i] >= 0.30 * scores[order[0]]}
            if anchor is not None:
                allowed.add(self.docs[anchor].url)
        for i in sorted(ranked, key=ranked.get, reverse=True):
            doc = self.docs[i]
            key = doc.page_id or doc.id
            if key in seen or sources[doc.url] >= 2:
                continue
            if named_guides and doc.kind == "语料库指南" and not named_guides.intersection(doc.tags.split()):
                continue
            if best.tags and doc.page_id and doc.url not in allowed:
                if semantic.get(doc.page_id, 25) >= 4 or scores[i] < 0.1 * scores[order[0]]:
                    continue
            if doc.tags and scores[i] < 0.22 * scores[order[0]]:
                continue
            if doc.page_id and scores[i] < 0.045 * scores[order[0]] and doc.page_id not in semantic:
                continue
            result.append(doc)
            sources[doc.url] += 1
            seen.add(key)
            if len(result) == limit:
                break
        return result
