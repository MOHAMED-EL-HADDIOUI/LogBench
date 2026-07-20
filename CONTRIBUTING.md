# Contributing to LogBench

## Development Setup

```bash
git clone https://github.com/logbench/logbench.git
cd logbench
pip install -e ".[dev]"
```

## Running Tests

```bash
pytest tests/ -v
```

## Code Style

- Python 3.12+
- Type hints required
- ruff for linting
- mypy for type checking
- 90%+ test coverage target

## Pull Requests

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Write tests for new code
4. Ensure all tests pass
5. Update documentation if needed
6. Submit a pull request

## Commit Messages

Use conventional commits:
- `feat: add new feature`
- `fix: resolve bug`
- `docs: update documentation`
- `test: add tests`
- `refactor: restructure code`

## Architecture Decisions

Document significant decisions in `docs/` as ADRs.
