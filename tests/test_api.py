"""API tests for RAG Platform."""
import pytest
from httpx import AsyncClient
from app.main import app


@pytest.fixture
async def client():
    """Create test client."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


@pytest.mark.asyncio
async def test_health_check(client):
    """Test health endpoint."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """Test root endpoint."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_register_tenant(client):
    """Test tenant registration."""
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant": {"name": "Test Corp", "slug": "test-corp"},
            "user": {
                "email": "admin@test.com",
                "password": "securepass123",
                "full_name": "Test Admin",
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "tenant_id" in data
    assert "access_token" in data


@pytest.mark.asyncio
async def test_login(client):
    """Test login endpoint."""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@test.com",
            "password": "password123",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_query_unauthorized(client):
    """Test query without auth."""
    response = await client.post(
        "/api/v1/query",
        json={"query": "What is the revenue?"},
    )
    assert response.status_code == 403  # No auth header


@pytest.mark.asyncio
async def test_upload_invalid_file_type(client):
    """Test file upload with invalid type."""
    # Get a valid token first
    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": "test@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    
    # Try to upload invalid file
    response = await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("test.exe", b"malicious content", "application/x-msdownload")},
    )
    assert response.status_code == 400
