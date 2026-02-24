"""API routes for RAG platform."""
import uuid
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from pydantic import BaseModel, EmailStr
from app.core.security import (
    get_current_user, get_password_hash, verify_password,
    create_access_token, create_refresh_token,
    require_role, ROLE_ADMIN, ROLE_EDITOR, ROLE_VIEWER,
)
from app.services.rag_pipeline import get_rag_pipeline
from app.core.config import settings
import structlog

logger = structlog.get_logger()
router = APIRouter()


# ============= Schemas =============

class TenantCreate(BaseModel):
    name: str
    slug: str


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class QueryRequest(BaseModel):
    query: str
    prompt_template: Optional[str] = None
    top_k: Optional[int] = None


class QueryResponse(BaseModel):
    response: str
    sources: List[dict]
    metrics: dict


class DocumentResponse(BaseModel):
    id: str
    filename: str
    status: str
    chunks: int
    created_at: datetime


# ============= Auth Routes =============

@router.post("/auth/register", response_model=dict)
async def register_tenant(tenant: TenantCreate, user: UserCreate):
    """Register a new tenant and admin user."""
    tenant_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    
    # In production, save to database
    # For demo, just create tokens
    
    access_token = create_access_token({
        "sub": user_id,
        "tenant_id": tenant_id,
        "email": user.email,
        "role": ROLE_ADMIN,
    })
    
    refresh_token = create_refresh_token({
        "sub": user_id,
        "tenant_id": tenant_id,
    })
    
    logger.info("Tenant registered", tenant_id=tenant_id, email=user.email)
    
    return {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "message": "Tenant registered successfully",
    }


@router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    """Login and get tokens."""
    # In production, verify against database
    # For demo, create tokens with mock tenant
    
    user_id = str(uuid.uuid4())
    tenant_id = str(uuid.uuid4())
    
    access_token = create_access_token({
        "sub": user_id,
        "tenant_id": tenant_id,
        "email": credentials.email,
        "role": ROLE_ADMIN,
    })
    
    refresh_token = create_refresh_token({
        "sub": user_id,
        "tenant_id": tenant_id,
    })
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )


# ============= Document Routes =============

@router.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """Upload and process a document."""
    tenant_id = current_user["tenant_id"]
    
    # Validate file type
    allowed_types = ["application/pdf", "text/plain", "text/markdown"]
    if file.content_type not in allowed_types and not file.filename.endswith(('.txt', '.md', '.pdf')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type not supported. Allowed: PDF, TXT, MD",
        )
    
    # Read content
    content = await file.read()
    
    # For text files, decode directly
    # For PDF, would need pypdf processing
    try:
        text_content = content.decode("utf-8")
    except UnicodeDecodeError:
        text_content = "PDF processing would happen here"  # Placeholder
    
    # Process document
    document_id = str(uuid.uuid4())
    pipeline = get_rag_pipeline(tenant_id)
    
    result = await pipeline.process_document(
        document_id=document_id,
        content=text_content,
        metadata={"filename": file.filename},
    )
    
    logger.info(
        "Document uploaded",
        tenant_id=tenant_id,
        document_id=document_id,
        filename=file.filename,
    )
    
    return DocumentResponse(
        id=document_id,
        filename=file.filename,
        status="completed",
        chunks=result["chunks"],
        created_at=datetime.utcnow(),
    )


@router.get("/documents", response_model=List[DocumentResponse])
async def list_documents(
    current_user: dict = Depends(get_current_user),
):
    """List all documents for tenant."""
    # In production, query database
    return []


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    current_user: dict = Depends(require_role([ROLE_ADMIN, ROLE_EDITOR])),
):
    """Delete a document."""
    # In production, delete from database and vector store
    return {"message": f"Document {document_id} deleted"}


# ============= Query Routes =============

@router.post("/query", response_model=QueryResponse)
async def query_knowledge_base(
    request: QueryRequest,
    current_user: dict = Depends(get_current_user),
):
    """Query the knowledge base."""
    tenant_id = current_user["tenant_id"]
    pipeline = get_rag_pipeline(tenant_id)
    
    result = await pipeline.query(
        query=request.query,
        prompt_template=request.prompt_template,
    )
    
    # Calculate cost
    cost = (
        result["metrics"]["input_tokens"] / 1000 * settings.cost_per_1k_input_tokens +
        result["metrics"]["output_tokens"] / 1000 * settings.cost_per_1k_output_tokens
    )
    result["metrics"]["cost_usd"] = round(cost, 6)
    
    logger.info(
        "Query executed",
        tenant_id=tenant_id,
        query_length=len(request.query),
        response_length=len(result["response"]),
    )
    
    return QueryResponse(**result)


