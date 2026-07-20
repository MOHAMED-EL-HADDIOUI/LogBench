"""Tests for RAG evaluation framework."""

from logbench.rag_eval.retrieval import RetrievalEvaluator
from logbench.rag_eval.context import ContextEvaluator
from logbench.rag_eval.citation import CitationEvaluator
from logbench.rag_eval.answer import AnswerEvaluator


def test_retrieval_perfect():
    evaluator = RetrievalEvaluator()
    result = evaluator.evaluate(
        retrieved_docs=["doc1", "doc2", "doc3"],
        relevant_docs=["doc1", "doc2"],
        k=3,
    )
    assert result["recall_at_k"] == 1.0
    assert result["precision_at_k"] > 0.5


def test_retrieval_partial():
    evaluator = RetrievalEvaluator()
    result = evaluator.evaluate(
        retrieved_docs=["doc1", "doc_x", "doc_y"],
        relevant_docs=["doc1", "doc2"],
        k=3,
    )
    assert result["recall_at_k"] == 0.5


def test_context_evaluation():
    evaluator = ContextEvaluator()
    result = evaluator.evaluate(
        context="Python is a programming language used for web development.",
        query="What is Python?",
        response="Python is a programming language.",
    )
    assert result["context_relevance"] > 0
    assert result["groundedness"] > 0


def test_citation_evaluation():
    evaluator = CitationEvaluator()
    result = evaluator.evaluate(
        response="Python was created by Guido [1]. It is used for AI [2].",
        context="Python was created by Guido van Rossum. It is widely used for AI.",
    )
    assert result["has_citations"] is True
    assert result["citation_count"] == 2


def test_answer_evaluation():
    evaluator = AnswerEvaluator()
    result = evaluator.evaluate(
        query="What is Python?",
        response="Python is a programming language created by Guido van Rossum.",
        context="Python is a programming language. Guido van Rossum created it in 1991.",
    )
    assert result["overall_score"] > 0.4
    assert result["quality_grade"] in ("A", "B", "C")
