FROM python:3.12-slim AS base

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential && \
    rm -rf /var/lib/apt/lists/*

# Install Python deps
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]" 2>/dev/null || pip install --no-cache-dir \
    fastapi uvicorn pydantic pydantic-settings pyyaml sqlalchemy aiosqlite \
    sentence-transformers faiss-cpu numpy scikit-learn pandas typer rich \
    jinja2 httpx matplotlib umap-learn hdbscan openai tiktoken pytest pytest-asyncio pytest-cov

# Copy source
COPY . .

# Run as non-root user
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

# Expose API port
EXPOSE 8000

# Default: run API server
CMD ["python", "-m", "uvicorn", "logbench.api.server:create_app", "--host", "0.0.0.0", "--port", "8000", "--factory"]
