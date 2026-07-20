 Evals — "LogBench"
Generator that builds test sets from real production logs
Pulls real queries and responses from production traces, clusters them by similarity to surface edge cases, then runs an LLM-as-judge pass to auto-label each cluster. The test set grows weekly from what users actually asked, instead of staying frozen at a handful of hand-picked examples.

Stack: Python, vector store for clustering, LLM judge with a rubric prompt, versioned JSONL test sets
Key features: automatic edge-case clustering, LLM-as-judge + human spot-check, versioned eval sets, regression detection across model versions
Why it matters: an eval set is only useful if it reflects real usage — a hand-written one goes stale fast