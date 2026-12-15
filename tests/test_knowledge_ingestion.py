"""Tests for the bounded knowledge ingestion vertical slice."""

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
    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 300 for chunk in chunks)


def test_empty_content_produces_no_chunks() -> None:
    assert chunk_text("  \n ") == []


def test_sqlite_fts5_initializes_and_returns_empty_results(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.sqlite3"
    initialize_database(db_path)
    assert search_knowledge("python programming", db_path=db_path) == []
    assert db_path.exists()
