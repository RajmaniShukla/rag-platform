"""Tests for RAG Pipeline."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.rag_pipeline import RAGPipeline, get_rag_pipeline


@pytest.fixture
def mock_embeddings():
    """Mock OpenAI embeddings."""
    with patch("app.services.rag_pipeline.OpenAIEmbeddings") as mock:
        instance = MagicMock()
        instance.aembed_documents = AsyncMock(return_value=[[0.1] * 1536])
        instance.aembed_query = AsyncMock(return_value=[0.1] * 1536)
        mock.return_value = instance
        yield mock


@pytest.fixture
def mock_llm():
    """Mock ChatOpenAI."""
    with patch("app.services.rag_pipeline.ChatOpenAI") as mock:
        instance = MagicMock()
        response = MagicMock()
        response.content = "This is a test response based on the context."
        instance.ainvoke = AsyncMock(return_value=response)
        mock.return_value = instance
        yield mock


@pytest.fixture
def pipeline(mock_embeddings, mock_llm):
    """Create RAG pipeline with mocks."""
    return RAGPipeline("test-tenant-123")


class TestRAGPipeline:
    """Test cases for RAG Pipeline."""

    @pytest.mark.asyncio
    async def test_process_document(self, pipeline):
        """Test document processing."""
        result = await pipeline.process_document(
            document_id="doc-123",
            content="This is a test document with some content.",
            metadata={"source": "test"},
        )
        
        assert result["document_id"] == "doc-123"
        assert result["chunks"] >= 1
        assert "chunk_ids" in result

    @pytest.mark.asyncio
    async def test_retrieve_with_tenant_isolation(self, pipeline):
        """Test retrieval only returns tenant's documents."""
        # Process a document
        await pipeline.process_document(
            document_id="doc-1",
            content="Revenue increased by 25% this quarter.",
        )
        
        # Create another pipeline for different tenant
        other_pipeline = RAGPipeline("other-tenant")
        await other_pipeline.process_document(
            document_id="doc-2",
            content="Expenses decreased by 10%.",
        )
        
        # Query original tenant
        results = await pipeline.retrieve("What is the revenue?")
        
        # Should only see original tenant's documents
        assert all(r["chunk_id"].startswith("doc-1") for r in results)

    @pytest.mark.asyncio
    async def test_query_returns_response(self, pipeline):
        """Test query returns proper response."""
        # Process a document first
        await pipeline.process_document(
            document_id="doc-1",
            content="The company made $1 million in Q4 2025.",
        )
        
        result = await pipeline.query("What was the revenue in Q4?")
        
        assert "response" in result
        assert "sources" in result
        assert "metrics" in result
        assert result["metrics"]["latency_ms"] > 0

    @pytest.mark.asyncio
    async def test_query_with_custom_prompt(self, pipeline):
        """Test query with custom prompt template."""
        await pipeline.process_document(
            document_id="doc-1",
            content="Product A costs $50. Product B costs $75.",
        )
        
        custom_prompt = """Answer briefly based on context.
Context: {context}
Question: {question}
Answer:"""
        
        result = await pipeline.query(
            "What is the price of Product A?",
            prompt_template=custom_prompt,
        )
        
        assert result["response"] is not None

    @pytest.mark.asyncio
    async def test_evaluate_response(self, pipeline):
        """Test evaluation metrics."""
        scores = await pipeline.evaluate(
            query="What is the revenue?",
            response="The revenue was $1 million based on the report.",
            retrieved_chunks=["The company reported revenue of $1 million."],
        )
        
        assert "faithfulness" in scores
        assert "relevancy" in scores
        assert 0 <= scores["faithfulness"] <= 1
        assert 0 <= scores["relevancy"] <= 1

    def test_count_tokens(self, pipeline):
        """Test token counting."""
        text = "This is a test sentence for counting tokens."
        token_count = pipeline.count_tokens(text)
        
        assert token_count > 0
        assert isinstance(token_count, int)

    def test_cosine_similarity(self, pipeline):
        """Test cosine similarity calculation."""
        vec_a = [1, 0, 0]
        vec_b = [1, 0, 0]
        
        similarity = pipeline._cosine_similarity(vec_a, vec_b)
        assert similarity == 1.0  # Identical vectors
        
        vec_c = [0, 1, 0]
        similarity_orthogonal = pipeline._cosine_similarity(vec_a, vec_c)
        assert similarity_orthogonal == 0.0  # Orthogonal vectors


class TestPipelineFactory:
    """Test pipeline factory function."""

    def test_get_rag_pipeline_caches(self, mock_embeddings, mock_llm):
        """Test pipeline is cached per tenant."""
        pipeline1 = get_rag_pipeline("tenant-1")
        pipeline2 = get_rag_pipeline("tenant-1")
        
        assert pipeline1 is pipeline2

    def test_get_rag_pipeline_different_tenants(self, mock_embeddings, mock_llm):
        """Test different tenants get different pipelines."""
        pipeline1 = get_rag_pipeline("tenant-1")
        pipeline2 = get_rag_pipeline("tenant-2")
        
        assert pipeline1 is not pipeline2
        assert pipeline1.tenant_id != pipeline2.tenant_id
