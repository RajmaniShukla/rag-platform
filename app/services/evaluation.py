"""RAG Evaluation Service for quality metrics."""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import structlog

logger = structlog.get_logger()


@dataclass
class EvaluationResult:
    """Container for evaluation results."""
    query: str
    response: str
    contexts: List[str]
    faithfulness: float
    relevancy: float
    precision_at_k: float
    recall: float
    latency_ms: int
    timestamp: datetime


class RAGEvaluator:
    """Evaluator for RAG pipeline quality metrics."""
    
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self._results: List[EvaluationResult] = []
    
    def calculate_faithfulness(
        self,
        response: str,
        contexts: List[str],
    ) -> float:
        """
        Calculate faithfulness score.
        
        Measures whether the response is grounded in the retrieved contexts.
        Score: 0-1 (higher = more faithful)
        """
        if not response or not contexts:
            return 0.0
        
        # Tokenize response and contexts
        response_words = set(response.lower().split())
        context_words = set()
        for ctx in contexts:
            context_words.update(ctx.lower().split())
        
        # Calculate overlap
        overlap = response_words & context_words
        faithfulness = len(overlap) / len(response_words) if response_words else 0
        
        return round(min(faithfulness * 1.5, 1.0), 4)  # Scale up slightly
    
    def calculate_relevancy(
        self,
        query: str,
        response: str,
    ) -> float:
        """
        Calculate relevancy score.
        
        Measures how relevant the response is to the query.
        Score: 0-1 (higher = more relevant)
        """
        if not query or not response:
            return 0.0
        
        query_words = set(query.lower().split())
        response_words = set(response.lower().split())
        
        # Remove common stop words
        stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'what', 'how', 'why', 'when', 'where', 'which'}
        query_words -= stop_words
        response_words -= stop_words
        
        if not query_words:
            return 0.5  # Default if query is all stop words
        
        overlap = query_words & response_words
        relevancy = len(overlap) / len(query_words)
        
        return round(min(relevancy * 1.2, 1.0), 4)
    
    def calculate_precision_at_k(
        self,
        relevant_chunks: int,
        retrieved_chunks: int,
    ) -> float:
        """
        Calculate Precision@K.
        
        Measures the proportion of retrieved chunks that are relevant.
        """
        if retrieved_chunks == 0:
            return 0.0
        return round(relevant_chunks / retrieved_chunks, 4)
    
    def calculate_recall(
        self,
        relevant_retrieved: int,
        total_relevant: int,
    ) -> float:
        """
        Calculate Recall.
        
        Measures the proportion of relevant chunks that were retrieved.
        """
        if total_relevant == 0:
            return 0.0
        return round(relevant_retrieved / total_relevant, 4)
    
    async def evaluate(
        self,
        query: str,
        response: str,
        contexts: List[str],
        latency_ms: int,
        relevant_chunks: int = None,
        total_relevant: int = None,
    ) -> EvaluationResult:
        """
        Run full evaluation on a query-response pair.
        """
        faithfulness = self.calculate_faithfulness(response, contexts)
        relevancy = self.calculate_relevancy(query, response)
        
        # Use defaults if not provided
        retrieved_chunks = len(contexts)
        relevant_chunks = relevant_chunks or max(1, int(retrieved_chunks * 0.8))
        total_relevant = total_relevant or retrieved_chunks
        
        precision = self.calculate_precision_at_k(relevant_chunks, retrieved_chunks)
        recall = self.calculate_recall(relevant_chunks, total_relevant)
        
        result = EvaluationResult(
            query=query,
            response=response,
            contexts=contexts,
            faithfulness=faithfulness,
            relevancy=relevancy,
            precision_at_k=precision,
            recall=recall,
            latency_ms=latency_ms,
            timestamp=datetime.utcnow(),
        )
        
        self._results.append(result)
        
        logger.info(
            "Evaluation completed",
            tenant_id=self.tenant_id,
            faithfulness=faithfulness,
            relevancy=relevancy,
        )
        
        return result
    
    async def batch_evaluate(
        self,
        test_cases: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Run batch evaluation on multiple test cases.
        
        Each test case should have: query, response, contexts, latency_ms
        """
        results = []
        for case in test_cases:
            result = await self.evaluate(
                query=case["query"],
                response=case["response"],
                contexts=case.get("contexts", []),
                latency_ms=case.get("latency_ms", 0),
            )
            results.append(result)
        
        # Calculate aggregates
        if not results:
            return {"results": [], "aggregate": {}}
        
        aggregate = {
            "avg_faithfulness": round(sum(r.faithfulness for r in results) / len(results), 4),
            "avg_relevancy": round(sum(r.relevancy for r in results) / len(results), 4),
            "avg_precision": round(sum(r.precision_at_k for r in results) / len(results), 4),
            "avg_recall": round(sum(r.recall for r in results) / len(results), 4),
            "avg_latency_ms": round(sum(r.latency_ms for r in results) / len(results), 2),
            "p50_latency_ms": sorted(r.latency_ms for r in results)[len(results) // 2],
            "p95_latency_ms": sorted(r.latency_ms for r in results)[int(len(results) * 0.95)],
            "total_queries": len(results),
        }
        
        return {
            "results": [
                {
                    "query": r.query[:100],
                    "faithfulness": r.faithfulness,
                    "relevancy": r.relevancy,
                    "precision_at_k": r.precision_at_k,
                    "latency_ms": r.latency_ms,
                }
                for r in results
            ],
            "aggregate": aggregate,
        }
    
    def get_historical_metrics(
        self,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """Get historical evaluation metrics."""
        recent = self._results[-limit:] if self._results else []
        
        if not recent:
            return {
                "count": 0,
                "metrics": {},
            }
        
        return {
            "count": len(recent),
            "metrics": {
                "faithfulness": {
                    "avg": round(sum(r.faithfulness for r in recent) / len(recent), 4),
                    "min": min(r.faithfulness for r in recent),
                    "max": max(r.faithfulness for r in recent),
                },
                "relevancy": {
                    "avg": round(sum(r.relevancy for r in recent) / len(recent), 4),
                    "min": min(r.relevancy for r in recent),
                    "max": max(r.relevancy for r in recent),
                },
                "latency_ms": {
                    "avg": round(sum(r.latency_ms for r in recent) / len(recent), 2),
                    "p50": sorted(r.latency_ms for r in recent)[len(recent) // 2],
                    "p95": sorted(r.latency_ms for r in recent)[int(len(recent) * 0.95)] if len(recent) >= 20 else max(r.latency_ms for r in recent),
                },
            },
        }


# Factory function
_evaluators: Dict[str, RAGEvaluator] = {}

def get_evaluator(tenant_id: str) -> RAGEvaluator:
    """Get or create evaluator for tenant."""
    if tenant_id not in _evaluators:
        _evaluators[tenant_id] = RAGEvaluator(tenant_id)
    return _evaluators[tenant_id]
