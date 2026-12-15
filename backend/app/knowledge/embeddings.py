"""Local Ollama embedding adapter.

Embeddings are generated through the local Ollama HTTP API. No text is sent to a
hosted embedding service.
"""

from __future__ import annotations

import math

import httpx

from backend.app.config import get_settings


class EmbeddingError(RuntimeError):
    """Raised when the local embedding service cannot return valid vectors."""


class OllamaEmbeddingClient:
    """Small synchronous client for Ollama's /api/embed endpoint."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not model.strip():
            raise ValueError("Embedding model name must not be empty")
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(timeout_seconds),
            trust_env=False,
            transport=transport,
        )
        self.model = model

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "OllamaEmbeddingClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a bounded batch and validate vector count, shape, and values."""

        if not texts:
            return []
        if len(texts) > 64:
            raise ValueError("Embedding batches are limited to 64 texts")
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Embedding inputs must be non-empty strings")

        try:
            response = self._client.post(
                "/api/embed",
                json={"model": self.model, "input": texts},
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EmbeddingError("Local Ollama embedding request failed") from exc

        vectors = payload.get("embeddings") if isinstance(payload, dict) else None
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingError("Ollama returned an unexpected embedding count")

        normalized: list[list[float]] = []
        dimension: int | None = None
        for vector in vectors:
            if not isinstance(vector, list) or not vector:
                raise EmbeddingError("Ollama returned an empty or invalid embedding")
            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in vector
            ):
                raise EmbeddingError("Ollama returned non-finite or non-numeric vector values")
            if dimension is None:
                dimension = len(vector)
            elif len(vector) != dimension:
                raise EmbeddingError("Ollama returned embeddings with inconsistent dimensions")
            normalized.append([float(value) for value in vector])
        return normalized


def create_embedding_client() -> OllamaEmbeddingClient:
    """Build a client from local application settings."""

    settings = get_settings()
    return OllamaEmbeddingClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_embedding_model,
        timeout_seconds=settings.ollama_embedding_timeout_seconds,
    )
