"""Local, reversible extraction and cleanup of research materials."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from struct import unpack_from
from threading import Lock
from zipfile import ZipFile

MAX_BYTES = 20 * 1024 * 1024
PDF_LOCK, OCR_LOCK = Lock(), Lock()
IMAGES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
CONTROL = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\u200b\ufeff]")
NUMBER = re.compile(r"(?i)[–—\- ]*(?:page\s*)?\d{1,5}(?:\s*(?:of|/)\s*\d{1,5})?[–—\- ]*")
MAX_CHARS = 8_000_000


def decode_text(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if b"\0" in data:
        if data.count(b"\0") > len(data) // 5:
            return data.decode("utf-16-le" if data[1::2].count(0) > data[::2].count(0) else "utf-16-be")
        raise ValueError("format")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Short Simplified Chinese headers can be ambiguous between Big5 and GBK.
        # Prefer the local GB18030 encoding when it contains a run of Han text.
        try:
            gb = data.decode("gb18030")
            if re.search(r"[\u4e00-\u9fff]{2,}", gb):
                return gb
        except UnicodeDecodeError:
            pass
        from charset_normalizer import from_bytes
        result = from_bytes(data, cp_isolation=["cp1252", "gb18030", "big5", "latin_1"]).best()
        return str(result) if result is not None else data.decode("cp1252")


def old_word(data):
    """Read the main story from a Word 97–2003 CLX piece table without running Word."""
    import olefile
    with olefile.OleFileIO(BytesIO(data)) as file:
        doc = file.openstream("WordDocument").read()
        flags = unpack_from("<H", doc, 10)[0]
        if flags & 0x100:
            raise ValueError("encrypted")
        size = unpack_from("<I", doc, 76)[0]
        start, length = unpack_from("<II", doc, 0x1A2)
        table = file.openstream("1Table" if flags & 0x200 else "0Table")
        table.seek(start)
        clx = table.read(length)
        i = 0
        while clx[i] == 1:
            i += 3 + unpack_from("<H", clx, i + 1)[0]
        if clx[i] != 2:
            raise ValueError("format")
        n = (unpack_from("<I", clx, i + 1)[0] - 4) // 12
        if not 0 < n <= 300_000 or size > MAX_CHARS:
            raise ValueError("size")
        cp = unpack_from(f"<{n+1}I", clx, i + 5)
        parts = []
        for j in range(n):
            if cp[j] >= size:
                break
            offset = unpack_from("<I", clx, i + 5 + 4*(n+1) + 8*j + 2)[0]
            ascii_piece = offset & 0x40000000
            pos = (offset & 0x3fffffff) // (2 if ascii_piece else 1)
            count = min(cp[j+1], size) - cp[j]
            if count < 0 or pos + count * (1 if ascii_piece else 2) > len(doc):
                raise ValueError("format")
            raw = doc[pos:pos+count*(1 if ascii_piece else 2)]
            parts.append(raw.decode("cp1252" if ascii_piece else "utf-16-le", errors="replace"))
        text = re.sub(r"\x13[^\x14\x15]*(?:\x14|\x15)", "", "".join(parts))
        return text.replace("\x07", "\t").replace("\x0b", "\n").replace("\r", "\n")


@lru_cache(maxsize=1)
def reader():
    from rapidocr import RapidOCR
    return RapidOCR(params={"Global.log_level": "error",
                            "EngineConfig.onnxruntime.intra_op_num_threads": 2,
                            "EngineConfig.onnxruntime.inter_op_num_threads": 1})


def recognize(image):
    from PIL import ImageOps
    if image.width * image.height > 36_000_000:
        raise ValueError("size")
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2600, 2600))
    with OCR_LOCK:
        result = reader()(image)
    return "\n".join(result.txts or ())


def extract(name, data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("size")
    kind = Path(name).suffix.casefold()
    if kind == ".pdf":
        import pypdfium2 as pdfium
        with PDF_LOCK, pdfium.PdfDocument(data) as pdf:
            if len(pdf) > 1600:
                raise ValueError("size")
            for i in range(len(pdf)):
                page = pdf[i]
                try:
                    tp = page.get_textpage()
                    try:
                        text = tp.get_text_bounded()
                    finally:
                        tp.close()
                    ocr = len(re.findall(r"\w",text)) < 8 or text.count("\ufffd") > len(text)*.05
                    if ocr:
                        scale = min(3, 2400/max(*page.get_size(), 1))
                        bitmap = page.render(scale=scale)
                        try:
                            recognized = recognize(bitmap.to_pil())
                        finally:
                            bitmap.close()
                        text = recognized or text
                    yield i+1, text, ocr
                finally:
                    page.close()
    elif kind in IMAGES:
        from PIL import Image, ImageSequence
        with Image.open(BytesIO(data)) as image:
            for i, frame in enumerate(ImageSequence.Iterator(image), 1):
                if i > 250:
                    raise ValueError("size")
                yield i, recognize(frame), True
    elif kind in {".doc", ".docx"} and data.startswith(b"PK"):
        from docx import Document
        from docx.table import Table
        with ZipFile(BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > 100*1024*1024:
                raise ValueError("size")
        doc = Document(BytesIO(data))
        blocks = []
        for block in doc.iter_inner_content():
            if isinstance(block, Table):
                blocks.extend("\t".join(c.text for c in row.cells) for row in block.rows)
            else:
                blocks.append(block.text)
        if any(s.strip() for s in blocks):
            yield 0, "\n\n".join(blocks), False
        else:
            from PIL import Image
            for i, shape in enumerate(doc.inline_shapes, 1):
                refs = shape._inline.xpath(".//a:blip/@r:embed")
                if refs:
                    with Image.open(BytesIO(doc.part.related_parts[refs[0]].blob)) as image:
                        yield i, recognize(image), True
    elif kind == ".doc":
        yield 0, old_word(data), False
    elif kind in {".txt", ".md"}:
        yield 0, decode_text(data), False
    else:
        raise ValueError("format")


@dataclass
class Material:
    name: str
    digest: str
    pages: list
    changes: dict
    scanned: int
    blank: int
    cleaned: bool = True

    def sections(self):
        return [(self.name, page, clean if self.cleaned else raw) for page, raw, clean in self.pages]

    @property
    def text(self):
        return "\n\n".join(s[2] for s in self.sections())

    def preview(self):
        return dict(name=self.name, id=self.digest, changes=self.changes, scanned=self.scanned,
                    blank=self.blank, cleaned=self.cleaned, pages=len(self.pages),
                    before="\n\n".join(x[1] for x in self.pages)[:1000],
                    after="\n\n".join(x[2] for x in self.pages)[:1000])


def prepare(name, data):
    pages, length, scanned = [], 0, 0
    for page, raw, ocr in extract(name, data):
        length += len(raw)
        if length > MAX_CHARS:
            raise ValueError("size")
        scanned += int(ocr)
        pages.append((page, raw.replace("\r\n", "\n").replace("\r", "\n")))
    if not any(re.search(r"\w", s) for _, s in pages):
        raise ValueError("noText")
    layout = name.lower().endswith(".pdf") or bool(scanned)
    edges = [Counter(), Counter()]
    parsed = []
    changes = Counter()
    for _, raw in pages:
        text, count = CONTROL.subn("", raw)
        changes["artifacts"] += count
        text = text.replace("\u00ad\n", "").replace("\u00ad", "")
        text = text.translate(str.maketrans({"ﬁ":"fi","ﬂ":"fl","ﬀ":"ff","ﬃ":"ffi","ﬄ":"ffl"}))
        lines = [re.sub(r"[^\S\n]+", " ", line).strip() for line in text.strip().split("\n")]
        if len(lines) >= 3 and layout:
            for side in (0, -1):
                edges[side][lines[side]] += 1
        parsed.append(lines)
    out = []
    for (page, raw), lines in zip(pages, parsed):
        if layout and len(lines) >= 3:
            for side in (0, -1):
                line = lines[side]
                if line and (NUMBER.fullmatch(line) or (
                        len(line) < 100 and edges[side][line] >= max(3, len(pages)*.6))):
                    lines[side] = ""
                    changes["margins"] += 1
        text = "\n".join(lines).strip()
        if layout:
            text, count = re.subn(r"(?<=[a-z])-\n(?=[a-z])", "", text)
            changes["hyphens"] += count
            text, count = re.subn(r"(?<![.!?;:\n])\n(?!\n)", " ", text)
            changes["wraps"] += count
        text = re.sub(r"\n{3,}", "\n\n", text)
        if len(text) != len(raw):
            changes["spacing"] += 1
        out.append((page,raw,text))
    return Material(name, sha256(data).hexdigest(), out, dict(+changes), scanned,
                    sum(not s.strip() for _,_,s in out))
