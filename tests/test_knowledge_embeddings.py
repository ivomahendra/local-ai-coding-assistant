"""Tests for the local Ollama embedding adapter."""

import json

import httpx
import pytest

from backend.app.knowledge.embeddings import EmbeddingError, OllamaEmbeddingClient


def _client(handler):
    return OllamaEmbeddingClient(
        base_url="http://ollama.test:11434",
        model="nomic-embed-text:latest",
        transport=httpx.MockTransport(handler),
    )


def test_embed_posts_batch_to_local_ollama_and_returns_vectors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/embed"
        payload = json.loads(request.content)
        assert payload == {
            "model": "nomic-embed-text:latest",
            "input": ["Python list", "Python dictionary"],
        }
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    with _client(handler) as client:
        assert client.embed(["Python list", "Python dictionary"]) == [
            [0.1, 0.2],
            [0.3, 0.4],
        ]


def test_empty_batch_does_not_make_a_request() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        pytest.fail("No request should be made for an empty batch")

    with _client(handler) as client:
        assert client.embed([]) == []


def test_rejects_mismatched_embedding_count() -> None:
    with _client(lambda _: httpx.Response(200, json={"embeddings": [[0.1]]})) as client:
        with pytest.raises(EmbeddingError, match="embedding count"):
            client.embed(["one", "two"])


def test_rejects_inconsistent_dimensions() -> None:
    with _client(
        lambda _: httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3]]})
    ) as client:
        with pytest.raises(EmbeddingError, match="inconsistent dimensions"):
            client.embed(["one", "two"])


def test_rejects_non_finite_values() -> None:
    # 1e999 is valid JSON number syntax but overflows to infinity when parsed.
    # Use raw response bytes because HTTPX's json= encoder rejects NaN/Infinity
    # before the adapter can exercise its vector-value validation.
    with _client(
        lambda _: httpx.Response(
            200,
            content=b'{"embeddings":[[1e999]]}',
            headers={"content-type": "application/json"},
        )
    ) as client:
        with pytest.raises(EmbeddingError, match="non-finite"):
            client.embed(["one"])


def test_rejects_blank_input() -> None:
    with _client(lambda _: httpx.Response(200, json={"embeddings": []})) as client:
        with pytest.raises(ValueError, match="non-empty"):
            client.embed(["  "])


def test_rejects_batches_over_limit() -> None:
    with _client(lambda _: httpx.Response(200, json={"embeddings": []})) as client:
        with pytest.raises(ValueError, match="64"):
            client.embed(["chunk"] * 65)
