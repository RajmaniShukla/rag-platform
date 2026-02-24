# RAG Platform API Documentation

## Base URL
```
http://localhost:8000/api/v1
```

## Authentication

All endpoints (except `/health` and `/auth/*`) require JWT authentication.

### Register Tenant
```http
POST /auth/register
Content-Type: application/json

{
  "tenant": {
    "name": "Acme Corp",
    "slug": "acme-corp"
  },
  "user": {
    "email": "admin@acme.com",
    "password": "securepassword123",
    "full_name": "John Admin"
  }
}
```

**Response:**
```json
{
  "tenant_id": "uuid",
  "user_id": "uuid",
  "access_token": "jwt...",
  "refresh_token": "jwt...",
  "message": "Tenant registered successfully"
}
```

### Login
```http
POST /auth/login
Content-Type: application/json

{
  "email": "admin@acme.com",
  "password": "securepassword123"
}
```

**Response:**
```json
{
  "access_token": "jwt...",
  "refresh_token": "jwt...",
  "token_type": "bearer"
}
```

---

## Documents

### Upload Document
```http
POST /documents/upload
Authorization: Bearer {token}
Content-Type: multipart/form-data

file: [binary file data]
```

**Supported formats:** PDF, TXT, MD

**Response:**
```json
{
  "id": "doc-uuid",
  "filename": "report.pdf",
  "status": "completed",
  "chunks": 15,
  "created_at": "2026-02-24T17:00:00Z"
}
```

### List Documents
```http
GET /documents
Authorization: Bearer {token}
```

### Delete Document
```http
DELETE /documents/{document_id}
Authorization: Bearer {token}
```

**Required role:** admin or editor

---

## Query

### Query Knowledge Base
```http
POST /query
Authorization: Bearer {token}
Content-Type: application/json

{
  "query": "What was our Q4 revenue?",
  "prompt_template": "optional custom prompt...",
  "top_k": 5
}
```

**Response:**
```json
{
  "response": "Based on the documents, Q4 revenue was $1.2M...",
  "sources": [
    {
      "chunk_id": "doc-1_0",
      "text": "The Q4 2025 revenue report shows...",
      "score": 0.89
    }
  ],
  "metrics": {
    "input_tokens": 450,
    "output_tokens": 120,
    "retrieved_chunks": 5,
    "latency_ms": 892,
    "cost_usd": 0.000825
  }
}
```

### Get Query History
```http
GET /query/history?limit=50
Authorization: Bearer {token}
```

---

## Evaluation

### Run Evaluation
```http
POST /eval/run
Authorization: Bearer {token}
Content-Type: application/json

{
  "queries": [
    "What is the company's mission?",
    "What were the key achievements in 2025?"
  ]
}
```

**Required role:** admin

**Response:**
```json
{
  "results": [...],
  "aggregate": {
    "avg_faithfulness": 0.85,
    "avg_relevancy": 0.78,
    "avg_latency_ms": 450,
    "total_queries": 2
  }
}
```

### Get Evaluation Metrics
```http
GET /eval/metrics
Authorization: Bearer {token}
```

**Required role:** admin

---

## Admin

### Get Usage Statistics
```http
GET /admin/usage
Authorization: Bearer {token}
```

**Required role:** admin

**Response:**
```json
{
  "tenant_id": "uuid",
  "documents": 15,
  "total_chunks": 342,
  "queries_this_month": 156,
  "tokens": {
    "input": 45000,
    "output": 23000,
    "embedding": 12000
  }
}
```

### Get Cost Breakdown
```http
GET /admin/costs
Authorization: Bearer {token}
```

**Required role:** admin

**Response:**
```json
{
  "tenant_id": "uuid",
  "period": "2026-02",
  "breakdown": {
    "input_tokens": {"count": 45000, "cost_usd": 0.0675},
    "output_tokens": {"count": 23000, "cost_usd": 0.046},
    "embedding_tokens": {"count": 12000, "cost_usd": 0.0012}
  },
  "total_cost_usd": 0.1147
}
```

---

## Prompt Templates

### List Templates
```http
GET /prompts
Authorization: Bearer {token}
```

### Create Template
```http
POST /prompts
Authorization: Bearer {token}
Content-Type: application/json

{
  "name": "Customer Support",
  "template": "You are a helpful assistant..."
}
```

**Required role:** admin or editor

---

## Health Check

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2026-02-24T17:00:00Z",
  "version": "1.0.0"
}
```

---

## Error Responses

### 400 Bad Request
```json
{
  "detail": "Invalid request body"
}
```

### 401 Unauthorized
```json
{
  "detail": "Invalid token"
}
```

### 403 Forbidden
```json
{
  "detail": "Insufficient permissions"
}
```

### 404 Not Found
```json
{
  "detail": "Resource not found"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Internal server error"
}
```

---

## Rate Limits

- Default: 60 requests per minute per tenant
- Configurable via `RATE_LIMIT_PER_MINUTE` environment variable

## Webhooks (Future)

Coming soon: webhook notifications for:
- Document processing complete
- Budget threshold alerts
- Evaluation score drops
