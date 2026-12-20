from hashlib import sha256
import json
import re

import pytest

from research import KNOWLEDGE
from research.documents import DocumentStore
from research.fieldwork import PAPERS, search
from research.retrieval import Library, focused_methods, method_notes, planning_notes
from research.workbench import Workbench


def test_links_and_pinned_documents(tmp_path):
    library = Library(tmp_path)
    assert len(library.docs) == len(library.position)
    manifest = json.loads((KNOWLEDGE / "research-papers.json").read_bytes())
    assert len({d[2] for d in PAPERS.values()}) == len(PAPERS)
    links = {e.url for e in method_notes()}
    for key,(title,author,digest) in manifest.items():
        assert title and author and re.fullmatch(r"[a-f0-9]{64}",digest)
        assert f"https://aclanthology.org/{key}/" in links
    assert not focused_methods("汽车换轮胎") and not focused_methods("统计词频")
    assert planning_notes(tmp_path,"统计 there be 构式")[0].id == "existential"
    assert planning_notes(tmp_path,"帮我按每百万词计算标准化频率")[0].id == "normalize"


@pytest.mark.parametrize("query,expected", [
    ("比较两组词汇多样性时如何控制文本长度", "length-bias"),
    ("什么是 MATTR", "mattr"), ("如何解释 DP 离散度", "dispersion"),
    ("怎么复核不连续短语", "discontinuous"), ("标注作者立场", "certainty"),
    ("怎样处理标注分歧", "adjudication"), ("ICNALE 的题目控制", "icnale"),
    ("儿童语言的 CHILDES", "childes"), ("xcomp 和 ccomp", "complements"),
    ("PARSEME light verb constructions", "parseme"), ("分析词义分布", "sense-distribution"),
    ("偏误率可以用哪些分母", "error-denominator"), ("学习者树库", "learner-ud"),
])
def test_focused_grounding(tmp_path,query,expected):
    assert expected in {d.id for d in focused_methods(query)}
    assert expected in {d.id for d in Library(tmp_path).search(query)}


def test_planning_retrieves_page_from_the_requested_paper_only(tmp_path,monkeypatch):
    text = b"Light verb constructions and verbal multiword expressions in PARSEME."
    source = "2023.mwe-1.6"
    monkeypatch.setitem(PAPERS,source,("Multiword study","Author",sha256(text).hexdigest()))
    store = DocumentStore(tmp_path/"fieldwork")
    monkeypatch.setattr("research.documents.pages",lambda name,data:[(3,data.decode())])
    store.ingest(source+".pdf",text,"supplements",400,20)
    store.ingest("unrelated.pdf",text+b" verb", "supplements",400,20)
    query = "帮我提取轻动词结构"
    found = search(tmp_path,query,focus=focused_methods(query))
    assert len(found)==1 and found[0].pdf.endswith(".pdf#page=3")
    w=Workbench(tmp_path)
    w.client=object()
    hits=w.retrieve(query)
    assert hits[0].id=="parseme" and hits[1].title=="Multiword study"
