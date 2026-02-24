"""RAG Pipeline service for document processing and querying."""
import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime
import tiktoken
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema import Document as LangchainDocument
from app.core.config import settings
import structlog

logger = structlog.get_logger()


class RAGPipeline:
    """Production-grade RAG pipeline with multi-tenant support."""
    
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self.tokenizer = tiktoken.encoding_for_model("gpt-4")
        
        # Initialize components
        self.embeddings = OpenAIEmbeddings(
            model=settings.embedding_model,
            openai_api_key=settings.openai_api_key,
        )
        
        self.llm = ChatOpenAI(
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            openai_api_key=settings.openai_api_key,
        )
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        
        # Vector store (in-memory for demo, use Qdrant in production)
        self._vectors: Dict[str, Dict] = {}  # {doc_id: {embedding, text, metadata}}
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.tokenizer.encode(text))
    
    async def process_document(
        self,
        document_id: str,
        content: str,
        metadata: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Process and index a document."""
        try:
            # Split into chunks
            chunks = self.text_splitter.split_text(content)
            
            # Generate embeddings
            embeddings = await self.embeddings.aembed_documents(chunks)
            
            # Store vectors with tenant isolation
            chunk_ids = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                chunk_id = f"{document_id}_{i}"
                self._vectors[chunk_id] = {
                    "tenant_id": self.tenant_id,
                    "document_id": document_id,
                    "embedding": embedding,
                    "text": chunk,
                    "metadata": {
                        **(metadata or {}),
                        "chunk_index": i,
                        "total_chunks": len(chunks),
                    },
                }
                chunk_ids.append(chunk_id)
            
            # Calculate token usage
            total_tokens = sum(self.count_tokens(chunk) for chunk in chunks)
            
            logger.info(
                "Document processed",
                tenant_id=self.tenant_id,
                document_id=document_id,
                chunks=len(chunks),
                tokens=total_tokens,
            )
            
            return {
                "document_id": document_id,
                "chunks": len(chunks),
                "chunk_ids": chunk_ids,
                "embedding_tokens": total_tokens,
            }
            
        except Exception as e:
            logger.error("Document processing failed", error=str(e))
            raise
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        import math
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x ** 2 for x in a))
        norm_b = math.sqrt(sum(x ** 2 for x in b))
        return dot_product / (norm_a * norm_b) if norm_a and norm_b else 0
    
    async def retrieve(
        self,
        query: str,
        top_k: int = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant chunks for a query."""
        top_k = top_k or settings.retrieval_top_k
        
        # Generate query embedding
        query_embedding = await self.embeddings.aembed_query(query)
        
        # Filter by tenant and calculate similarities
        results = []
        for chunk_id, data in self._vectors.items():
            if data["tenant_id"] != self.tenant_id:
                continue
            
            similarity = self._cosine_similarity(query_embedding, data["embedding"])
            results.append({
                "chunk_id": chunk_id,
                "text": data["text"],
                "metadata": data["metadata"],
                "score": similarity,
            })
        
        # Sort by similarity and return top_k
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]
    
    async def query(
        self,
        query: str,
        prompt_template: Optional[str] = None,
        chat_history: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        """Execute RAG query with retrieval and generation."""
        start_time = datetime.utcnow()
        
        # Retrieve relevant chunks
        retrieved_chunks = await self.retrieve(query)
        
        if not retrieved_chunks:
            return {
                "response": "I don't have enough information to answer this question.",
                "sources": [],
                "metrics": {
                    "input_tokens": self.count_tokens(query),
                    "output_tokens": 0,
                    "retrieved_chunks": 0,
                    "latency_ms": 0,
                },
            }
        
        # Build context
        context = "\n\n".join([
            f"[Source {i+1}]: {chunk['text']}"
            for i, chunk in enumerate(retrieved_chunks)
        ])
        
        # Default prompt template
        if not prompt_template:
            prompt_template = """You are a helpful assistant. Answer the question based on the provided context.
If the context doesn't contain relevant information, say so clearly.

Context:
{context}

Question: {question}

Instructions:
- Be concise and accurate
- Cite sources when possible (e.g., [Source 1])
- If unsure, acknowledge uncertainty

Answer:"""
        
        # Build prompt
        prompt = ChatPromptTemplate.from_template(prompt_template)
        
        # Generate response
        messages = prompt.format_messages(context=context, question=query)
        response = await self.llm.ainvoke(messages)
        
        # Calculate metrics
        end_time = datetime.utcnow()
        latency_ms = int((end_time - start_time).total_seconds() * 1000)
        
        input_tokens = self.count_tokens(context + query)
        output_tokens = self.count_tokens(response.content)
        
        logger.info(
            "Query executed",
            tenant_id=self.tenant_id,
            retrieved_chunks=len(retrieved_chunks),
            latency_ms=latency_ms,
        )
        
        return {
            "response": response.content,
            "sources": [
                {
                    "chunk_id": chunk["chunk_id"],
                    "text": chunk["text"][:200] + "...",
                    "score": round(chunk["score"], 4),
                }
                for chunk in retrieved_chunks
            ],
            "metrics": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "retrieved_chunks": len(retrieved_chunks),
                "latency_ms": latency_ms,
            },
        }
    
    async def evaluate(
        self,
        query: str,
        response: str,
        retrieved_chunks: List[str],
    ) -> Dict[str, float]:
        """Evaluate RAG response quality."""
        # Simplified evaluation (use RAGAS in production)
        
        # Faithfulness: Check if response is grounded in context
        context = " ".join(retrieved_chunks)
        response_words = set(response.lower().split())
        context_words = set(context.lower().split())
        faithfulness = len(response_words & context_words) / len(response_words) if response_words else 0
        
        # Relevancy: Check if response addresses the query
        query_words = set(query.lower().split())
        relevancy = len(response_words & query_words) / len(query_words) if query_words else 0
        
        return {
            "faithfulness": round(faithfulness, 4),
            "relevancy": round(relevancy, 4),
            "precision_at_k": round(len(retrieved_chunks) / settings.retrieval_top_k, 4),
        }


# Factory function to get tenant-specific pipeline
_pipelines: Dict[str, RAGPipeline] = {}

def get_rag_pipeline(tenant_id: str) -> RAGPipeline:
    """Get or create RAG pipeline for tenant."""
    if tenant_id not in _pipelines:
        _pipelines[tenant_id] = RAGPipeline(tenant_id)
    return _pipelines[tenant_id]
