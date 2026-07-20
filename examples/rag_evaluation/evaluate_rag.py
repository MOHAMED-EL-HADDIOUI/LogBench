"""RAG Evaluation Example — evaluate a RAG system with LogBench."""

from logbench.rag_eval.retrieval import RetrievalEvaluator
from logbench.rag_eval.context import ContextEvaluator
from logbench.rag_eval.citation import CitationEvaluator
from logbench.rag_eval.answer import AnswerEvaluator


def main():
    # Sample RAG evaluation data
    test_cases = [
        {
            "query": "What is the refund policy?",
            "response": "Our refund policy allows returns within 30 days of purchase for a full refund.",
            "context": "Refund Policy: Items can be returned within 30 days of purchase for a full refund. Contact support for returns.",
            "retrieved_docs": ["doc_refund_policy", "doc_return_process", "doc_faq"],
            "relevant_docs": ["doc_refund_policy", "doc_return_process"],
        },
        {
            "query": "How do I reset my password?",
            "response": "Go to Settings > Security > Change Password. You'll receive a verification email.",
            "context": "Password Reset: Navigate to Settings, then Security, then Change Password. A verification email will be sent.",
            "retrieved_docs": ["doc_password_reset", "doc_account_settings"],
            "relevant_docs": ["doc_password_reset"],
        },
        {
            "query": "What are the API rate limits?",
            "response": "The API allows 1000 requests per minute for pro plans.",
            "context": "API Rate Limits: Free tier: 100 req/min. Pro: 1000 req/min. Enterprise: 10000 req/min.",
            "retrieved_docs": ["doc_api_limits", "doc_pricing"],
            "relevant_docs": ["doc_api_limits"],
        },
    ]

    # Initialize evaluators
    retrieval_eval = RetrievalEvaluator()
    context_eval = ContextEvaluator()
    citation_eval = CitationEvaluator()
    answer_eval = AnswerEvaluator()

    print("RAG Evaluation Results")
    print("=" * 50)

    # Evaluate each case
    all_results = []
    for case in test_cases:
        # Retrieval
        retrieval = retrieval_eval.evaluate(
            case["retrieved_docs"], case["relevant_docs"], k=5
        )

        # Context
        context = context_eval.evaluate(
            case["context"], case["query"], case["response"]
        )

        # Citations
        citation = citation_eval.evaluate(case["response"], case["context"])

        # Full answer
        answer = answer_eval.evaluate(
            case["query"], case["response"], case["context"]
        )

        result = {
            "query": case["query"],
            "retrieval": retrieval,
            "context": context,
            "citation": citation,
            "answer": answer,
        }
        all_results.append(result)

        print(f"\nQuery: {case['query']}")
        print(f"  Retrieval: Recall={retrieval['recall_at_k']:.0%} "
              f"Precision={retrieval['precision_at_k']:.0%} "
              f"MRR={retrieval['mrr']:.0%}")
        print(f"  Context:   Utilization={context['context_utilization']:.0%} "
              f"Groundedness={context['groundedness']:.0%}")
        print(f"  Answer:    Score={answer['overall_score']:.0%} "
              f"Grade={answer['quality_grade']}")

    # Aggregate
    avg_recall = sum(r["retrieval"]["recall_at_k"] for r in all_results) / len(all_results)
    avg_precision = sum(r["retrieval"]["precision_at_k"] for r in all_results) / len(all_results)
    avg_score = sum(r["answer"]["overall_score"] for r in all_results) / len(all_results)

    print("\n" + "=" * 50)
    print("Aggregate Results")
    print(f"  Avg Recall@5:    {avg_recall:.0%}")
    print(f"  Avg Precision@5: {avg_precision:.0%}")
    print(f"  Avg RAG Score:   {avg_score:.0%}")
    print(f"  Grade:           {'A' if avg_score > 0.85 else 'B' if avg_score > 0.7 else 'C'}")


if __name__ == "__main__":
    main()
