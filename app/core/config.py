from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

class Settings(BaseSettings):
     
     APP_NAME: str
     APP_ENV: str
     API_V1_PREFIX: str
     CORS_ORIGINS: str = "http://localhost:5173"

     DATABASE_URL: str 
     GEMINI_API_KEY : str
     GEMINI_MODEL: str = "gemini-3.6-flash"
     GEMINI_TEMPERATURE: float = 0.7
     GEMINI_MAX_OUTPUT_TOKENS: int = 2048
     EMBEDDING_MODEL: str = "gemini-embedding-001"
     EMBEDDING_DIMENSIONS: int = 768

     JWT_SECRET_KEY: str
     JWT_ALGORITHM: str 
     ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080
     UPLOAD_DIR: str = "./storage/uploads"
     MAX_UPLOAD_SIZE_MB: int = 10
     TAVILY_API_KEY: str
     LANGGRAPH_DATABASE_URL: str
     MAX_VIDEO_UPLOAD_SIZE_MB: int = 100
     VIDEO_PROCESSING_TIMEOUT_SECONDS: int = 300
     MCP_ENCRYPTION_KEY: str
     MCP_ALLOWED_HOSTS: str = ""

     @field_validator("GEMINI_MODEL", mode="before")
     @classmethod
     def _normalize_gemini_model(cls, value: str) -> str:
          if not isinstance(value, str):
               return value
          return value.strip().strip("'\"").strip()

     @field_validator("DATABASE_URL", mode="before")
     @classmethod
     def _normalize_database_url(cls, value: str) -> str:
          url = make_url(value)
          if url.drivername in {"postgres", "postgresql"}:
               url = url.set(drivername="postgresql+asyncpg")
          # TLS is supplied with connect_args in the app and migration engines.
          query = {key: val for key, val in url.query.items() if key not in {"sslmode", "channel_binding"}}
          return url.set(query=query).render_as_string(hide_password=False)


     model_config = SettingsConfigDict(
           env_file=".env",
           env_file_encoding="utf-8",
           case_sensitive=True,
           extra="ignore",
     )

@lru_cache
def get_settings() -> Settings:
     return Settings()

settings = get_settings()

