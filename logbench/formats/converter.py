"""Format converter — import/export between evaluation formats."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path

from logbench.models import EvalItem

logger = logging.getLogger(__name__)


class FormatConverter:
    """Convert evaluation data between standard formats."""

    # ── Export ─────────────────────────────────────────────────────────

    @staticmethod
    def to_jsonl(items: list[EvalItem], path: str | Path) -> int:
        """Export to JSONL."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w") as f:
            for item in items:
                f.write(json.dumps(item.model_dump(), ensure_ascii=False) + "\n")
        return len(items)

    @staticmethod
    def to_csv(items: list[EvalItem], path: str | Path) -> int:
        """Export to CSV."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not items:
            return 0
        fields = list(items[0].model_dump().keys())
        with open(p, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for item in items:
                writer.writerow(item.model_dump())
        return len(items)

    @staticmethod
    def to_parquet(items: list[EvalItem], path: str | Path) -> int:
        """Export to Parquet."""
        try:
            import pandas as pd
            data = [item.model_dump() for item in items]
            df = pd.DataFrame(data)
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(p, index=False)
            return len(items)
        except ImportError:
            logger.warning("pandas/pyarrow not installed — falling back to JSONL")
            return FormatConverter.to_jsonl(items, Path(str(path).replace(".parquet", ".jsonl")))

    @staticmethod
    def to_hf_dataset(items: list[EvalItem], path: str | Path) -> int:
        """Export to Hugging Face Datasets format."""
        try:
            from datasets import Dataset
            data = [item.model_dump() for item in items]
            dataset = Dataset.from_list(data)
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            dataset.save_to_disk(str(p))
            return len(items)
        except ImportError:
            logger.warning("datasets not installed — falling back to JSONL")
            return FormatConverter.to_jsonl(items, Path(str(path).replace(".arrow", ".jsonl")))

    @staticmethod
    def to_langsmith(items: list[EvalItem], path: str | Path) -> int:
        """Export to LangSmith-compatible format."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        langsmith_data = []
        for item in items:
            langsmith_data.append({
                "run_id": item.id,
                "inputs": {"question": item.prompt},
                "outputs": {"answer": item.expected_behavior},
                "label": item.label,
                "metadata": {"difficulty": item.difficulty, "edge_case": item.edge_case},
            })
        with open(p, "w") as f:
            json.dump(langsmith_data, f, indent=2, ensure_ascii=False)
        return len(items)

    @staticmethod
    def to_mlflow_artifact(items: list[EvalItem], run_id: str, artifact_path: str = "evals") -> int:
        """Log eval dataset as MLflow artifact."""
        try:
            import mlflow
            data = [item.model_dump() for item in items]
            mlflow.log_dict({"items": data, "count": len(data)}, f"{artifact_path}/eval_dataset.json")
            return len(items)
        except ImportError:
            logger.warning("mlflow not installed")
            return 0

    # ── Import ─────────────────────────────────────────────────────────

    @staticmethod
    def from_jsonl(path: str | Path) -> list[EvalItem]:
        """Import from JSONL."""
        items = []
        p = Path(path)
        if not p.exists():
            return items
        with open(p) as f:
            for line in f:
                line = line.strip()
                if line:
                    items.append(EvalItem(**json.loads(line)))
        return items

    @staticmethod
    def from_csv(path: str | Path) -> list[EvalItem]:
        """Import from CSV."""
        items = []
        with open(path) as f:
            reader = csv.DictReader(f)
            for row in reader:
                items.append(EvalItem(**row))
        return items

    @staticmethod
    def from_parquet(path: str | Path) -> list[EvalItem]:
        """Import from Parquet."""
        try:
            import pandas as pd
            df = pd.read_parquet(path)
            return [EvalItem(**row) for row in df.to_dict(orient="records")]
        except ImportError:
            logger.warning("pandas/pyarrow not installed")
            return []

    @staticmethod
    def from_langsmith(path: str | Path) -> list[EvalItem]:
        """Import from LangSmith export."""
        with open(path) as f:
            data = json.load(f)
        items = []
        for entry in data:
            items.append(EvalItem(
                id=entry.get("run_id", ""),
                prompt=entry.get("inputs", {}).get("question", ""),
                expected_behavior=entry.get("outputs", {}).get("answer", ""),
                label=entry.get("label", ""),
                difficulty=entry.get("metadata", {}).get("difficulty", "medium"),
                edge_case=entry.get("metadata", {}).get("edge_case", False),
            ))
        return items

    @staticmethod
    def from_hf_dataset(path: str | Path) -> list[EvalItem]:
        """Import from Hugging Face Datasets."""
        try:
            from datasets import load_from_disk
            dataset = load_from_disk(str(path))
            return [EvalItem(**row) for row in dataset.to_dict(orient="records")]
        except (ImportError, Exception) as e:
            logger.warning("Failed to load HF dataset: %s", e)
            return []

    # ── Detect & Auto-Convert ──────────────────────────────────────────

    @staticmethod
    def detect_format(path: str | Path) -> str:
        """Detect file format from extension."""
        p = Path(path)
        ext = p.suffix.lower()
        format_map = {
            ".jsonl": "jsonl", ".json": "jsonl",
            ".csv": "csv", ".parquet": "parquet", ".pq": "parquet",
        }
        if ext in format_map:
            return format_map[ext]
        # Check for HF dataset directory
        if p.is_dir() and (p / "dataset_info.json").exists():
            return "hf_dataset"
        return "unknown"

    @classmethod
    def auto_import(cls, path: str | Path) -> list[EvalItem]:
        """Auto-detect format and import."""
        fmt = cls.detect_format(path)
        importers = {
            "jsonl": cls.from_jsonl,
            "csv": cls.from_csv,
            "parquet": cls.from_parquet,
            "hf_dataset": cls.from_hf_dataset,
        }
        importer = importers.get(fmt)
        if importer:
            return importer(path)
        logger.warning("Unknown format for %s", path)
        return []

    @classmethod
    def convert(cls, input_path: str | Path, output_path: str | Path) -> int:
        """Convert between any supported formats."""
        items = cls.auto_import(input_path)
        out_fmt = cls.detect_format(output_path)
        exporters = {
            "jsonl": cls.to_jsonl,
            "csv": cls.to_csv,
            "parquet": cls.to_parquet,
        }
        exporter = exporters.get(out_fmt)
        if exporter:
            return exporter(items, output_path)
        logger.warning("Unknown output format: %s", out_fmt)
        return 0
