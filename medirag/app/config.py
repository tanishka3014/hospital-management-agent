from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    app_name: str = "MediRAG"
    environment: str = "development"
    secret_key: str = "CHANGE_ME"
    database_url: str = "postgresql+psycopg://medirag:medirag_dev_password@localhost:5432/medirag"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"
    access_token_expire_minutes: int = 60
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
settings = Settings()
