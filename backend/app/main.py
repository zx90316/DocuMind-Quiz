"""
DocuMind Quiz - FastAPI Application Entry Point
"""
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """應用程式生命週期管理"""
    # 啟動時執行
    print(f"🚀 {settings.app_name} 正在啟動...")
    
    # 建立必要目錄
    os.makedirs(settings.upload_dir, exist_ok=True)
    os.makedirs(settings.export_dir, exist_ok=True)
    
    # 初始化資料庫
    init_db()
    print("✅ 資料庫初始化完成")
    
    # 檢查外部服務
    from app.utils.embedding import bge_client
    if await bge_client.health_check():
        print("✅ BGE API 連接正常")
    else:
        print("⚠️ BGE API 無法連接，語義切片功能將不可用")
    
    yield
    
    # 關閉時執行
    print(f"👋 {settings.app_name} 正在關閉...")


# 建立 FastAPI 應用程式
app = FastAPI(
    title=settings.app_name,
    description="""
    📚 DocuMind Quiz - PDF 問答生成系統
    
    ## 功能特點
    
    - **PDF 解析**: 使用 Marker 將 PDF 轉換為 Markdown
    - **智能切片**: 支援固定大小、spaCy 分句、語義切片三種方式
    - **AI 問答生成**: 使用 Ollama LLM 自動生成選擇題
    - **試卷管理**: 線上作答與 HTML 試卷下載
    - **錯題整理**: 自動整理錯題供複習
    
    ## 認證方式
    
    使用 JWT Bearer Token 認證，請在 Authorize 按鈕輸入 Token。
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS 設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite 開發伺服器
        "http://localhost:3000",
        settings.frontend_url
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 註冊路由
from app.routers import (
    auth_router,
    documents_router,
    chunks_router,
    questions_router,
    exam_router,
    admin_router
)

app.include_router(auth_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(chunks_router, prefix="/api")
app.include_router(questions_router, prefix="/api")
app.include_router(exam_router, prefix="/api")
app.include_router(admin_router, prefix="/api")


# 根路徑
@app.get("/", tags=["系統"])
async def root():
    """API 根路徑"""
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running"
    }


@app.get("/health", tags=["系統"])
async def health_check():
    """健康檢查端點"""
    from app.utils.embedding import bge_client
    
    bge_status = await bge_client.health_check()
    
    return {
        "status": "healthy",
        "services": {
            "database": "connected",
            "bge_api": "connected" if bge_status else "disconnected"
        }
    }


# 開發模式下的額外端點
if settings.debug:
    @app.post("/api/dev/create-admin", tags=["開發"])
    async def create_admin_user():
        """建立管理員帳號（僅開發模式）"""
        from sqlalchemy.orm import Session
        from app.database import SessionLocal
        from app.models.user import User, UserRole
        from app.utils.auth import get_password_hash
        
        db = SessionLocal()
        try:
            # 檢查是否已存在
            existing = db.query(User).filter(User.email == "admin@example.com").first()
            if existing:
                return {"message": "管理員帳號已存在", "email": "admin@example.com"}
            
            # 建立管理員
            admin = User(
                email="admin@example.com",
                password_hash=get_password_hash("admin123"),
                role=UserRole.ADMIN,
                is_verified=True,
                is_active=True
            )
            db.add(admin)
            db.commit()
            
            return {
                "message": "管理員帳號已建立",
                "email": "admin@example.com",
                "password": "admin123"
            }
        finally:
            db.close()
