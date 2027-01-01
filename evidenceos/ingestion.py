"""Multi-format ingestion with provenance, hashing, dedupe and versioning."""
import csv, hashlib, io, re, uuid, datetime
from html.parser import HTMLParser
from .models import Document, Segment
from .chunking import chunk_segments

SUPPORTED = {".txt", ".md", ".csv", ".html", ".htm", ".docx", ".xlsx", ".pdf", ".png", ".jpg", ".jpeg"}

class IngestionError(ValueError):
    pass

class _HTML(HTMLParser):
    def __init__(self):
        super().__init__(); self.segments = []; self._tag = None; self._buf = []
        self._heading = ""; self._row = []; self._in_table = False
    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "p", "li", "title"): self._tag = tag; self._buf = []
        if tag == "table": self._in_table = True
        if tag == "tr": self._row = []
        if tag in ("td", "th"): self._tag = "cell"; self._buf = []
        if tag == "img":
            alt = dict(attrs).get("alt", "")
            self.segments.append(Segment(text=f"[image: {alt}]" if alt else "[image]",
                                         heading=self._heading, kind="image",
                                         metadata={"alt": alt, "src": dict(attrs).get("src", "")}))
    def handle_data(self, data):
        if self._tag: self._buf.append(data)
    def handle_endtag(self, tag):
        text = " ".join("".join(self._buf).split())
        if tag in ("h1", "h2", "h3", "title") and text:
            self._heading = text
            self.segments.append(Segment(text=text, heading=text, kind="heading"))
        elif tag in ("p", "li") and text:
            self.segments.append(Segment(text=text, heading=self._heading))
        elif tag in ("td", "th") and text:
            self._row.append(text)
        elif tag == "tr" and self._row:
            self.segments.append(Segment(text=" | ".join(self._row), heading=self._heading, kind="table"))
            self._row = []
        if tag == "table": self._in_table = False
        self._tag = None; self._buf = []

def parse(filename: str, data: bytes) -> list[Segment]:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED:
        raise IngestionError(f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED)}")
    if ext in (".txt", ".md"):
        return _parse_text(data.decode("utf-8", errors="replace"), markdown=(ext == ".md"))
    if ext == ".csv":
        rows = list(csv.reader(io.StringIO(data.decode("utf-8", errors="replace"))))
        if not rows: return []
        header = rows[0]
        segs = [Segment(text=" | ".join(header), heading="Table header", kind="table")]
        for r in rows[1:]:
            pairs = "; ".join(f"{h}: {v}" for h, v in zip(header, r))
            segs.append(Segment(text=pairs, heading="Table row", kind="table"))
        return segs
    if ext in (".html", ".htm"):
        p = _HTML(); p.feed(data.decode("utf-8", errors="replace")); return p.segments
    if ext == ".docx":
        try:
            import docx
        except ImportError:
            raise IngestionError("python-docx not installed; cannot parse DOCX")
        d = docx.Document(io.BytesIO(data)); segs = []; heading = ""
        for para in d.paragraphs:
            t = para.text.strip()
            if not t: continue
            if para.style and para.style.name.lower().startswith("heading"):
                heading = t; segs.append(Segment(text=t, heading=t, kind="heading"))
            else:
                segs.append(Segment(text=t, heading=heading))
        for table in d.tables:
            for row in table.rows:
                segs.append(Segment(text=" | ".join(c.text.strip() for c in row.cells),
                                    heading=heading, kind="table"))
        return segs
    if ext == ".xlsx":
        try:
            import openpyxl
        except ImportError:
            raise IngestionError("openpyxl not installed; cannot parse XLSX")
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        segs = []
        for ws in wb.worksheets:
            rows = [[("" if c is None else str(c)) for c in row] for row in ws.iter_rows(values_only=True)]
            rows = [r for r in rows if any(r)]
            if not rows: continue
            header = rows[0]
            segs.append(Segment(text=" | ".join(header), heading=f"Sheet {ws.title}", kind="table"))
            for r in rows[1:]:
                segs.append(Segment(text="; ".join(f"{h}: {v}" for h, v in zip(header, r)),
                                    heading=f"Sheet {ws.title}", kind="table"))
        return segs
    if ext == ".pdf":
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise IngestionError("PyMuPDF not installed; cannot parse PDF (pip install PyMuPDF)")
        doc = fitz.open(stream=data, filetype="pdf"); segs = []
        for i, page in enumerate(doc, start=1):
            text = page.get_text().strip()
            heading = ""
            for block in text.split("\n\n"):
                block = block.strip()
                if not block: continue
                first = block.split("\n")[0]
                if len(first) < 80 and first.isupper() or re.match(r"^\d+(\.\d+)*\s+[A-Z]", first):
                    heading = first
                segs.append(Segment(text=block.replace("\n", " "), heading=heading, page=i))
            # tables (PyMuPDF >=1.23 find_tables)
            try:
                for table in page.find_tables().tables:
                    for row in table.extract():
                        cells = [str(c) for c in row if c]
                        if cells:
                            segs.append(Segment(text=" | ".join(cells), heading=heading,
                                                page=i, kind="table"))
            except Exception:
                pass
            for img in page.get_images(full=True):
                segs.append(Segment(text="[image in document]", heading=heading, page=i,
                                    kind="image", metadata={"xref": img[0]}))
        return segs
    if ext in (".png", ".jpg", ".jpeg"):
        # Honest scope: image metadata only; no OCR/vision claim.
        return [Segment(text=f"[image file {filename}, {len(data)} bytes — metadata only, no OCR/vision applied]",
                        kind="image", metadata={"bytes": len(data)})]
    raise IngestionError(f"Unsupported file type '{ext}'")

