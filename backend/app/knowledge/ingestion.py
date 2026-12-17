"""Bounded, local-first acquisition of registered knowledge sources.

This first vertical slice fetches one registered landing page per job. It is not
a recursive crawler and never accepts arbitrary URLs from API callers.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
import socket
import sqlite3
import uuid
from contextlib import contextmanager
from collections.abc import Iterator
from datetime import UTC, datetime
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
from pydantic import BaseModel, Field

from backend.app.config import get_settings
from backend.app.knowledge.filters import KnowledgeFilters
from backend.app.knowledge.service import get_source

MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 3
MAX_PDF_PAGES = 100
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 150
USER_AGENT = "LocalAICodingAssistant-KnowledgeBot/0.1 (+local personal research)"


class IngestionJobCreate(BaseModel):
    """Request to acquire one registered source's canonical landing page."""

    source_id: str = Field(min_length=2, max_length=100)


class _HTMLTextExtractor(HTMLParser):
    """Extract readable page text while excluding active and non-content elements."""

    _ignored = {"script", "style", "noscript", "svg", "canvas", "nav", "footer"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self._ignored_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._ignored:
            self._ignored_depth += 1
        if tag == "title":
            self._in_title = True
        if tag in {"p", "div", "section", "article", "h1", "h2", "h3", "li", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._ignored and self._ignored_depth:
            self._ignored_depth -= 1
        if tag == "title":
            self._in_title = False
        if tag in {"p", "div", "section", "article", "h1", "h2", "h3", "li"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        clean = data.strip()
        if not clean:
            return
        if self._in_title:
            self.title_parts.append(clean)
        self.parts.append(clean)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _database_path() -> Path:
    return get_settings().sqlite_path


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


@contextmanager
def _connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    connection = _connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path: Path | None = None) -> None:
    """Create the local ingestion, document, chunk, and FTS5 tables."""

    with _connection(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS ingestion_jobs (
                job_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                canonical_url TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                document_id TEXT,
                error TEXT
            );

            CREATE TABLE IF NOT EXISTS knowledge_documents (
                document_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                canonical_url TEXT NOT NULL,
                source_id TEXT NOT NULL,
                source_domain TEXT NOT NULL,
                retrieved_at TEXT NOT NULL,
                license TEXT NOT NULL,
                trust_level TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                version TEXT,
                content_hash TEXT NOT NULL,
                UNIQUE(source_id, canonical_url, content_hash)
            );

            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES knowledge_documents(document_id)
                    ON DELETE CASCADE,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                UNIQUE(document_id, chunk_index)
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts USING fts5(
                chunk_id UNINDEXED,
                document_id UNINDEXED,
                title,
                content,
                source_id UNINDEXED,
                canonical_url UNINDEXED,
                tokenize = 'unicode61'
            );

            CREATE INDEX IF NOT EXISTS idx_knowledge_documents_source
                ON knowledge_documents(source_id);
            CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_document
                ON knowledge_chunks(document_id);
            """
        )
        document_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(knowledge_documents)")
        }
        if "version" not in document_columns:
            connection.execute("ALTER TABLE knowledge_documents ADD COLUMN version TEXT")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_knowledge_documents_version "
            "ON knowledge_documents(version)"
        )


def _validate_public_https_url(url: str, expected_host: str) -> None:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.hostname.lower() != expected_host.lower()
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Only HTTPS URLs on the registered source host are allowed")

    host = parsed.hostname
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise ValueError("Source host could not be resolved") from exc
    if not addresses:
        raise ValueError("Source host resolved to no addresses")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ValueError("Source host resolves to a non-public network address")


def _fetch_registered_page(url: str, expected_host: str) -> tuple[bytes, str, str]:
    current_url = url
    timeout = httpx.Timeout(20.0, connect=8.0)
    with httpx.Client(
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,text/markdown,text/plain,application/pdf"},
    ) as client:
        for redirect_count in range(MAX_REDIRECTS + 1):
            _validate_public_https_url(current_url, expected_host)
            with client.stream("GET", current_url) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location or redirect_count >= MAX_REDIRECTS:
                        raise ValueError("Redirect limit reached or redirect location missing")
                    current_url = urljoin(current_url, location)
                    continue

                response.raise_for_status()
                content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                allowed = {
                    "text/html",
                    "text/plain",
                    "text/markdown",
                    "application/pdf",
                    "application/xhtml+xml",
                }
                if content_type not in allowed:
                    raise ValueError(f"Unsupported content type: {content_type or 'unknown'}")
                declared_length = response.headers.get("content-length")
                if declared_length and int(declared_length) > MAX_RESPONSE_BYTES:
                    raise ValueError("Source response exceeds the 5 MiB size limit")
                body = bytearray()
                for part in response.iter_bytes():
                    body.extend(part)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise ValueError("Source response exceeds the 5 MiB size limit")
                return bytes(body), content_type, current_url
    raise ValueError("Unable to fetch registered source")


def _normalize_text(value: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.splitlines()]
    compact: list[str] = []
    for line in lines:
        if line:
            compact.append(line)
        elif compact and compact[-1] != "":
            compact.append("")
    return "\n".join(compact).strip()


def parse_document(body: bytes, content_type: str) -> tuple[str, str]:
    """Return (title, readable text) for supported document types."""

    if content_type == "application/pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("PDF support is optional; install the 'documents' extra") from exc
        reader = PdfReader(BytesIO(body))
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError(f"PDF exceeds the {MAX_PDF_PAGES}-page limit")
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        title = str(reader.metadata.title or "Untitled PDF") if reader.metadata else "Untitled PDF"
        return title[:500], _normalize_text(text)

    decoded = body.decode("utf-8", errors="replace")
    if content_type in {"text/html", "application/xhtml+xml"}:
        parser = _HTMLTextExtractor()
        parser.feed(decoded)
        title = " ".join(parser.title_parts).strip() or "Untitled web document"
        return title[:500], _normalize_text(" ".join(parser.parts))

    title = "Untitled text document"
    for line in decoded.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()[:500]
            break
    return title, _normalize_text(decoded)


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into bounded, deterministic chunks with a small character overlap."""

    if size < 100 or overlap < 0 or overlap >= size:
        raise ValueError("Invalid chunk size or overlap")
    if not text.strip():
        return []

    normalized = text.strip()
    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + size, len(normalized))
        if end < len(normalized):
            search_start = start + size // 2
            paragraph_break = normalized.rfind("\n\n", search_start, end)
            word_break = normalized.rfind(" ", search_start, end)
            boundary = max(paragraph_break, word_break)
            if boundary > search_start:
                end = boundary
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(normalized):
            break
        start = max(start + 1, end - overlap)
    return chunks


def create_job(source_id: str, db_path: Path | None = None) -> dict:
    from backend.app.knowledge.service import get_source

    source = get_source(source_id)
    if source is None or not source.enabled:
        raise ValueError("Knowledge source is unknown or disabled")
    parsed = urlsplit(str(source.url))
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Registered source must use HTTPS")
    job_id = str(uuid.uuid4())
    now = _utc_now()
    initialize_database(db_path)
    with _connection(db_path) as connection:
        connection.execute(
            """INSERT INTO ingestion_jobs
               (job_id, source_id, canonical_url, status, created_at, updated_at)
               VALUES (?, ?, ?, 'queued', ?, ?)""",
            (job_id, source.id, str(source.url), now, now),
        )
    return get_job(job_id, db_path) or {}


def get_job(job_id: str, db_path: Path | None = None) -> dict | None:
    initialize_database(db_path)
    with _connection(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM ingestion_jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
    return dict(row) if row else None


def list_jobs(limit: int = 50, db_path: Path | None = None) -> list[dict]:
    initialize_database(db_path)
    with _connection(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM ingestion_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def run_ingestion_job(job_id: str, db_path: Path | None = None) -> None:
    """Fetch, parse, deduplicate, chunk, and persist one queued job."""

    from backend.app.knowledge.service import get_source

    initialize_database(db_path)
    with _connection(db_path) as connection:
        job = connection.execute(
            "SELECT * FROM ingestion_jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
        if job is None or job["status"] != "queued":
            return
        connection.execute(
            "UPDATE ingestion_jobs SET status='running', updated_at=? WHERE job_id=?",
            (_utc_now(), job_id),
        )

    try:
        source = get_source(job["source_id"])
        if source is None or not source.enabled:
            raise ValueError("Knowledge source is unknown or disabled")
        expected_host = urlsplit(str(source.url)).hostname
        if not expected_host:
            raise ValueError("Registered source URL has no hostname")
        body, content_type, final_url = _fetch_registered_page(
            str(source.url), expected_host
        )
        title, content = parse_document(body, content_type)
        if len(content) < 80:
            raise ValueError("Extracted document is empty or too short to index")
        chunks = chunk_text(content)
        if not chunks:
            raise ValueError("Document produced no searchable chunks")

        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        document_id = hashlib.sha256(
            f"{source.id}:{final_url}:{content_hash}".encode("utf-8")
        ).hexdigest()
        retrieved_at = _utc_now()
        domain = expected_host.lower()

        with _connection(db_path) as connection:
            existing = connection.execute(
                """SELECT document_id FROM knowledge_documents
                   WHERE source_id=? AND canonical_url=? AND content_hash=?""",
                (source.id, final_url, content_hash),
            ).fetchone()
            if existing:
                # Refresh catalog-controlled metadata even when document content is unchanged.
                connection.execute(
                    """UPDATE knowledge_documents
                       SET license=?, trust_level=?, version=?
                       WHERE document_id=?""",
                    (source.license, source.trust_level, source.version, existing["document_id"]),
                )
                connection.execute(
                    """UPDATE ingestion_jobs SET status='duplicate', document_id=?,
                       updated_at=? WHERE job_id=?""",
                    (existing["document_id"], retrieved_at, job_id),
                )
                return

            connection.execute(
                """INSERT INTO knowledge_documents
                   (document_id,title,canonical_url,source_id,source_domain,retrieved_at,
                    license,trust_level,verification_status,version,content_hash)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    document_id,
                    title,
                    final_url,
                    source.id,
                    domain,
                    retrieved_at,
                    source.license,
                    source.trust_level,
                    "pending",
                    source.version,
                    content_hash,
                ),
            )
            for index, chunk in enumerate(chunks):
                chunk_id = hashlib.sha256(
                    f"{document_id}:{index}".encode("utf-8")
                ).hexdigest()
                connection.execute(
                    """INSERT INTO knowledge_chunks
                       (chunk_id,document_id,chunk_index,content) VALUES (?,?,?,?)""",
                    (chunk_id, document_id, index, chunk),
                )
                connection.execute(
                    """INSERT INTO knowledge_chunks_fts
                       (chunk_id,document_id,title,content,source_id,canonical_url)
                       VALUES (?,?,?,?,?,?)""",
                    (chunk_id, document_id, title, chunk, source.id, final_url),
                )
            connection.execute(
                """UPDATE ingestion_jobs SET status='completed', document_id=?,
                   updated_at=?, error=NULL WHERE job_id=?""",
                (document_id, retrieved_at, job_id),
            )
    except Exception as exc:  # Persist a concise error; never store response bodies.
        with _connection(db_path) as connection:
            connection.execute(
                """UPDATE ingestion_jobs SET status='failed', error=?,
                   updated_at=? WHERE job_id=?""",
                (str(exc)[:500], _utc_now(), job_id),
            )


def search_knowledge(
    query: str,
    limit: int = 8,
    db_path: Path | None = None,
    filters: KnowledgeFilters | None = None,
) -> list[dict]:
    """Search FTS5 and apply exact metadata filters before ranking/limiting."""

    terms = re.findall(r"[A-Za-z0-9_]{2,}", query)
    if not terms:
        return []
    fts_query = " OR ".join(f'"{term}"' for term in terms[:12])
    initialize_database(db_path)
    where_sql, filter_params = (filters or KnowledgeFilters()).sql_clause()
    with _connection(db_path) as connection:
        rows = connection.execute(
            f"""SELECT knowledge_chunks_fts.chunk_id, knowledge_chunks_fts.document_id,
                      knowledge_chunks_fts.title, knowledge_chunks_fts.content,
                      knowledge_chunks_fts.source_id, knowledge_chunks_fts.canonical_url,
                      d.source_domain, d.license, d.trust_level, d.verification_status,
                      d.version
               FROM knowledge_chunks_fts
               JOIN knowledge_documents AS d
                 ON d.document_id=knowledge_chunks_fts.document_id
               WHERE knowledge_chunks_fts MATCH ? AND {where_sql}
               ORDER BY bm25(knowledge_chunks_fts)
               LIMIT ?""",
            (fts_query, *filter_params, max(1, min(limit, 20))),
        ).fetchall()
    return [dict(row) for row in rows]
