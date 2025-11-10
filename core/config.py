"""
Application configuration using Pydantic settings
Supports environment variables and .env files
"""
from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    ENVIRONMENT: str = "development"
    SERVICE_NAME: str = "marketing-bandit-service"
    LOG_LEVEL: str = "INFO"
    
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/bandit_db"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    
    # Redis (optional cache)
    REDIS_URL: str | None = None
    REDIS_TTL: int = 300  # 5 minutes default cache TTL
    
    # CORS
    ALLOWED_ORIGINS: List[str] = ["*"]
    
    # Bandit Configuration
    DEFAULT_EXPLORATION_RATE: float = 0.1  # Epsilon for epsilon-greedy
    UCB_CONFIDENCE_LEVEL: float = 2.0  # Confidence parameter for UCB
    THOMPSON_SAMPLING_ENABLED: bool = True
    MIN_PULLS_PER_ARM: int = 10  # Minimum pulls before optimization
    
    # Performance
    MAX_WORKERS: int = 4
    REQUEST_TIMEOUT: int = 30
    
    # Monitoring
    ENABLE_METRICS: bool = True
    METRICS_PORT: int = 9090
    
    # Feature Flags
    ENABLE_CONTEXTUAL_BANDITS: bool = True
    ENABLE_CACHING: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