def _parse_text(text: str, markdown: bool = False) -> list[Segment]:
    segs = []; heading = ""
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block: continue
        lines = block.split("\n")
        if markdown and lines[0].startswith("#"):
            heading = lines[0].lstrip("# ").strip()
            segs.append(Segment(text=heading, heading=heading, kind="heading"))
            rest = "\n".join(lines[1:]).strip()
            if rest:
                kind = "table" if "|" in rest and "---" in rest else "text"
                segs.append(Segment(text=rest.replace("\n", " "), heading=heading, kind=kind))
        elif "|" in block and "---" in block:
            segs.append(Segment(text=block.replace("\n", " "), heading=heading, kind="table"))
        else:
            segs.append(Segment(text=block.replace("\n", " "), heading=heading))
    return segs

def ingest(store, filename: str, data: bytes, effective_date=None, source="upload",
           authority=0.5, strategy="recursive", chunk_size=800, overlap=120) -> dict:
    """Ingest one document. Duplicate content -> returns existing doc (no overwrite).
    Same filename, new content -> new version, supersedes previous."""
    if not data:
        raise IngestionError("Empty file")
    content_hash = hashlib.sha256(data).hexdigest()
    existing = store.find_by_hash(content_hash)
    if existing:
        return {"document": existing.to_dict(), "duplicate": True, "chunks": len(store.chunks_for(existing.id))}
    segments = parse(filename, data)
    if not segments:
        raise IngestionError("No extractable content found")
    prev = store.latest_version(filename)
    version = (prev.version + 1) if prev else 1
    doc = Document(
        id=uuid.uuid4().hex[:16], filename=filename,
        doc_type=filename.rsplit(".", 1)[-1].lower(), version=version, source=source,
        content_hash=content_hash, status="processed", effective_date=effective_date,
        uploaded_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        supersedes=prev.id if prev else None, authority=authority,
        metadata={"segments": len(segments),
                  "tables": sum(1 for s in segments if s.kind == "table"),
                  "images": sum(1 for s in segments if s.kind == "image"),
                  "chunking_strategy": strategy})
    chunks = chunk_segments(segments, doc, strategy=strategy, chunk_size=chunk_size, overlap=overlap)
    store.add_document(doc, chunks)
    return {"document": doc.to_dict(), "duplicate": False, "chunks": len(chunks)}
