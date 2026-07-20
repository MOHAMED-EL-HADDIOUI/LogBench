"""Tests for Python SDK client."""

from logbench.sdk.client import LogBenchClient


def test_client_init():
    client = LogBenchClient(base_url="http://localhost:8000")
    assert client.base_url == "http://localhost:8000"
    client.close()


def test_client_context_manager():
    with LogBenchClient() as client:
        assert client is not None
