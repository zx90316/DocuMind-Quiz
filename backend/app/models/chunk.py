"""
DocuMind Quiz - Chunk Model
文檔切片資料模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class Chunk(Base):
    """文檔切片資料表"""
    __tablename__ = "chunks"
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    
    # 切片索引（在文檔中的順序）
    chunk_index = Column(Integer, nullable=False)
    
    # 切片內容
    content = Column(Text, nullable=False)
    
    # 處理狀態
    is_processed = Column(Boolean, default=False)  # 是否已生成問答
    
    # 統計資訊
    question_count = Column(Integer, default=0)
    char_count = Column(Integer, default=0)  # 字元數
    
    # 時間戳記
    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)  # 問答生成完成時間
    
    # 關聯
    document = relationship("Document", back_populates="chunks")
    questions = relationship("Question", back_populates="chunk", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Chunk {self.document_id}:{self.chunk_index}>"
    
    @property
    def preview(self) -> str:
        """取得切片內容預覽（前 100 字）"""
        if len(self.content) <= 100:
            return self.content
        return self.content[:100] + "..."
