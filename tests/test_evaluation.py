"""Tests for RAG Evaluation service."""
import pytest
from app.services.evaluation import RAGEvaluator, get_evaluator


@pytest.fixture
def evaluator():
    """Create evaluator instance."""
    return RAGEvaluator("test-tenant")


class TestRAGEvaluator:
    """Test cases for RAG Evaluator."""

    def test_calculate_faithfulness_high(self, evaluator):
        """Test high faithfulness score."""
        response = "The revenue was 1 million dollars last quarter."
        contexts = ["The company reported revenue of 1 million dollars in Q4."]
        
        score = evaluator.calculate_faithfulness(response, contexts)
        
        assert score > 0.5
        assert score <= 1.0

    def test_calculate_faithfulness_low(self, evaluator):
        """Test low faithfulness when response not grounded."""
        response = "The sky is blue and grass is green."
        contexts = ["The company reported revenue of 1 million dollars."]
        
        score = evaluator.calculate_faithfulness(response, contexts)
        
        assert score < 0.5

    def test_calculate_faithfulness_empty(self, evaluator):
        """Test faithfulness with empty inputs."""
        assert evaluator.calculate_faithfulness("", []) == 0.0
        assert evaluator.calculate_faithfulness("test", []) == 0.0

    def test_calculate_relevancy_high(self, evaluator):
        """Test high relevancy score."""
        query = "What is the company revenue?"
        response = "The company revenue was $1M."
        
        score = evaluator.calculate_relevancy(query, response)
        
        assert score > 0.3

    def test_calculate_relevancy_low(self, evaluator):
        """Test low relevancy when response off-topic."""
        query = "What is the company revenue?"
        response = "The weather today is sunny and warm."
        
        score = evaluator.calculate_relevancy(query, response)
        
        assert score < 0.3

    def test_precision_at_k(self, evaluator):
        """Test precision@k calculation."""
        # All 3 retrieved are relevant
        assert evaluator.calculate_precision_at_k(3, 3) == 1.0
        
        # 2 out of 5 retrieved are relevant
        assert evaluator.calculate_precision_at_k(2, 5) == 0.4
        
        # None retrieved
        assert evaluator.calculate_precision_at_k(0, 0) == 0.0

    def test_recall(self, evaluator):
        """Test recall calculation."""
        # Retrieved all relevant
        assert evaluator.calculate_recall(5, 5) == 1.0
        
        # Retrieved half of relevant
        assert evaluator.calculate_recall(3, 6) == 0.5
        
        # No relevant documents
        assert evaluator.calculate_recall(0, 0) == 0.0

    @pytest.mark.asyncio
    async def test_evaluate_full(self, evaluator):
        """Test full evaluation."""
        result = await evaluator.evaluate(
            query="What is revenue?",
            response="Revenue is $1M based on the report.",
            contexts=["The report shows revenue of $1M."],
            latency_ms=450,
        )
        
        assert result.faithfulness >= 0
        assert result.faithfulness <= 1
        assert result.relevancy >= 0
        assert result.relevancy <= 1
        assert result.latency_ms == 450

    @pytest.mark.asyncio
    async def test_batch_evaluate(self, evaluator):
        """Test batch evaluation."""
        test_cases = [
            {
                "query": "What is revenue?",
                "response": "Revenue is $1M.",
                "contexts": ["Revenue: $1M"],
                "latency_ms": 400,
            },
            {
                "query": "Who is CEO?",
                "response": "John Smith is CEO.",
                "contexts": ["CEO: John Smith"],
                "latency_ms": 350,
            },
        ]
        
        result = await evaluator.batch_evaluate(test_cases)
        
        assert len(result["results"]) == 2
        assert "aggregate" in result
        assert result["aggregate"]["total_queries"] == 2


class TestEvaluatorFactory:
    """Test evaluator factory."""

    def test_get_evaluator_caches(self):
        """Test evaluator is cached per tenant."""
        eval1 = get_evaluator("tenant-1")
        eval2 = get_evaluator("tenant-1")
        
        assert eval1 is eval2

    def test_different_tenants_different_evaluators(self):
        """Test different tenants get different evaluators."""
        eval1 = get_evaluator("tenant-a")
        eval2 = get_evaluator("tenant-b")
        
        assert eval1 is not eval2