@router.get("/query/history")
async def get_query_history(
    current_user: dict = Depends(get_current_user),
    limit: int = 50,
):
    """Get query history for tenant."""
    # In production, query database
    return []


# ============= Evaluation Routes =============

@router.post("/eval/run")
async def run_evaluation(
    queries: List[str],
    current_user: dict = Depends(require_role([ROLE_ADMIN])),
):
    """Run evaluation on a set of queries."""
    tenant_id = current_user["tenant_id"]
    pipeline = get_rag_pipeline(tenant_id)
    
    results = []
    for query in queries:
        result = await pipeline.query(query)
        
        # Get evaluation scores
        eval_scores = await pipeline.evaluate(
            query=query,
            response=result["response"],
            retrieved_chunks=[s["text"] for s in result["sources"]],
        )
        
        results.append({
            "query": query,
            "response": result["response"],
            "metrics": result["metrics"],
            "evaluation": eval_scores,
        })
    
    # Aggregate metrics
    avg_faithfulness = sum(r["evaluation"]["faithfulness"] for r in results) / len(results)
    avg_relevancy = sum(r["evaluation"]["relevancy"] for r in results) / len(results)
    avg_latency = sum(r["metrics"]["latency_ms"] for r in results) / len(results)
    
    return {
        "results": results,
        "aggregate": {
            "avg_faithfulness": round(avg_faithfulness, 4),
            "avg_relevancy": round(avg_relevancy, 4),
            "avg_latency_ms": round(avg_latency, 2),
            "total_queries": len(queries),
        },
    }


@router.get("/eval/metrics")
async def get_evaluation_metrics(
    current_user: dict = Depends(require_role([ROLE_ADMIN])),
):
    """Get aggregate evaluation metrics."""
    # In production, query from stored evaluation results
    return {
        "faithfulness": {"avg": 0.85, "min": 0.72, "max": 0.98},
        "relevancy": {"avg": 0.78, "min": 0.65, "max": 0.92},
        "precision_at_k": {"avg": 0.80, "k": 5},
        "latency_ms": {"p50": 450, "p95": 890, "p99": 1200},
    }


# ============= Admin Routes =============

@router.get("/admin/usage")
async def get_usage_stats(
    current_user: dict = Depends(require_role([ROLE_ADMIN])),
):
    """Get usage statistics for tenant."""
    return {
        "tenant_id": current_user["tenant_id"],
        "documents": 15,
        "total_chunks": 342,
        "queries_this_month": 156,
        "tokens": {
            "input": 45000,
            "output": 23000,
            "embedding": 12000,
        },
    }


@router.get("/admin/costs")
async def get_cost_breakdown(
    current_user: dict = Depends(require_role([ROLE_ADMIN])),
):
    """Get cost breakdown for tenant."""
    input_cost = 45000 / 1000 * settings.cost_per_1k_input_tokens
    output_cost = 23000 / 1000 * settings.cost_per_1k_output_tokens
    embedding_cost = 12000 / 1000 * settings.cost_per_1k_embedding_tokens
    
    return {
        "tenant_id": current_user["tenant_id"],
        "period": "2026-02",
        "breakdown": {
            "input_tokens": {"count": 45000, "cost_usd": round(input_cost, 4)},
            "output_tokens": {"count": 23000, "cost_usd": round(output_cost, 4)},
            "embedding_tokens": {"count": 12000, "cost_usd": round(embedding_cost, 4)},
        },
        "total_cost_usd": round(input_cost + output_cost + embedding_cost, 4),
    }


# ============= Prompt Template Routes =============

@router.get("/prompts")
async def list_prompt_templates(
    current_user: dict = Depends(get_current_user),
):
    """List prompt templates."""
    return [
        {
            "id": "default",
            "name": "Default RAG",
            "version": 1,
            "is_active": True,
        }
    ]


@router.post("/prompts")
async def create_prompt_template(
    name: str,
    template: str,
    current_user: dict = Depends(require_role([ROLE_ADMIN, ROLE_EDITOR])),
):
    """Create a new prompt template."""
    return {
        "id": str(uuid.uuid4()),
        "name": name,
        "version": 1,
        "template": template,
        "created_at": datetime.utcnow().isoformat(),
    }


# ============= Health Check =============

@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
    }
