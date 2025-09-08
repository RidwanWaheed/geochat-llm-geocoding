from pydantic import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    """Application settings and configuration"""
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 1
    environment: str = "development"
    
    # Database Configuration
    database_url: str = "postgresql+asyncpg://geochat:password@localhost:5432/geochat"
    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_pool_pre_ping: bool = True
    database_echo: bool = False
    
    # Model Configuration
    sentence_model_name: str = "all-MiniLM-L6-v2"
    spacy_model_de: str = "de_core_news_sm"
    spacy_model_en: str = "en_core_web_sm"
    
    # Search Configuration
    default_max_results: int = 10
    default_radius_km: float = 5.0
    similarity_threshold: float = 0.3
    
    # Performance Configuration
    cache_ttl_seconds: int = 3600
    max_concurrent_requests: int = 100
    
    # Data Paths
    data_dir: str = "data"
    poi_data_path: str = "data/processed/poi_master.csv"
    embeddings_path: str = "data/cache/poi_embeddings.npy"
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "json"
    
    # Geographic defaults (Karlsruhe city center)
    default_latitude: float = 49.0075
    default_longitude: float = 8.4044
    
    class Config:
        env_file = ".env"
        case_sensitive = False

# Global settings instance
settings = Settings()

def get_settings() -> Settings:
    """Get application settings"""
    return settings