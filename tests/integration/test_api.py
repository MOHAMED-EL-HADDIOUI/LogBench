"""Integration tests for the FastAPI REST API."""

from __future__ import annotations

import json

import pytest
from httpx import ASGITransport, AsyncClient

from logbench.api.server import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_root(client):
    resp = await client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "LogBench"
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_ingest(client):
    traces = [
        {"trace_id": "t1", "user_query": "hello", "assistant_response": "hi"},
        {"trace_id": "t2", "user_query": "test", "assistant_response": "ok"},
    ]
    resp = await client.post("/ingest", json={"traces": traces})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ingested"] >= 0


@pytest.mark.asyncio
async def test_list_clusters(client):
    resp = await client.get("/clusters")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_datasets(client):
    resp = await client.get("/datasets")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_reports(client):
    resp = await client.get("/reports")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_metrics(client):
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_traces" in data
    assert "total_clusters" in data
