"""
DocuMind Quiz - Document Schemas
文檔相關的 Pydantic 模型
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from app.models.document import DocumentStatus, ChunkingMethod


class DocumentCreate(BaseModel):
    """文檔建立請求（上傳時使用）"""
    # 檔案透過 multipart/form-data 上傳，這裡不需要欄位
    pass


class DocumentResponse(BaseModel):
    """文檔資訊回應"""
    id: int
    filename: str
    file_size: Optional[int] = None
    status: DocumentStatus
    chunking_method: Optional[ChunkingMethod] = None
    markdown_content: Optional[str] = None
    error_message: Optional[str] = None
    chunk_count: int
    question_count: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    """文檔列表回應"""
    total: int
    documents: List[DocumentResponse]


class DocumentUpdate(BaseModel):
    """更新文檔 Markdown 內容"""
    markdown_content: str = Field(..., description="Markdown 內容")


class ChunkRequest(BaseModel):
    """執行切片請求"""
    method: ChunkingMethod = Field(..., description="切片方法")
    
    # 固定大小切片參數
    chunk_size: Optional[int] = Field(None, ge=100, le=10000, description="切片大小（字元數）")
    overlap: Optional[int] = Field(None, ge=0, le=500, description="重疊字元數")
    
    # 語義切片參數
    similarity_threshold: Optional[float] = Field(None, ge=0.0, le=1.0, description="相似度閾值")
    
    class Config:
        json_schema_extra = {
            "example": {
                "method": "semantic",
                "similarity_threshold": 0.5
            }
        }


class DocumentProgressResponse(BaseModel):
    """文檔處理進度回應"""
    document_id: int
    status: DocumentStatus
    current_step: str
    progress: float = Field(..., ge=0.0, le=100.0, description="進度百分比")
    message: Optional[str] = None
