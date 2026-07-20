#!/bin/bash
# LogBench certification suite — run all validation checks
set -euo pipefail

echo "=== LogBench Certification Suite ==="
echo ""

# 1. Unit tests
echo "1/6 Unit Tests"
python -m pytest tests/ -x -q --tb=short --cov=logbench --cov-report=term-missing
echo ""

# 2. Type checking
echo "2/6 Type Checking"
python -m mypy logbench/ --ignore-missing-imports --no-error-summary || true
echo ""

# 3. Linting
echo "3/6 Linting"
python -m ruff check logbench/ || true
echo ""

# 4. Security certification
echo "4/6 Security Certification"
python -c "
from logbench.security_cert.certifier import SecurityCertifier
cert = SecurityCertifier()
result = cert.run_full_certification()
print(f'Score: {result[\"overall_score\"]}/100 ({result[\"grade\"]})')
print(f'Status: {\"PASSED\" if result[\"passed\"] else \"FAILED\"}')
"
echo ""

# 5. Benchmarks
echo "5/6 Benchmarks"
python benchmarks/run_benchmarks.py 1000
echo ""

# 6. Integration tests
echo "6/6 Integration Tests"
python -m pytest tests/integration/ -x -q --tb=short || true
echo ""

echo "=== Certification Complete ==="
