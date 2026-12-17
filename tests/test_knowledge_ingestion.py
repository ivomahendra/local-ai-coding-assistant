"""Tests for the bounded knowledge ingestion vertical slice."""

import sqlite3
from pathlib import Path

from backend.app.knowledge.filters import KnowledgeFilters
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



def test_keyword_search_applies_registry_and_document_metadata_filters(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.sqlite3"
    initialize_database(db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """INSERT INTO knowledge_documents
               (document_id,title,canonical_url,source_id,source_domain,retrieved_at,
                license,trust_level,verification_status,version,content_hash)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                "python-doc-filter", "Python tutorial",
                "https://docs.python.org/3/tutorial/", "python-docs",
                "docs.python.org", "2026-12-17T00:00:00+00:00",
                "review_required", "primary", "pending", "3.15", "b" * 64,
            ),
        )
        connection.execute(
            """INSERT INTO knowledge_chunks
               (chunk_id,document_id,chunk_index,content)
               VALUES (?,?,?,?)""",
            ("python-chunk-filter", "python-doc-filter", 0,
             "Python list comprehensions provide a concise way to create lists."),
        )
        connection.execute(
            """INSERT INTO knowledge_chunks_fts
               (chunk_id,document_id,title,content,source_id,canonical_url)
               VALUES (?,?,?,?,?,?)""",
            ("python-chunk-filter", "python-doc-filter", "Python tutorial",
             "Python list comprehensions provide a concise way to create lists.",
             "python-docs", "https://docs.python.org/3/tutorial/"),
        )

    filters = KnowledgeFilters(
        source_type="official_docs",
        category="programming_fundamentals",
        technology="Python",
        language="en",
        version="3.15",
        license="review_required",
        trust_level="primary",
        verification_status="pending",
    )
    results = search_knowledge("Python list comprehensions", db_path=db_path, filters=filters)
    assert len(results) == 1
    assert results[0]["chunk_id"] == "python-chunk-filter"
    assert results[0]["version"] == "3.15"

    rejected = search_knowledge(
        "Python list comprehensions",
        db_path=db_path,
        filters=KnowledgeFilters(technology="Rust"),
    )
    assert rejected == []


def test_keyword_search_filters_by_source_domain(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.sqlite3"
    initialize_database(db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """INSERT INTO knowledge_documents
               (document_id,title,canonical_url,source_id,source_domain,retrieved_at,
                license,trust_level,verification_status,content_hash)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            ("doc-domain", "Python guide", "https://docs.python.org/guide",
             "python-docs", "docs.python.org", "2026-12-17T00:00:00+00:00",
             "review_required", "primary", "pending", "c" * 64),
        )
        connection.execute(
            "INSERT INTO knowledge_chunks VALUES (?,?,?,?)",
            ("chunk-domain", "doc-domain", 0, "Python programming guide and examples."),
        )
        connection.execute(
            "INSERT INTO knowledge_chunks_fts VALUES (?,?,?,?,?,?)",
            ("chunk-domain", "doc-domain", "Python guide",
             "Python programming guide and examples.", "python-docs",
             "https://docs.python.org/guide"),
        )

    assert search_knowledge(
        "Python guide", db_path=db_path,
        filters=KnowledgeFilters(source_domain="docs.python.org"),
    )
    assert search_knowledge(
        "Python guide", db_path=db_path,
        filters=KnowledgeFilters(source_domain="example.com"),
    ) == []
