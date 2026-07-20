"""Ground-truth benchmark — compares LogBench outputs against human-labeled data."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class GroundTruthBenchmark:
    """Evaluate LogBench components against human-labeled ground truth."""

    def __init__(self, ground_truth_path: str | Path | None = None) -> None:
        self.ground_truth: list[dict[str, Any]] = []
        if ground_truth_path:
            self.load_ground_truth(ground_truth_path)

    def load_ground_truth(self, path: str | Path) -> int:
        """Load human-labeled ground truth dataset."""
        p = Path(path)
        if not p.exists():
            logger.warning("Ground truth file not found: %s", p)
            return 0

        with open(p) as f:
            self.ground_truth = json.loads(f.read())

        logger.info("Loaded %d ground truth items", len(self.ground_truth))
        return len(self.ground_truth)

    # ── Clustering Metrics ────────────────────────────────────────────

    def evaluate_clustering(
        self,
        predicted_labels: list[int],
        ground_truth_labels: list[str],
    ) -> dict[str, Any]:
        """Evaluate clustering quality against human-labeled intents.

        Metrics: Purity, NMI, Adjusted Rand Index, Silhouette Score.
        """
        n = len(predicted_labels)
        if n == 0:
            return {"error": "empty_input"}

        # Purity: fraction of items in the majority class per cluster
        purity = self._purity(predicted_labels, ground_truth_labels)

        # Normalized Mutual Information
        nmi = self._nmi(predicted_labels, ground_truth_labels)

        # Adjusted Rand Index
        ari = self._adjusted_rand_index(predicted_labels, ground_truth_labels)

        return {
            "n_items": n,
            "n_clusters": len(set(predicted_labels)),
            "n_ground_truth_classes": len(set(ground_truth_labels)),
            "purity": round(purity, 4),
            "nmi": round(nmi, 4),
            "adjusted_rand_index": round(ari, 4),
            "grade": self._cluster_grade(purity, nmi, ari),
        }

    def _purity(self, predicted: list[int], truth: list[str]) -> float:
        """Cluster purity — fraction correctly assigned per cluster."""
        clusters: dict[int, dict[str, int]] = {}
        for p, t in zip(predicted, truth, strict=False):
            clusters.setdefault(p, {})
            clusters[p][t] = clusters[p].get(t, 0) + 1

        total_correct = sum(max(counts.values()) for counts in clusters.values())
        return total_correct / max(len(predicted), 1)

    def _nmi(self, predicted: list[int], truth: list[str]) -> float:
        """Normalized Mutual Information."""
        n = len(predicted)
        if n == 0:
            return 0.0

        # Build contingency table
        pred_classes = set(predicted)
        truth_classes = set(truth)

        # Mutual information
        mi = 0.0
        for pc in pred_classes:
            for tc in truth_classes:
                n_ij = sum(1 for p, t in zip(predicted, truth, strict=False) if p == pc and t == tc)
                if n_ij == 0:
                    continue
                n_p = sum(1 for p in predicted if p == pc)
                n_t = sum(1 for t in truth if t == tc)
                mi += (n_ij / n) * math.log2((n * n_ij) / (n_p * n_t))

        # Entropies
        h_pred = -sum(
            (sum(1 for p in predicted if p == pc) / n) *
            math.log2(max(sum(1 for p in predicted if p == pc) / n, 1e-10))
            for pc in pred_classes
        )
        h_truth = -sum(
            (sum(1 for t in truth if t == tc) / n) *
            math.log2(max(sum(1 for t in truth if t == tc) / n, 1e-10))
            for tc in truth_classes
        )

        if h_pred + h_truth == 0:
            return 1.0

        return 2 * mi / (h_pred + h_truth)

    def _adjusted_rand_index(self, predicted: list[int], truth: list[str]) -> bool:
        """Adjusted Rand Index (simplified)."""
        n = len(predicted)
        if n < 2:
            return 0.0

        # Convert to pair-based comparison
        pred_labels = list(predicted)
        truth_labels = list(truth)

        # Count pairs
        tp = 0  # same cluster AND same label
        fp = 0  # same cluster, different label
        fn = 0  # different cluster, same label
        tn = 0  # different cluster, different label

        for i in range(n):
            for j in range(i + 1, n):
                same_pred = pred_labels[i] == pred_labels[j]
                same_truth = truth_labels[i] == truth_labels[j]
                if same_pred and same_truth:
                    tp += 1
                elif same_pred and not same_truth:
                    fp += 1
                elif not same_pred and same_truth:
                    fn += 1
                else:
                    tn += 1

        total = tp + fp + fn + tn
        if total == 0:
            return 0.0

        # Expected index
        sum_comb_c = sum(
            (sum(1 for p in pred_labels if p == c) * (sum(1 for p in pred_labels if p == c) - 1)) / 2
            for c in set(pred_labels)
        )
        sum_comb_k = sum(
            (sum(1 for t in truth_labels if t == c) * (sum(1 for t in truth_labels if t == c) - 1)) / 2
            for c in set(truth_labels)
        )

        expected = (sum_comb_c * sum_comb_k) / max(total, 1)
        max_index = (sum_comb_c + sum_comb_k) / 2

        if max_index == expected:
            return 0.0

        return (tp - expected) / (max_index - expected)

    def _cluster_grade(self, purity: float, nmi: float, ari: float) -> str:
        avg = (purity + nmi + max(0, ari)) / 3
        if avg > 0.85:
            return "A"
        elif avg > 0.7:
            return "B"
        elif avg > 0.5:
            return "C"
        elif avg > 0.3:
            return "D"
        return "F"

    # ── Judge Metrics ─────────────────────────────────────────────────

    def evaluate_judge(
        self,
        predicted_labels: list[str],
        ground_truth_labels: list[str],
        predicted_difficulties: list[str] | None = None,
        ground_truth_difficulties: list[str] | None = None,
    ) -> dict[str, Any]:
        """Evaluate LLM judge against human annotations.

        Metrics: Accuracy, Precision, Recall, F1, Cohen's Kappa.
        """
        # Intent classification metrics
        intent_metrics = self._classification_metrics(predicted_labels, ground_truth_labels)

        # Difficulty metrics
        difficulty_metrics = {}
        if predicted_difficulties and ground_truth_difficulties:
            difficulty_metrics = self._classification_metrics(
                predicted_difficulties, ground_truth_difficulties
            )

        # Cohen's Kappa for inter-annotator agreement
        kappa = self._cohens_kappa(predicted_labels, ground_truth_labels)

        return {
            "intent": intent_metrics,
            "difficulty": difficulty_metrics,
            "cohens_kappa": round(kappa, 4),
            "n_samples": len(predicted_labels),
            "grade": self._judge_grade(intent_metrics.get("f1", 0), kappa),
        }

    def _classification_metrics(
        self, predicted: list[str], truth: list[str]
    ) -> dict[str, float]:
        """Compute precision, recall, F1, accuracy for multi-class classification."""
        classes = set(truth) | set(predicted)
        total = len(truth)

        if total == 0:
            return {"accuracy": 0, "precision": 0, "recall": 0, "f1": 0}

        # Per-class metrics
        precisions = []
        recalls = []
        f1s = []

        for cls in classes:
            tp = sum(1 for p, t in zip(predicted, truth, strict=False) if p == cls and t == cls)
            fp = sum(1 for p, t in zip(predicted, truth, strict=False) if p == cls and t != cls)
            fn = sum(1 for p, t in zip(predicted, truth, strict=False) if p != cls and t == cls)

            precision = tp / max(tp + fp, 1)
            recall = tp / max(tp + fn, 1)
            f1 = 2 * precision * recall / max(precision + recall, 1e-10)

            precisions.append(precision)
            recalls.append(recall)
            f1s.append(f1)

        accuracy = sum(1 for p, t in zip(predicted, truth, strict=False) if p == t) / max(total, 1)

        return {
            "accuracy": round(accuracy, 4),
            "precision": round(sum(precisions) / len(precisions), 4) if precisions else 0,
            "recall": round(sum(recalls) / len(recalls), 4) if recalls else 0,
            "f1": round(sum(f1s) / len(f1s), 4) if f1s else 0,
        }

    def _cohens_kappa(self, predicted: list[str], truth: list[str]) -> float:
        """Cohen's Kappa for inter-rater agreement."""
        n = len(predicted)
        if n == 0:
            return 0.0

        classes = set(predicted) | set(truth)

        # Observed agreement
        po = sum(1 for p, t in zip(predicted, truth, strict=False) if p == t) / n

        # Expected agreement
        pe = 0.0
        for cls in classes:
            p_pred = sum(1 for p in predicted if p == cls) / n
            p_truth = sum(1 for t in truth if t == cls) / n
            pe += p_pred * p_truth

        if pe == 1:
            return 1.0

        return (po - pe) / (1 - pe)

    def _judge_grade(self, f1: float, kappa: float) -> str:
        score = (f1 + max(0, kappa)) / 2
        if score > 0.85:
            return "A"
        elif score > 0.7:
            return "B"
        elif score > 0.5:
            return "C"
        elif score > 0.3:
            return "D"
        return "F"

    # ── Synthetic Generation Metrics ──────────────────────────────────

    def evaluate_synthetic(
        self,
        synthetic_items: list[dict[str, Any]],
        existing_intents: set[str],
        human_labels: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Evaluate synthetic test generation quality."""
        if not synthetic_items:
            return {"error": "no_synthetic_items"}

        # New intent coverage
        new_intents = set()
        for item in synthetic_items:
            intent = item.get("label", "")
            if intent and intent not in existing_intents:
                new_intents.add(intent)

        coverage = len(new_intents) / max(len(existing_intents | new_intents), 1)

        # Duplicate detection
        prompts = [item.get("prompt", "") for item in synthetic_items]
        unique_prompts = set(prompts)
        duplicate_rate = 1 - len(unique_prompts) / max(len(prompts), 1)

        # Acceptance rate (if human labels provided)
        acceptance_rate = 0.0
        if human_labels:
            accepted = sum(1 for label in human_labels if label.get("accepted", False))
            acceptance_rate = accepted / max(len(human_labels), 1)

        return {
            "total_generated": len(synthetic_items),
            "new_intents": len(new_intents),
            "intent_coverage": round(coverage, 4),
            "duplicate_rate": round(duplicate_rate, 4),
            "acceptance_rate": round(acceptance_rate, 4),
            "grade": self._synthetic_grade(coverage, duplicate_rate, acceptance_rate),
        }

    def _synthetic_grade(self, coverage: float, dup_rate: float, acceptance: float) -> str:
        score = coverage * 0.4 + (1 - dup_rate) * 0.3 + acceptance * 0.3
        if score > 0.8:
            return "A"
        elif score > 0.6:
            return "B"
        elif score > 0.4:
            return "C"
        return "D"

    # ── Drift Detection Metrics ───────────────────────────────────────

    def evaluate_drift(
        self,
        detected_drifts: list[dict[str, Any]],
        ground_truth_drifts: list[dict[str, Any]],
        total_periods: int = 30,
    ) -> dict[str, Any]:
        """Evaluate drift detection quality.

        Metrics: Precision, Recall, FPR, Detection Latency.
        """
        # Match detections to ground truth
        detected_set = {
            (d.get("metric"), d.get("period")) for d in detected_drifts
        }
        truth_set = {
            (d.get("metric"), d.get("period")) for d in ground_truth_drifts
        }

        tp = len(detected_set & truth_set)
        fp = len(detected_set - truth_set)
        fn = len(truth_set - detected_set)
        tn = total_periods - len(detected_set | truth_set)

        precision = tp / max(tp + fp, 1)
        recall = tp / max(tp + fn, 1)
        fpr = fp / max(fp + tn, 1)
        f1 = 2 * precision * recall / max(precision + recall, 1e-10)

        return {
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "true_negatives": tn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "false_positive_rate": round(fpr, 4),
            "f1": round(f1, 4),
            "grade": self._drift_grade(precision, recall, fpr),
        }

    def _drift_grade(self, precision: float, recall: float, fpr: float) -> str:
        score = precision * 0.4 + recall * 0.4 + (1 - fpr) * 0.2
        if score > 0.85:
            return "A"
        elif score > 0.7:
            return "B"
        elif score > 0.5:
            return "C"
        return "D"
