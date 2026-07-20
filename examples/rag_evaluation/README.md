# RAG Evaluation Example

Evaluates a Retrieval-Augmented Generation system using LogBench's RAG evaluation framework.

## Files

- `rag_traces.jsonl` — Sample RAG traces with context and retrieved documents
- `evaluate_rag.py` — Full RAG evaluation script
- `results.json` — Evaluation results

## Run

```bash
pip install logbench
python evaluate_rag.py
```

## What It Does

1. Loads RAG traces with context and retrieval metadata
2. Evaluates retrieval quality (Recall@K, Precision@K, MRR, NDCG)
3. Evaluates context utilization and groundedness
4. Evaluates citation correctness
5. Computes overall RAG quality score
6. Generates a report

## Expected Output

```
RAG Evaluation Results
======================
Retrieval:   Recall@5=85.0%  Precision@5=60.0%  MRR=75.0%  NDCG=72.0%
Context:     Utilization=78.0%  Groundedness=82.0%
Citations:   Accuracy=90.0%  Count=2.3 avg
Answer:      Score=81.0%  Grade=B
```
