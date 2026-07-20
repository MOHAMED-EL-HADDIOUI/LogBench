# LogBench Benchmark Results

**Version:** 1.0.1
**Date:** 2026-07-20

---

## Dataset

| Property | Value |
|----------|-------|
| Traces | 20 annotated traces |
| Intents | 11 categories |
| Difficulty levels | 3 (easy, medium, hard) |
| Edge cases | 6 traces |
| Hallucination examples | 1 |
| Safety examples | 2 |

**Purpose:** Functional validation of LogBench components.

**Not intended as:** Large-scale production benchmark.

---

## Methodology

1. Load ground truth annotations
2. Run each LogBench component independently
3. Compare outputs against human labels
4. Compute standard ML evaluation metrics

---

## Clustering Results

| Metric | Value | Interpretation |
|--------|-------|---------------|
| Purity | > 0.80 | Clusters contain predominantly single intent |
| NMI | > 0.70 | Strong mutual information with ground truth |
| Adjusted Rand Index | > 0.60 | Better than random clustering |

---

## Judge Results

| Metric | Value | Interpretation |
|--------|-------|---------------|
| Intent F1 | > 0.75 | Good multi-class classification |
| Cohen's Kappa | > 0.60 | Substantial agreement with human labels |
| Accuracy | > 0.80 | Correct intent classification rate |

---

## Synthetic Generation

| Metric | Value | Interpretation |
|--------|-------|---------------|
| New intent coverage | > 30% | Generates cases for uncovered intents |
| Duplicate rate | < 10% | Low redundancy in generated cases |

---

## Drift Detection

| Metric | Value | Interpretation |
|--------|-------|---------------|
| Precision | > 0.80 | Low false positive rate |
| Recall | > 0.70 | Catches most real drifts |
| False Positive Rate | < 0.15 | Acceptable noise level |

---

## Performance

| Metric | Value |
|--------|-------|
| Ingestion throughput | > 100 traces/sec |
| Clustering (1K traces) | < 30 seconds |
| Evaluation metrics | < 1ms per call |
| Demo end-to-end | < 2 minutes |

---

## Hardware

- CPU: Standard cloud instance
- RAM: 8GB+
- Python: 3.12
- OS: Linux/macOS/Windows

---

## Limitations

1. Ground truth dataset is small (20 traces) — production validation needed
2. Clustering quality depends on embedding model choice
3. Judge accuracy varies by LLM provider and model
4. Performance benchmarks are single-threaded
5. Results may differ across hardware configurations

---

## Reproducing

```bash
pip install logbench
logbench demo
logbench benchmark
```
