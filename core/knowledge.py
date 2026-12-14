"""RAG over your local files -- ask questions about your own documents,
fully offline.

Text is extracted from the user's own folders, chunked, indexed in the
memory DB, and (optionally) embedded with a local Ollama model. Queries
return the most relevant chunks with their source paths; retrieval falls
back to keyword search when embeddings are unavailable.

Supported formats:
  - text-ish files (.txt .md .log .py .json .csv .yml .html .xml .srt):
    read directly, UTF-8 with replacement.
  - .pdf  -> needs `pypdf` (optional)
  - .docx -> needs `python-docx` (optional)

Everything else is skipped. Files larger than MAX_FILE_BYTES (5 MB) are
ignored to keep the index fast and memory-light.
"""
import re
from pathlib import Path

from core.logging_utils import add_log
from core.embeddings import cosine_similarity

MAX_FILE_BYTES = 5 * 1024 * 1024
TEXT_EXTS = {
    ".txt", ".md", ".log", ".py", ".json", ".csv", ".yml", ".yaml",
    ".ini", ".html", ".xml", ".srt", ".vtt", ".tsv",
}


def extract_text(path: Path):
    """Return the text of a file, or None if unsupported/unreadable."""
    ext = path.suffix.lower()
    try:
        if ext in TEXT_EXTS:
            data = path.read_bytes()
            if len(data) > MAX_FILE_BYTES:
                return None
            return data.decode("utf-8", errors="replace")
        if ext == ".pdf":
            return _extract_pdf(path)
        if ext == ".docx":
            return _extract_docx(path)
    except Exception:
        return None
    return None


def _extract_pdf(path: Path):
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            return None
    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(pages)


def _extract_docx(path: Path):
    try:
        import docx
    except ImportError:
        return None
    document = docx.Document(str(path))
    return "\n".join(p.text for p in document.paragraphs)


def chunk_text(text: str, size: int = 1200, overlap: int = 150):
    """Split text into overlapping chunks of ~`size` chars, preferring
    paragraph boundaries. Returns a list of non-empty chunk strings."""
    if size <= 0:
        size = 1200
    paragraphs = re.split(r"\n\s*\n", text)
    units = []
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(para) <= size:
            units.append(para)
        else:
            # Hard-split long paragraphs into sentence-ish windows.
            start = 0
            while start < len(para):
                units.append(para[start:start + size].strip())
                start += size - overlap

    chunks = []
    buf = ""
    for unit in units:
        if not buf:
            buf = unit
        elif len(buf) + 2 + len(unit) <= size:
            buf = f"{buf}\n\n{unit}"
        else:
            chunks.append(buf)
            buf = unit
    if buf:
        chunks.append(buf)
    return [c for c in chunks if c.strip()]


SKIP_DIR_NAMES = {"node_modules", "__pycache__", ".git", ".venv", "venv",
                  ".idea", ".vscode", "$RECYCLE.BIN"}


class KnowledgeBase:
    def __init__(self, folders, memory, embedder=None, chunk_size=1200, chunk_overlap=150):
        self.folders = [Path(f) for f in folders]
        self.memory = memory
        self.embedder = embedder
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def index_files(self) -> int:
        """Walk folders and (re)index changed files. Returns how many
        documents were (re)indexed."""
        indexed = 0
        for folder in self.folders:
            if not folder.exists():
                continue
            for path in folder.rglob("*"):
                if not path.is_file():
                    continue
                # Skip hidden and dependency-noise directories.
                if any(part in SKIP_DIR_NAMES or part.startswith(".")
                       for part in path.parts[:-1]):
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                existing = self.memory.get_document(str(path))
                if existing and existing["mtime"] == stat.st_mtime and existing["size"] == stat.st_size:
                    continue
                text = extract_text(path)
                if text is None or not text.strip():
                    continue
                chunks = chunk_text(text, self.chunk_size, self.chunk_overlap)
                if not chunks:
                    continue
                self.memory.upsert_document(str(path), stat.st_mtime, stat.st_size, chunks,
                                            embedder=self.embedder)
                indexed += 1
        add_log("knowledge", f"Indexed {indexed} document(s).")
        return indexed

    def add_document(self, identifier: str, text: str) -> int:
        """Index an arbitrary text blob under a stable identifier (e.g. a
        fetched URL) so it joins the RAG corpus. Returns the number of
        chunks stored."""
        if not text or not text.strip():
            return 0
        chunks = chunk_text(text, self.chunk_size, self.chunk_overlap)
        if not chunks:
            return 0
        import time
        self.memory.upsert_document(str(identifier), time.time(), len(text),
                                    chunks, embedder=self.embedder)
        return len(chunks)

    def query(self, question: str, top_k: int = 4):
        """Return the most relevant chunks as [(text, path, similarity)].

        Semantic (embedding) search when available, keyword fallback
        otherwise."""
        if not question or not question.strip():
            return []
        top_k = max(1, int(top_k))

        if self.embedder is not None:
            try:
                qvec = self.embedder.embed(question)
            except Exception:
                qvec = None
            if qvec:
                scored = []
                for ref, vector in self.memory.all_chunk_embeddings():
                    try:
                        import json as _json
                        vec = _json.loads(vector)
                    except Exception:
                        continue
                    scored.append((cosine_similarity(qvec, vec), ref))
                scored.sort(key=lambda p: p[0], reverse=True)
                chunk_ids = [int(r) for _s, r in scored[:top_k]]
                chunks = self.memory.get_chunks(chunk_ids)
                sims = {int(r): s for s, r in scored[:top_k]}
                return [(c["text"], c["doc_path"], round(sims.get(c["id"], 0.0), 3)) for c in chunks]

        # Keyword fallback.
        rows = self.memory.search_chunks(question, limit=top_k)
        return [(r["text"], r["doc_path"], 0.0) for r in rows]

    def count(self):
        return self.memory.document_count()
