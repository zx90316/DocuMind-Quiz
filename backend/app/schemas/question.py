"""
DocuMind Quiz - Question Schemas
問答相關的 Pydantic 模型
"""
from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from app.models.question import CorrectAnswer


class QuestionCreate(BaseModel):
    """手動建立問答"""
    chunk_id: int
    question_text: str = Field(..., min_length=1, description="問題內容")
    option_a: str = Field(..., min_length=1, description="選項 A")
    option_b: str = Field(..., min_length=1, description="選項 B")
    option_c: str = Field(..., min_length=1, description="選項 C")
    option_d: str = Field(..., min_length=1, description="選項 D")
    correct_answer: CorrectAnswer = Field(..., description="正確答案")
    explanation: Optional[str] = Field(None, description="答案解析")


class QuestionResponse(BaseModel):
    """問答資訊回應"""
    id: int
    chunk_id: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_answer: CorrectAnswer
    explanation: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class QuestionUpdate(BaseModel):
    """更新問答"""
    question_text: Optional[str] = Field(None, min_length=1)
    option_a: Optional[str] = Field(None, min_length=1)
    option_b: Optional[str] = Field(None, min_length=1)
    option_c: Optional[str] = Field(None, min_length=1)
    option_d: Optional[str] = Field(None, min_length=1)
    correct_answer: Optional[CorrectAnswer] = None
    explanation: Optional[str] = None


class QuestionListResponse(BaseModel):
    """問答列表回應"""
    total: int
    questions: List[QuestionResponse]


class GenerateQuestionsRequest(BaseModel):
    """生成問答請求"""
    questions_per_chunk: int = Field(
        default=3, ge=1, le=10, 
        description="每個切片生成的問題數量"
    )
    max_questions: int = Field(
        default=100, ge=1, le=500,
        description="本次操作最多生成的問題數量"
    )
    overwrite: bool = Field(
        default=False,
        description="是否覆蓋已生成過的問題"
    )
    chunk_range: Optional[List[int]] = Field(
        default=None,
        description="選定問答生成的切片範圍 [start_index, end_index]"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "questions_per_chunk": 3,
                "max_questions": 50,
                "overwrite": False,
                "chunk_range": [0, 10]
            }
        }


class GenerateProgressResponse(BaseModel):
    """問答生成進度回應（SSE 格式）"""
    document_id: int
    status: str = Field(..., description="processing, completed, error")
    current_chunk: int
    total_chunks: int
    questions_generated: int
    progress: float = Field(..., ge=0.0, le=100.0)
    message: Optional[str] = None
    error: Optional[str] = None


class QuestionExport(BaseModel):
    """問答匯出格式"""
    id: int
    question: str
    options: Dict[str, str]
    correct_answer: str
    explanation: Optional[str] = None
    source_chunk_index: int
