"""
DocuMind Quiz - Exam Schemas
試卷相關的 Pydantic 模型
"""
from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from app.models.exam import ExamTemplateStyle


class ExamCreate(BaseModel):
    """建立試卷請求"""
    title: str = Field(..., min_length=1, max_length=255, description="試卷標題")
    description: Optional[str] = Field(None, description="試卷描述")
    template_style: ExamTemplateStyle = Field(
        default=ExamTemplateStyle.MODERN,
        description="試卷模板樣式"
    )
    question_ids: List[int] = Field(..., min_length=1, description="題目 ID 列表")
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "第一章測驗",
                "description": "測試對第一章內容的理解",
                "template_style": "modern",
                "question_ids": [1, 2, 3, 4, 5]
            }
        }


class ExamQuestionItem(BaseModel):
    """試卷中的題目"""
    id: int
    question_order: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    # 注意：不包含正確答案，避免洩漏給前端


class ExamResponse(BaseModel):
    """試卷資訊回應"""
    id: int
    title: str
    description: Optional[str] = None
    template_style: ExamTemplateStyle
    total_questions: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ExamDetailResponse(BaseModel):
    """試卷詳情回應（包含題目，用於作答）"""
    id: int
    title: str
    description: Optional[str] = None
    template_style: ExamTemplateStyle
    total_questions: int
    questions: List[ExamQuestionItem]


class ExamListResponse(BaseModel):
    """試卷列表回應"""
    total: int
    exams: List[ExamResponse]


class ExamSubmit(BaseModel):
    """提交試卷作答"""
    answers: Dict[int, str] = Field(
        ..., 
        description="作答內容，格式: {question_id: 'A'/'B'/'C'/'D'}"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "answers": {
                    "1": "A",
                    "2": "B",
                    "3": "C"
                }
            }
        }


class WrongQuestionItem(BaseModel):
    """錯題項目"""
    question_id: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    user_answer: str
    correct_answer: str
    explanation: Optional[str] = None


class ExamResultResponse(BaseModel):
    """試卷結果回應"""
    id: int
    exam_id: int
    exam_title: str
    score: int
    total: int
    percentage: float
    wrong_questions: List[WrongQuestionItem]
    started_at: datetime
    submitted_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ExamResultListResponse(BaseModel):
    """試卷結果列表回應"""
    total: int
    results: List[ExamResultResponse]
