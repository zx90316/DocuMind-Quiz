"""
DocuMind Quiz - Document Model
文檔資料模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class DocumentStatus(str, enum.Enum):
    """文檔狀態枚舉"""
    UPLOADED = "uploaded"       # 已上傳
    PARSING = "parsing"         # 解析中
    PARSED = "parsed"           # 已解析
    CHUNKING = "chunking"       # 切片中
    CHUNKED = "chunked"         # 已切片
    GENERATING = "generating"   # 生成問答中
    COMPLETED = "completed"     # 已完成
    ERROR = "error"             # 錯誤


class ChunkingMethod(str, enum.Enum):
    """切片方法枚舉"""
    FIXED_SIZE = "fixed_size"       # 固定大小
    SPACY = "spacy"                 # spaCy 分句
    SEMANTIC = "semantic"           # 語義切片 (BGE-M3 + IQR)


class Document(Base):
    """文檔資料表"""
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # 檔案資訊
    filename = Column(String(255), nullable=False)
    original_path = Column(String(512), nullable=False)
    file_size = Column(Integer, nullable=True)  # 檔案大小 (bytes)
    
    # 內容
    markdown_content = Column(Text, nullable=True)
    
    # 處理狀態
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.UPLOADED)
    chunking_method = Column(SQLEnum(ChunkingMethod), nullable=True)
    error_message = Column(Text, nullable=True)
    
    # 統計資訊
    chunk_count = Column(Integer, default=0)
    question_count = Column(Integer, default=0)
    
    # 時間戳記
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 關聯
    owner = relationship("User", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Document {self.filename}>"
