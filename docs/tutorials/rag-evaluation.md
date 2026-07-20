# RAG Evaluation Tutorial

This tutorial shows how to evaluate a Retrieval-Augmented Generation system using LogBench.

## Prerequisites

- LogBench installed (`pip install logbench`)
- An OpenAI API key (or other LLM provider)

## Step 1: Prepare Your RAG Data

Create a JSONL file with RAG traces:

```jsonl
{"trace_id":"rag001","user_query":"What is the refund policy?","assistant_response":"Our refund policy allows returns within 30 days...","model":"gpt-4o","metadata":{"context":"Refund Policy: Items can be returned within 30 days...","retrieved_docs":["doc_refund_policy","doc_return_process"]}}
{"trace_id":"rag002","user_query":"How do I cancel my subscription?","assistant_response":"To cancel, go to Settings > Subscription > Cancel.","model":"gpt-4o","metadata":{"context":"Subscription Management: Users can cancel from settings..."}}
```

## Step 2: Ingest and Cluster

```bash
logbench ingest rag_traces.jsonl
logbench cluster
```

## Step 3: Evaluate RAG Quality

Use the Python API for detailed RAG evaluation:

```python
from logbench.rag_eval import RetrievalEvaluator, ContextEvaluator, CitationEvaluator, AnswerEvaluator

# Evaluate retrieval quality
retrieval = RetrievalEvaluator()
result = retrieval.evaluate(
    retrieved_docs=["doc_refund", "doc_return", "doc_faq"],
    relevant_docs=["doc_refund", "doc_return"],
    k=3,
)
print(f"Recall@3: {result['recall_at_k']:.2%}")
print(f"Precision@3: {result['precision_at_k']:.2%}")
print(f"MRR: {result['mrr']:.2%}")
print(f"NDCG@3: {result['ndcg_at_k']:.2%}")

# Evaluate context quality
context_eval = ContextEvaluator()
ctx_result = context_eval.evaluate(
    context="Refund Policy: Items can be returned within 30 days of purchase.",
    query="What is the refund policy?",
    response="Our refund policy allows returns within 30 days.",
)
print(f"Context utilization: {ctx_result['context_utilization']:.2%}")
print(f"Groundedness: {ctx_result['groundedness']:.2%}")

# Evaluate citation quality
citation_eval = CitationEvaluator()
cite_result = citation_eval.evaluate(
    response="According to our policy [1], returns are accepted within 30 days.",
    context="Refund Policy: Items can be returned within 30 days.",
)
print(f"Has citations: {cite_result['has_citations']}")
print(f"Citation accuracy: {cite_result['citation_accuracy']:.2%}")

# Full answer evaluation
answer_eval = AnswerEvaluator()
answer_result = answer_eval.evaluate(
    query="What is the refund policy?",
    response="Our refund policy allows returns within 30 days of purchase.",
    context="Refund Policy: Items can be returned within 30 days of purchase for a full refund.",
)
print(f"Overall score: {answer_result['overall_score']:.2%}")
print(f"Grade: {answer_result['quality_grade']}")
```

## Step 4: Run via API

```bash
curl -X POST http://localhost:8000/api/v2/rag/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the refund policy?",
    "response": "Our refund policy allows returns within 30 days.",
    "context": "Refund Policy: Items can be returned within 30 days.",
    "retrieved_docs": ["doc_refund", "doc_return"]
  }'
```

## Metrics Explained

| Metric | What it Measures | Good Score |
|--------|-----------------|------------|
| Recall@K | How many relevant docs were retrieved | > 0.8 |
| Precision@K | How many retrieved docs are relevant | > 0.6 |
| MRR | Rank of first relevant result | > 0.7 |
| NDCG@K | Ranking quality | > 0.7 |
| Groundedness | Response grounded in context | > 0.8 |
| Citation accuracy | Citations point to real sources | > 0.9 |

## Step 5: CI/CD Integration

Add RAG evaluation to your pipeline:

```yaml
# .github/workflows/rag-eval.yml
- name: Evaluate RAG
  run: |
    curl -X POST $LOGBENCH_URL/api/v2/rag/evaluate \
      -H "Content-Type: application/json" \
      -d @test_cases.json | \
    python -c "
    import sys, json
    r = json.load(sys.stdin)
    if r['overall_score'] < 0.7:
        print(f'FAIL: RAG score {r[\"overall_score\"]:.2%} < 70%')
        sys.exit(1)
    print(f'PASS: RAG score {r[\"overall_score\"]:.2%}')
    "
```
