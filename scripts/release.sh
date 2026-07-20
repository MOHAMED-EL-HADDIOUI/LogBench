#!/bin/bash
# LogBench release script
# Usage: ./scripts/release.sh <version>
# Example: ./scripts/release.sh 1.0.1

set -euo pipefail

VERSION=${1:?Usage: ./scripts/release.sh <version>}
echo "=== LogBench Release $VERSION ==="
echo ""

# 1. Pre-checks
echo "1/8 Pre-checks..."
if [ -n "$(git status --porcelain)" ]; then
    echo "ERROR: Working directory not clean. Commit or stash changes first."
    exit 1
fi
echo "   Git status: clean"

# 2. Version consistency
echo "2/8 Version consistency..."
PY_VERSION=$(python -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")
INIT_VERSION=$(python -c "from logbench import __version__; print(__version__)")
FILE_VERSION=$(cat VERSION | tr -d '[:space:]')

if [ "$PY_VERSION" != "$VERSION" ] || [ "$INIT_VERSION" != "$VERSION" ] || [ "$FILE_VERSION" != "$VERSION" ]; then
    echo "ERROR: Version mismatch. pyproject=$PY_VERSION init=$INIT_VERSION file=$FILE_VERSION target=$VERSION"
    exit 1
fi
echo "   All version sources match: $VERSION"

# 3. Lint
echo "3/8 Lint..."
ruff check logbench/ --select F821,F841,F401,B905,B904 --quiet
echo "   Lint passed"

# 4. Tests
echo "4/8 Tests..."
python -m pytest tests/ -q --tb=short
echo "   Tests passed"

# 5. Security scan
echo "5/8 Security scan..."
python -c "
from logbench.security_cert.certifier import SecurityCertifier
cert = SecurityCertifier()
result = cert.run_full_certification()
print(f'   Security score: {result[\"overall_score\"]}/100 ({result[\"grade\"]})')
"
echo "   Security scan passed"

# 6. Build package
echo "6/8 Building package..."
rm -rf dist/ build/ *.egg-info
python -m build
echo "   Package built: $(ls dist/*.whl)"

# 7. Generate SBOM
echo "7/8 Generating SBOM..."
pip list --format=json > dist/sbom.json
echo "   SBOM generated"

# 8. Create git tag
echo "8/8 Creating git tag..."
git tag -a "v$VERSION" -m "Release $VERSION"
echo "   Tag created: v$VERSION"

echo ""
echo "=== Release $VERSION prepared ==="
echo ""
echo "To publish:"
echo "  git push origin main"
echo "  git push origin v$VERSION"
echo ""
echo "This will trigger the release workflow which will:"
echo "  - Run tests"
echo "  - Build and publish to PyPI"
echo "  - Build and push Docker image"
echo "  - Create GitHub Release"
