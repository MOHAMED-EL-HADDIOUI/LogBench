"""Dataset versioning — date-based directory structure."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


class DatasetVersioning:
    """Manage versioned eval dataset directories."""

    def __init__(self, output_dir: str = "evals", version_format: str = "%Y-%m-%d") -> None:
        self.output_dir = Path(output_dir)
        self.version_format = version_format
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def current_version(self) -> str:
        """Generate version string from current date."""
        return datetime.now().strftime(self.version_format)

    def version_path(self, version: str) -> Path:
        """Get path for a specific version."""
        return self.output_dir / version

    def create_version(self, version: str | None = None) -> Path:
        """Create a new version directory."""
        ver = version or self.current_version()
        path = self.version_path(ver)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def list_versions(self) -> list[str]:
        """List all existing versions sorted chronologically."""
        versions = []
        for d in self.output_dir.iterdir():
            if d.is_dir() and not d.name.startswith("."):
                versions.append(d.name)
        return sorted(versions)

    def latest_version(self) -> str | None:
        """Get the most recent version."""
        versions = self.list_versions()
        return versions[-1] if versions else None

    def diff_versions(self, v1: str, v2: str) -> dict:
        """Compare two versions and return differences."""
        path1 = self.version_path(v1)
        path2 = self.version_path(v2)

        files1 = set(f.name for f in path1.glob("*.jsonl")) if path1.exists() else set()
        files2 = set(f.name for f in path2.glob("*.jsonl")) if path2.exists() else set()

        return {
            "v1": v1,
            "v2": v2,
            "added_files": list(files2 - files1),
            "removed_files": list(files1 - files2),
            "common_files": list(files1 & files2),
        }

    def get_version_stats(self, version: str) -> dict:
        """Get stats for a version directory."""
        path = self.version_path(version)
        if not path.exists():
            return {"version": version, "exists": False}

        jsonl_files = list(path.glob("*.jsonl"))
        total_items = 0
        for f in jsonl_files:
            with open(f) as fh:
                total_items += sum(1 for line in fh if line.strip())

        return {
            "version": version,
            "exists": True,
            "files": len(jsonl_files),
            "total_items": total_items,
            "file_names": [f.name for f in jsonl_files],
        }
