"""Integration tests for vector store backends."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from logbench.storage.vector_store import FAISSVectorStore


@pytest.fixture
def faiss_store():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = FAISSVectorStore(dimension=384, path=tmpdir)
        yield store


@pytest.mark.asyncio
async def test_faiss_add_and_search(faiss_store):
    await faiss_store.initialize()
    ids = ["a", "b", "c"]
    vectors = [[0.1] * 384, [0.2] * 384, [0.3] * 384]
    metadata = [{"source": "test"}, {"source": "prod"}, {"source": "dev"}]

    added = await faiss_store.add(ids, vectors, metadata)
    assert added == 3

    results = await faiss_store.search([0.1] * 384, k=2)
    assert len(results) == 2
    assert results[0][0] == "a"


@pytest.mark.asyncio
async def test_faiss_count(faiss_store):
    await faiss_store.initialize()
    await faiss_store.add(["a", "b"], [[0.1] * 384, [0.2] * 384])
    assert await faiss_store.count() == 2


@pytest.mark.asyncio
async def test_faiss_delete(faiss_store):
    await faiss_store.initialize()
    await faiss_store.add(["a", "b"], [[0.1] * 384, [0.2] * 384])
    deleted = await faiss_store.delete(["a"])
    assert deleted == 1


@pytest.mark.asyncio
async def test_faiss_save_and_load(faiss_store):
    await faiss_store.initialize()
    await faiss_store.add(["a"], [[0.1] * 384])
    await faiss_store.save()
    assert await faiss_store.count() == 1
