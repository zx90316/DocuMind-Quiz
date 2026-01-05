"""
DocuMind Quiz - Chunk Schemas
切片相關的 Pydantic 模型
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ChunkResponse(BaseModel):
    """切片資訊回應"""
    id: int
    document_id: int
    chunk_index: int
    content: str
    is_processed: bool
    question_count: int
    char_count: int
    created_at: datetime
    processed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ChunkListResponse(BaseModel):
    """切片列表回應"""
    total: int
    chunks: List[ChunkResponse]


class ChunkUpdate(BaseModel):
    """更新切片內容"""
    content: str = Field(..., min_length=1, description="切片內容")


class ChunkPreview(BaseModel):
    """切片預覽（用於列表顯示）"""
    id: int
    chunk_index: int
    preview: str = Field(..., description="內容預覽（前 100 字）")
    is_processed: bool
    question_count: int
    char_count: int
    
    class Config:
        from_attributes = True
