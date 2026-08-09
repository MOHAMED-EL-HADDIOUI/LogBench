"""Embedding encoder with pluggable backends and SQLite cache."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from typing import Any

from logbench.config import EmbeddingConfig

logger = logging.getLogger(__name__)


class EmbeddingEncoder:
    """Generate embeddings with optional caching."""

    def __init__(self, config: EmbeddingConfig) -> None:
        self.config = config
        self._model = None
        self._cache_db = None

        if config.cache_enabled:
            cache_path = Path("embedding_cache.db")
            self._cache_db = sqlite3.connect(str(cache_path))
            self._cache_db.execute(
                "CREATE TABLE IF NOT EXISTS cache ("
                "text_hash TEXT PRIMARY KEY, "
                "embedding BLOB, "
                "model TEXT)"
            )
            self._cache_db.commit()

    def _get_model(self) -> Any:
        """Lazy-load the sentence-transformers model."""
        if self._model is None:
            if self.config.provider == "sentence-transformers":
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.config.model)
                logger.info("Loaded SentenceTransformer model: %s", self.config.model)
            elif self.config.provider == "openai":
                pass  # OpenAI handled per-call
            elif self.config.provider == "bge":
                # BGE models via sentence-transformers
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.config.model)
                logger.info("Loaded BGE model: %s", self.config.model)
            else:
                raise ValueError(f"Unknown embedding provider: {self.config.provider}")
        return self._model

    def encode(self, texts: list[str]) -> list[list[float]]:
        """Encode a batch of texts into embeddings."""
        if not texts:
            return []

        if self.config.provider == "openai":
            return self._encode_openai(texts)

        # Check cache
        cached: dict[int, list[float]] = {}
        uncached_texts: list[tuple[int, str]] = []

        for i, text in enumerate(texts):
            cached_vec = self._get_from_cache(text)
            if cached_vec is not None:
                cached[i] = cached_vec
            else:
                uncached_texts.append((i, text))

        # Encode uncached
        if uncached_texts:
            raw_texts = [t for _, t in uncached_texts]
            model = self._get_model()
            vectors = model.encode(
                raw_texts,
                batch_size=self.config.batch_size,
                show_progress_bar=len(raw_texts) > 100,
                normalize_embeddings=True,
            )
            for (idx, text), vec in zip(uncached_texts, vectors, strict=False):
                vec_list = vec.tolist() if hasattr(vec, "tolist") else list(vec)
                cached[idx] = vec_list
                self._put_in_cache(text, vec_list)

        return [cached[i] for i in range(len(texts))]

    def encode_single(self, text: str) -> list[float]:
        """Encode a single text."""
        return self.encode([text])[0]

    def _encode_openai(self, texts: list[str]) -> list[list[float]]:
        """Encode using OpenAI embeddings API."""
        import httpx

        results: list[list[float]] = []
        batch_size = 2048  # OpenAI limit

        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            import os

            api_key = os.environ.get("OPENAI_API_KEY", "")
            resp = httpx.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"input": batch, "model": self.config.openai_model},
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            batch_results = [d["embedding"] for d in sorted(data, key=lambda x: x["index"])]
            results.extend(batch_results)

        return results

    def _get_from_cache(self, text: str) -> list[float] | None:
        """Retrieve embedding from cache (JSON-encoded, not pickle)."""
        if self._cache_db is None or not self.config.cache_enabled:
            return None
        text_hash = self._cache_key(text)
        row = self._cache_db.execute(
            "SELECT embedding FROM cache WHERE text_hash = ? AND model = ?",
            (text_hash, self.config.model),
        ).fetchone()
        if row:
            try:
                # JSON codec — arbitrary code from a corrupted cache cannot
                # execute. Serializes to ~800 bytes per 384-dim embedding.
                import json

                return json.loads(row[0].decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return None
        return None

    def _put_in_cache(self, text: str, embedding: list[float]) -> None:
        """Store embedding in cache (JSON-encoded, not pickle)."""
        if self._cache_db is None or not self.config.cache_enabled:
            return
        import json

        text_hash = self._cache_key(text)
        blob = json.dumps(embedding).encode("utf-8")
        self._cache_db.execute(
            "INSERT OR REPLACE INTO cache (text_hash, embedding, model) VALUES (?, ?, ?)",
            (text_hash, blob, self.config.model),
        )
        self._cache_db.commit()

    @staticmethod
    def _cache_key(text: str) -> str:
        """Deterministic, documented hash for cache keys (not payload security)."""
        import hashlib

        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @property
    def dimension(self) -> int:
        """Return embedding dimension."""
        if self.config.provider == "openai":
            return 1536
        model = self._get_model()
        return int(model.get_sentence_embedding_dimension())  # type: ignore[union-attr]
