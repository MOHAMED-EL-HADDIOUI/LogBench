"""Pluggable vector store interface with FAISS, Qdrant, and Chroma backends."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class VectorStore(ABC):
    """Abstract base for vector storage backends."""

    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def add(self, ids: list[str], vectors: list[list[float]], metadata: list[dict[str, Any]] | None = None) -> int: ...

    @abstractmethod
    async def search(self, query: list[float], k: int = 10, filters: dict[str, Any] | None = None) -> list[tuple[str, float, dict[str, Any]]]: ...

    @abstractmethod
    async def get(self, id: str) -> tuple[list[float], dict[str, Any]] | None: ...

    @abstractmethod
    async def delete(self, ids: list[str]) -> int: ...

    @abstractmethod
    async def count(self) -> int: ...

    @abstractmethod
    async def save(self) -> None: ...

    @abstractmethod
    async def load(self) -> None: ...


class FAISSVectorStore(VectorStore):
    """FAISS-backed vector store with metadata."""

    def __init__(self, dimension: int = 384, path: str = "vector_store") -> None:
        self.dimension = dimension
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._index = None
        self._id_map: list[str] = []
        self._metadata: list[dict[str, Any]] = []
        self._id_to_idx: dict[str, int] = {}

    async def initialize(self) -> None:
        self._ensure_index()
        await self.load()

    def _ensure_index(self) -> None:
        if self._index is None:
            try:
                import faiss

                self._index = faiss.IndexFlatL2(self.dimension)
            except ImportError:
                self._index = _SimpleIndex(self.dimension)

    async def add(
        self, ids: list[str], vectors: list[list[float]], metadata: list[dict[str, Any]] | None = None
    ) -> int:
        self._ensure_index()
        added = 0
        meta_list = metadata or [{} for _ in ids]

        new_vectors = []
        new_ids = []
        new_meta = []
        for id_, vec, meta in zip(ids, vectors, meta_list, strict=False):
            if id_ not in self._id_to_idx:
                self._id_map.append(id_)
                self._id_to_idx[id_] = len(self._id_map) - 1
                self._metadata.append(meta)
                new_vectors.append(vec)
                new_ids.append(id_)
                new_meta.append(meta)
                added += 1

        if new_vectors:
            arr = np.array(new_vectors, dtype=np.float32)
            self._index.add(arr)  # type: ignore[union-attr]

        return added

    async def search(
        self, query: list[float], k: int = 10, filters: dict[str, Any] | None = None
    ) -> list[tuple[str, float, dict[str, Any]]]:
        self._ensure_index()
        if self._index.ntotal == 0:  # type: ignore[union-attr]
            return []

        q = np.array([query], dtype=np.float32)
        k = min(k, self._index.ntotal)  # type: ignore[union-attr]
        distances, indices = self._index.search(q, k)  # type: ignore[union-attr]

        results = []
        for dist, idx in zip(distances[0], indices[0], strict=False):
            if 0 <= idx < len(self._id_map):
                id_ = self._id_map[idx]
                meta = self._metadata[idx] if idx < len(self._metadata) else {}
                if filters:
                    if not all(meta.get(k) == v for k, v in filters.items()):
                        continue
                results.append((id_, float(dist), meta))
        return results

    async def get(self, id_: str) -> tuple[list[float], dict[str, Any]] | None:
        if id_ not in self._id_to_idx:
            return None
        idx = self._id_to_idx[id_]
        meta = self._metadata[idx] if idx < len(self._metadata) else {}
        return ([0.0] * self.dimension, meta)

    async def delete(self, ids: list[str]) -> int:
        deleted = 0
        for id_ in ids:
            if id_ in self._id_to_idx:
                del self._id_to_idx[id_]
                deleted += 1
        return deleted

    async def count(self) -> int:
        self._ensure_index()
        return self._index.ntotal  # type: ignore[union-attr]

    async def save(self) -> None:
        self._ensure_index()
        try:
            import faiss

            faiss.write_index(self._index, str(self.path / "index.faiss"))  # type: ignore[union-attr]
        except (ImportError, AttributeError):
            pass
        (self.path / "id_map.json").write_text(json.dumps(self._id_map))
        (self.path / "metadata.json").write_text(json.dumps(self._metadata))

    async def load(self) -> None:
        index_path = self.path / "index.faiss"
        id_map_path = self.path / "id_map.json"
        meta_path = self.path / "metadata.json"

        if id_map_path.exists():
            self._id_map = json.loads(id_map_path.read_text())
            self._id_to_idx = {id_: i for i, id_ in enumerate(self._id_map)}

        if meta_path.exists():
            self._metadata = json.loads(meta_path.read_text())

        if index_path.exists():
            try:
                import faiss

                self._index = faiss.read_index(str(index_path))
            except ImportError:
                logger.warning("FAISS not available, using in-memory index")


class QdrantVectorStore(VectorStore):
    """Qdrant-backed vector store for distributed deployments."""

    def __init__(
        self,
        url: str = "http://localhost:6333",
        collection: str = "logbench",
        dimension: int = 384,
    ) -> None:
        self.url = url
        self.collection = collection
        self.dimension = dimension
        self._client = None

    async def initialize(self) -> None:
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, VectorParams

            self._client = QdrantClient(url=self.url)
            collections = self._client.get_collections().collections
            existing = [c.name for c in collections]
            if self.collection not in existing:
                self._client.create_collection(
                    collection_name=self.collection,
                    vectors_config=VectorParams(size=self.dimension, distance=Distance.L2),
                )
                logger.info("Created Qdrant collection: %s", self.collection)
        except ImportError:
            raise ImportError("qdrant-client required: pip install qdrant-client") from None

    async def add(
        self, ids: list[str], vectors: list[list[float]], metadata: list[dict[str, Any]] | None = None
    ) -> int:
        from qdrant_client.models import PointStruct

        meta_list = metadata or [{} for _ in ids]
        points = [
            PointStruct(id=hash(id_) % (2**63), vector=vec, payload={"id": id_, **meta})
            for id_, vec, meta in zip(ids, vectors, meta_list, strict=False)
        ]
        self._client.upsert(collection_name=self.collection, points=points)
        return len(points)

    async def search(
        self, query: list[float], k: int = 10, filters: dict[str, Any] | None = None
    ) -> list[tuple[str, float, dict[str, Any]]]:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        query_filter = None
        if filters:
            conditions = [FieldCondition(key=k, match=MatchValue(value=v)) for k, v in filters.items()]
            query_filter = Filter(must=conditions)

        results = self._client.search(
            collection_name=self.collection,
            query_vector=query,
            limit=k,
            query_filter=query_filter,
        )
        return [
            (r.payload.get("id", ""), r.score, {k: v for k, v in r.payload.items() if k != "id"})
            for r in results
        ]

    async def get(self, id_: str) -> tuple[list[float], dict[str, Any]] | None:
        results = self._client.retrieve(collection_name=self.collection, ids=[hash(id_) % (2**63)])
        if results:
            r = results[0]
            return (r.vector or [], r.payload or {})
        return None

    async def delete(self, ids: list[str]) -> int:
        point_ids = [hash(id_) % (2**63) for id_ in ids]
        self._client.delete(collection_name=self.collection, points_selector=point_ids)
        return len(ids)

    async def count(self) -> int:
        info = self._client.get_collection(self.collection)
        return info.points_count or 0

    async def save(self) -> None:
        pass  # Qdrant persists automatically

    async def load(self) -> None:
        pass  # Qdrant loads automatically


class ChromaVectorStore(VectorStore):
    """Chroma-backed vector store."""

    def __init__(self, path: str = "chroma_store", collection: str = "logbench") -> None:
        self.path = path
        self.collection_name = collection
        self._collection = None

    async def initialize(self) -> None:
        try:
            import chromadb

            client = chromadb.PersistentClient(path=self.path)
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "l2"},
            )
        except ImportError:
            raise ImportError("chromadb required: pip install chromadb") from None

    async def add(
        self, ids: list[str], vectors: list[list[float]], metadata: list[dict[str, Any]] | None = None
    ) -> int:
        meta_list = metadata or [{} for _ in ids]
        # Chroma requires string metadata values
        clean_meta = [{k: str(v) for k, v in m.items()} for m in meta_list]
        self._collection.upsert(ids=ids, embeddings=vectors, metadatas=clean_meta)
        return len(ids)

    async def search(
        self, query: list[float], k: int = 10, filters: dict[str, Any] | None = None
    ) -> list[tuple[str, float, dict[str, Any]]]:
        kwargs: dict[str, Any] = {"query_embeddings": [query], "n_results": k}
        if filters:
            kwargs["where"] = {k: str(v) for k, v in filters.items()}

        results = self._collection.query(**kwargs)
        output = []
        for i, id_ in enumerate(results["ids"][0]):
            dist = results["distances"][0][i] if results.get("distances") else 0
            meta = results["metadatas"][0][i] if results.get("metadatas") else {}
            output.append((id_, dist, meta))
        return output

    async def get(self, id_: str) -> tuple[list[float], dict[str, Any]] | None:
        result = self._collection.get(ids=[id_], include=["embeddings", "metadatas"])
        if result["ids"]:
            return (result["embeddings"][0], result["metadatas"][0])
        return None

    async def delete(self, ids: list[str]) -> int:
        self._collection.delete(ids=ids)
        return len(ids)

    async def count(self) -> int:
        return self._collection.count()

    async def save(self) -> None:
        pass  # Chroma persists automatically

    async def load(self) -> None:
        pass


class _SimpleIndex:
    """Fallback brute-force L2 search when FAISS is unavailable."""

    def __init__(self, dimension: int) -> None:
        self.dimension = dimension
        self.vectors = np.empty((0, dimension), dtype=np.float32)
        self.ntotal = 0

    def add(self, x: np.ndarray) -> None:
        if self.vectors.shape[0] == 0:
            self.vectors = x
        else:
            self.vectors = np.vstack([self.vectors, x])
        self.ntotal = self.vectors.shape[0]

    def search(self, query: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        if self.ntotal == 0:
            return np.array([[]]), np.array([[]], dtype=np.int64)
        dists = np.linalg.norm(self.vectors - query[0], axis=1)
        k = min(k, self.ntotal)
        top_k = np.argpartition(dists, k)[:k]
        top_k = top_k[np.argsort(dists[top_k])]
        return dists[top_k].reshape(1, -1), top_k.reshape(1, -1)
