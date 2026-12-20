"""Bounded sentence-local pattern matching. No model-generated Python or regex."""
from dataclasses import dataclass
from functools import lru_cache
import re

import pandas as pd

from .preprocessing import token_spans


FORMS = {
    "BE": frozenset("be am is are was were been being".split()),
    "HAVE": frozenset("have has had having".split()),
    "DO": frozenset("do does did done doing".split()),
}
POS = {
    "VERB": ("VB",), "NOUN": ("NN",), "ADJ": ("JJ",), "ADV": ("RB",),
    "PRON": ("PRP", "WP"), "DET": ("DT", "PDT", "WDT", "PRP$"),
    "COMP": ("JJR", "RBR"), "PREP": ("IN", "TO"), "MODAL": ("MD",),
    "MOD": ("DT", "PDT", "WDT", "PRP$", "JJ", "RB", "CD"),
    **{t: (t,) for t in ("VBN", "VBG", "VBD", "VBP", "VBZ", "EX", "CD", "TO")},
}
SPECIAL = set(POS) | set(FORMS) | {"ANY", "VB"}
COLUMNS = ["hit", "match", "sentence", "document", "page", "token_position", "verdict", "reason", "match_start"]
RESULT_COLUMNS = COLUMNS + ["rule", "first", "last", "length", "between", "category"]


def compile_pattern(value):
    """Fixed words, alternatives, optional tokens, and up to three bounded gaps."""
    if value == "SENTENCE":
        return []
    items = value.strip().split()
    if not 1 <= len(items) <= 20 or len(value) > 300:
        raise ValueError("pattern")
    result, required, gaps = [], 0, 0
    for item in items:
        if item in ("*", "+"):
            gaps += 1
            result.append(((), int(item == "+"), 12))
            continue
        repeat = re.fullmatch(r"(.+)\{(\d{1,2}),(\d{1,2})\}", item)
        if repeat:
            item, low, high = repeat[1], int(repeat[2]), int(repeat[3])
            if not 0 <= low <= high <= 12 or not high:
                raise ValueError("pattern")
        else:
            low, high = int(not item.endswith("?")), 1
            item = item.removesuffix("?")
        words = item.split("|")
        if len(words) > 16 or not all(re.fullmatch(r"[a-zA-Z0-9]+(?:['’\-][a-zA-Z0-9]+)*", w) for w in words):
            raise ValueError("pattern")
        if low and "ANY" not in words:
            required += 1
        result.append((tuple(words), low, high))
    if gaps > 3 or not required or not result[0][0] or not result[-1][0]:
        raise ValueError("pattern")
    return result


def matches(word, tag, value):
    if value == "ANY":
        return True
    if value in FORMS:
        return word in FORMS[value]
    if value == "VB":
        return tag == "VB"
    if value in POS:
        return tag.startswith(POS[value])
    return word == value.casefold().replace("’", "'")


@lru_cache(maxsize=1)
def tagger():
    import nltk
    from research import data_dir
    directory = str(data_dir() / "nltk")
    if directory not in nltk.data.path:
        nltk.data.path.insert(0, directory)
    try:
        return nltk.tag.PerceptronTagger()
    except LookupError:
        raise ValueError("tagger") from None


def occurrences(tokens, pattern):
    """Choose the shortest valid end at each starting position. Overlaps are retained."""
    if not pattern:
        yield 0, len(tokens)
        return
    words = [t.text.casefold().replace("’", "'") for t in tokens]
    tagged = any(v in POS or v == "VB" for choices, _, _ in pattern for v in choices)
    tags = [t for _, t in tagger().tag([s.text for s in tokens])] if tagged else [""] * len(words)
    for start in range(len(words)):
        ends = {start}
        for choices, low, high in pattern:
            if not choices:
                ends = {j for i in ends for j in range(i+low, min(len(words), i+high)+1)}
            else:
                new = set(ends) if not low else set()
                for i in ends:
                    for j in range(i, min(len(words), i+high)):
                        if not any(matches(words[j], tags[j], v) for v in choices):
                            break
                        if j-i+1 >= low:
                            new.add(j+1)
                ends = new
            if not ends:
                break
        if ends:
            yield start, min(ends)


@dataclass
class Candidates:
    table: pd.DataFrame
    sizes: dict

    def summary(self):
        def row(name, size, rows):
            yes = int(rows.verdict.isin(["keep", "modelKeep"]).sum())
            no = int(rows.verdict.isin(["drop", "modelDrop"]).sum())
            return dict(document=name, tokens=size, candidates=len(rows), included=yes, excluded=no,
                        pending=len(rows)-yes-no, pmw=len(rows)*1e6/size if size else None,
                        reviewed_pmw=yes*1e6/size if size and yes+no == len(rows) else None)
        return [row("", sum(self.sizes.values()), self.table)] + [
            row(name, n, self.table[self.table.document == name]) for name, n in self.sizes.items()
        ]


def _sentences(sections, config):
    for name, page, text in sections:
        for part in re.finditer(r"(?:[^.!?。！？\n]|\.(?=\d))+[.!?。！？]*", text):
            sentence = part.group().strip()
            tokens = token_spans(sentence, config)
            if tokens:
                yield name, page, sentence, tokens


def search(sections, pattern, config, alternatives=(), program=None):
    rules = [(value, compile_pattern(value)) for value in (pattern, *alternatives)] if not program else []
    custom = None
    if program:
        from .programs import run_checked
        batch = []
        for _, _, _, tokens in _sentences(sections, config):
            words = [t.text for t in tokens]
            tags = [t for _, t in tagger().tag(words)] if program.tagged else []
            batch.append(([x.casefold() for x in words], tags))
        custom = iter(run_checked(program, batch, "construction"))
    rows, sizes = [], {}
    for name, page, sentence, tokens in _sentences(sections, config):
        offset = sizes.get(name, 0)
        matches_by_rule = ([("CUSTOM", sorted(next(custom)))] if custom is not None else
                           [(rule, occurrences(tokens, compiled)) for rule, compiled in rules])
        seen = set()
        for rule, spans in matches_by_rule:
            for start, end in spans:
                if (start, end) in seen:
                    continue
                seen.add((start, end))
                left, right = tokens[start].start, tokens[end-1].end
                context = sentence[max(0, left-240):right+240]
                rows.append([len(rows)+1, sentence[left:right], context, name, page or "",
                             offset+start+1, "pending", "", min(left, 240), rule,
                             tokens[start].text.casefold(), tokens[end-1].text.casefold(),
                             end-start, max(0, end-start-2), ""])
        sizes[name] = offset+len(tokens)
    return Candidates(pd.DataFrame(rows, columns=RESULT_COLUMNS), sizes)
