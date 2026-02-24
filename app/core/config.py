"""Application configuration."""
from functools import lru_cache
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings from environment variables."""
    
    # Application
    app_name: str = "RAG Platform"
    app_env: str = "development"
    debug: bool = False
    secret_key: str = "change-me-in-production"
    
    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ragplatform"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # OpenAI
    openai_api_key: str = ""
    
    # Vector Store
    vector_store_type: str = "faiss"  # faiss or qdrant
    qdrant_url: Optional[str] = None
    qdrant_api_key: Optional[str] = None
    
    # Cohere (optional)
    cohere_api_key: Optional[str] = None
    
    # JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7
    
    # Rate Limiting
    rate_limit_per_minute: int = 60
    
    # Cost Tracking
    cost_per_1k_input_tokens: float = 0.0015
    cost_per_1k_output_tokens: float = 0.002
    cost_per_1k_embedding_tokens: float = 0.0001
    
    # RAG Settings
    chunk_size: int = 1000
    chunk_overlap: int = 200
    max_context_tokens: int = 4000
    retrieval_top_k: int = 5
    rerank_top_k: int = 3
    
    # Embedding Model
    embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1536
    
    # LLM Model
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1000
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
