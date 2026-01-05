"""
DocuMind Quiz - 應用程式設定
"""
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """應用程式設定類"""
    
    # 應用程式基本設定
    app_name: str = Field(default="DocuMind Quiz")
    secret_key: str = Field(default="your-secret-key-change-in-production")
    debug: bool = Field(default=True)
    frontend_url: str = Field(default="http://localhost:5173")
    
    # 資料庫設定
    database_url: str = Field(default="sqlite:///./documind.db")
    
    # SMTP 郵件設定
    smtp_host: str = Field(default="smtp.gmail.com")
    smtp_port: int = Field(default=587)
    smtp_user: Optional[str] = Field(default=None)
    smtp_password: Optional[str] = Field(default=None)
    smtp_from: str = Field(default="DocuMind Quiz <noreply@documind.local>")
    email_simulation_mode: bool = Field(default=True)
    
    # Ollama 設定
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="gpt-oss:20b")
    
    # BGE API 設定
    bge_api_url: str = Field(default="http://localhost:80")
    
    # JWT 設定
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=1440)
    jwt_refresh_token_expire_days: int = Field(default=7)
    
    # 檔案限制
    max_pdf_size_mb: int = Field(default=50)
    upload_dir: str = Field(default="./uploads")
    export_dir: str = Field(default="./exports")
    
    # 問答生成設定
    default_questions_per_chunk: int = Field(default=3)
    max_questions_per_generation: int = Field(default=100)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """取得設定實例（使用快取）"""
    return Settings()


# 導出設定實例
settings = get_settings()
