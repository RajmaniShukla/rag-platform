# Production-Grade RAG Platform

> Multi-tenant RAG SaaS backend with enterprise-grade features.

## Features

### Core
- 🏢 **Multi-Tenant Architecture** - Complete data isolation per tenant
- 🔐 **RBAC** - Role-based access control (admin, editor, viewer)
- 📄 **Document Ingestion** - PDF, DOCX, TXT, Markdown support
- 🔍 **Hybrid Search** - Semantic + keyword search
- 💬 **Conversational RAG** - Context-aware chat with citations

### Enterprise
- 📊 **RAG Evaluation Pipeline** - Precision@k, faithfulness, relevancy
- 📝 **Prompt Versioning** - Track and rollback prompt templates
- 💰 **Cost Tracking** - Per-tenant token usage and billing
- ⚡ **Latency Benchmarks** - P50, P95, P99 metrics
- 📈 **Observability Dashboard** - Real-time monitoring

## Tech Stack

| Component | Technology |
|-----------|------------|
| API | FastAPI |
| LLM Orchestration | LangChain |
| Embeddings | OpenAI / HuggingFace |
| Vector Store | FAISS (local) / Qdrant (production) |
| Database | PostgreSQL |
| Cache | Redis |
| Queue | Celery |
| Container | Docker |

## Quick Start

```bash
# Clone & setup
git clone <repo>
cd rag-platform

# Environment
cp .env.example .env
# Edit .env with your API keys

# Run with Docker
docker-compose up -d

# Or run locally
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register tenant
- `POST /api/v1/auth/login` - Get JWT token
- `POST /api/v1/auth/refresh` - Refresh token

### Documents
- `POST /api/v1/documents/upload` - Upload document
- `GET /api/v1/documents` - List documents
- `DELETE /api/v1/documents/{id}` - Delete document

### Query
- `POST /api/v1/query` - Query knowledge base
- `POST /api/v1/chat` - Conversational chat
- `GET /api/v1/query/history` - Query history

### Admin
- `GET /api/v1/admin/tenants` - List tenants
- `GET /api/v1/admin/usage` - Usage statistics
- `GET /api/v1/admin/costs` - Cost breakdown

### Evaluation
- `POST /api/v1/eval/run` - Run evaluation
- `GET /api/v1/eval/results` - Get results
- `GET /api/v1/eval/metrics` - Aggregate metrics

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        API Gateway                          │
│                    (FastAPI + JWT Auth)                     │
└─────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────┐   ┌─────────────────┐   ┌───────────────┐
│   Document    │   │     Query       │   │   Evaluation  │
│   Service     │   │    Service      │   │    Service    │
└───────────────┘   └─────────────────┘   └───────────────┘
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────────────────────────────────────────────────┐
│                    RAG Pipeline                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │ Chunker  │→ │ Embedder │→ │Retriever │→ │Generator │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │
└───────────────────────────────────────────────────────────┘
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────┐   ┌─────────────────┐   ┌───────────────┐
│  PostgreSQL   │   │   Vector Store  │   │     Redis     │
│  (metadata)   │   │  (embeddings)   │   │   (cache)     │
└───────────────┘   └─────────────────┘   └───────────────┘
```

## Multi-Tenant Isolation

- Each tenant has isolated:
  - Vector store namespace
  - Document storage
  - Query history
  - Usage metrics
  - Cost tracking

## Environment Variables

```env
# Required
OPENAI_API_KEY=sk-...
DATABASE_URL=postgresql://...
REDIS_URL=redis://...

# Optional
QDRANT_URL=http://...
COHERE_API_KEY=...
```

## License

MIT

---

Built with ❤️ by Chanakya 🧠
