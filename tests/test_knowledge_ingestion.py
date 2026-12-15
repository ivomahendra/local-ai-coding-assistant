"""Tests for the bounded knowledge ingestion vertical slice."""

import sqlite3
from pathlib import Path

from backend.app.knowledge.ingestion import (
    chunk_text,
    initialize_database,
    parse_document,
    search_knowledge,
)


def test_html_parser_extracts_title_and_ignores_script_content() -> None:
    title, text = parse_document(
        b"<html><head><title>Example Docs</title><script>bad()</script></head>"
        b"<body><h1>Welcome</h1><p>Useful content here.</p></body></html>",
        "text/html",
    )
    assert title == "Example Docs"
    assert "Useful content here." in text
    assert "bad()" not in text


def test_chunk_text_respects_maximum_size_and_overlap() -> None:
    content = ("A paragraph with useful programming information. " * 80).strip()
    chunks = chunk_text(content, size=300, overlap=40)
    assert 1 < len(chunks) < 25
    assert all(0 < len(chunk) <= 300 for chunk in chunks)


def test_empty_content_produces_no_chunks() -> None:
    assert chunk_text("  \n ") == []


def test_sqlite_fts5_initializes_and_returns_empty_results(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.sqlite3"
    initialize_database(db_path)
    assert search_knowledge("python programming", db_path=db_path) == []
    assert db_path.exists()



def test_sqlite_fts5_returns_indexed_chunk_metadata(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.sqlite3"
    initialize_database(db_path)
    document_id = "doc-1"
    chunk_id = "chunk-1"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """INSERT INTO knowledge_documents
               (document_id,title,canonical_url,source_id,source_domain,retrieved_at,
                license,trust_level,verification_status,content_hash)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                document_id,
                "Python Lists",
                "https://docs.python.org/3/tutorial/datastructures.html",
                "python-docs",
                "docs.python.org",
                "2026-12-15T00:00:00+00:00",
                "review_required",
                "primary",
                "pending",
                "a" * 64,
            ),
        )
        connection.execute(
            "INSERT INTO knowledge_chunks (chunk_id,document_id,chunk_index,content) VALUES (?,?,?,?)",
            (chunk_id, document_id, 0, "Python lists store ordered items and support indexing."),
        )
        connection.execute(
            """INSERT INTO knowledge_chunks_fts
               (chunk_id,document_id,title,content,source_id,canonical_url)
               VALUES (?,?,?,?,?,?)""",
            (
                chunk_id,
                document_id,
                "Python Lists",
                "Python lists store ordered items and support indexing.",
                "python-docs",
                "https://docs.python.org/3/tutorial/datastructures.html",
            ),
        )

    results = search_knowledge("python lists", db_path=db_path)
    assert len(results) == 1
    assert results[0]["source_id"] == "python-docs"
    assert results[0]["verification_status"] == "pending"
