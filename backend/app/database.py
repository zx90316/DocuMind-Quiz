"""
DocuMind Quiz - 資料庫連接設定
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings

# 建立資料庫引擎
# SQLite 需要特殊設定以支援多執行緒
if settings.database_url.startswith("sqlite"):
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=settings.debug
    )
else:
    engine = create_engine(
        settings.database_url,
        echo=settings.debug
    )

# 建立 Session 工廠
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 建立 Base 類別，所有 Model 都繼承自此
Base = declarative_base()


def get_db():
    """
    取得資料庫 Session 的依賴注入函數
    使用方式：在 FastAPI 路由中使用 Depends(get_db)
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    初始化資料庫，建立所有資料表
    """
    # 導入所有 Models 以確保它們被註冊
    from app.models import user, document, chunk, question, exam  # noqa: F401
    
    Base.metadata.create_all(bind=engine)
