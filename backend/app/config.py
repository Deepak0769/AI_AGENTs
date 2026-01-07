"""
Configuration management for the multi-agent chatbot system
"""
import os
from typing import Optional
try:
    from pydantic_settings import BaseSettings
except Exception:  # Fallback for environments without pydantic-settings
    from pydantic import BaseModel as BaseSettings  # type: ignore
from pydantic import field_validator, AliasChoices, Field


class Settings(BaseSettings):
    """Application settings"""
    
    # Development Mode
    DEV_MODE: bool = False  # Use real backend services
    class Config:
        env_file = ".env"


    # SQLite Configuration (embedded storage)
    SQLITE_DB_PATH: str = "./app_data.db"

    # API Configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_TITLE: str = "Multi-Agent Chatbot API"
    API_VERSION: str = "1.0.0"
    
    # CORS Configuration
    CORS_ORIGINS: list = ["http://localhost:3000"]
    
    # LangChain Configuration
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_API_KEY: Optional[str] = None
    
    # Google Gemini Configuration (Primary LLM)
    GOOGLE_API_KEY: Optional[str] = Field(default=None, validation_alias=AliasChoices("GOOGLE_API_KEY", "GEMINI_API_KEY"))
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    GEMINI_MAX_TOKENS: int = int(os.getenv("GEMINI_MAX_TOKENS", "2048"))
    GEMINI_TEMPERATURE: float = float(os.getenv("GEMINI_TEMPERATURE", "0.7"))
    GEMINI_EMBEDDING_MODEL: str = os.getenv("GEMINI_EMBEDDING_MODEL", "models/embedding-001")
    
    # N8n Configuration
    N8N_URL: str = "http://localhost:5678"
    N8N_API_KEY: Optional[str] = None
    
    # External APIs
    RAPIDAPI_KEY: Optional[str] = None
    SPOTIFY_CLIENT_ID: Optional[str] = None
    SPOTIFY_CLIENT_SECRET: Optional[str] = None
    TMDB_API_KEY: Optional[str] = Field(default=None, validation_alias=AliasChoices("TMDB_API_KEY", "TMDB_API"))
    WEATHER_API_KEY: Optional[str] = Field(default=None, validation_alias=AliasChoices("WEATHER_API_KEY", "WEATHER_API"))
    
    # React App (ignored by backend)
    REACT_APP_API_URL: Optional[str] = None
    
    # Transport feature configuration
    NOMINATIM_URL: str = os.getenv("NOMINATIM_URL", "https://nominatim.openstreetmap.org")
    ORS_API_KEY: Optional[str] = Field(default=None, validation_alias=AliasChoices("ORS_API_KEY", "OPENROUTESERVICE_API_KEY"))
    GTFS_DB_PATH: str = os.getenv("GTFS_DB_PATH", "./data/gtfs.sqlite")
    TRANSPORT_GEOCODE_TTL: int = int(os.getenv("TRANSPORT_GEOCODE_TTL", "3600"))
    TRANSPORT_ROUTE_CACHE_TTL: int = int(os.getenv("TRANSPORT_ROUTE_CACHE_TTL", "900"))
    TRANSPORT_DEFAULT_FARE_INR: float = float(os.getenv("TRANSPORT_DEFAULT_FARE_INR", "35.0"))
    TRANSPORT_SCORE_WEIGHT_TIME: float = float(os.getenv("TRANSPORT_SCORE_WEIGHT_TIME", "0.6"))
    TRANSPORT_SCORE_WEIGHT_COST: float = float(os.getenv("TRANSPORT_SCORE_WEIGHT_COST", "0.25"))
    TRANSPORT_SCORE_WEIGHT_COMFORT: float = float(os.getenv("TRANSPORT_SCORE_WEIGHT_COMFORT", "0.15"))
    TRANSPORT_FEEDBACK_BUFFER: int = int(os.getenv("TRANSPORT_FEEDBACK_BUFFER", "250"))

    # Security (loaded from .env file)
    SECRET_KEY: str = Field(default=..., validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET_KEY"))
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 hours
    
    # Logging
    LOG_LEVEL: str = "INFO"

    @field_validator("TMDB_API_KEY", "WEATHER_API_KEY", "GOOGLE_API_KEY", mode="before")
    @classmethod
    def _strip_keys(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # Ignore extra fields


# Global settings instance
settings = Settings()