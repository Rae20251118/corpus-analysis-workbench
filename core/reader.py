"""Locate occurrences in the exact prepared text used by each analysis."""
from .preprocessing import token_spans


def locate(documents, config, term, *, document="", position=0, case_sensitive=False):
    if not isinstance(term, str) or not 0 < len(term) <= 300 or not isinstance(position, int):
        raise ValueError("format")
    compare = (lambda value: value) if case_sensitive else str.casefold
    matches, selected, offset = [], None, 0
    for name, text in documents:
        ranges, focus = [], None
        spans = token_spans(text, config)
        for index, span in enumerate(spans, 1):
            if compare(span.text) != compare(term):
                continue
            if position and (name == document and index == position or not document and offset+index == position):
                focus = len(ranges)
            ranges.append((span.start, span.end))
        if ranges:
            matches.append({"name": name, "count": len(ranges)})
            if selected is None or name == document or focus is not None:
                selected = {"name": name, "text": text, "ranges": ranges, "index": focus or 0}
        if position and not document:
            offset += len(spans)
    if selected is None:
        raise ValueError("stale")
    return {**selected, "documents": matches, "term": term, "exact": case_sensitive}
