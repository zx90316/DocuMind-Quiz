"""
DocuMind Quiz - Schemas Package
"""
from app.schemas.user import (
    UserCreate, UserLogin, UserResponse, UserUpdate,
    TokenResponse, VerifyEmailRequest
)
from app.schemas.document import (
    DocumentCreate, DocumentResponse, DocumentUpdate,
    DocumentListResponse, ChunkRequest
)
from app.schemas.chunk import (
    ChunkResponse, ChunkUpdate, ChunkListResponse
)
from app.schemas.question import (
    QuestionCreate, QuestionResponse, QuestionUpdate,
    GenerateQuestionsRequest, GenerateProgressResponse
)
from app.schemas.exam import (
    ExamCreate, ExamResponse, ExamSubmit, ExamResultResponse
)

__all__ = [
    # User
    "UserCreate", "UserLogin", "UserResponse", "UserUpdate",
    "TokenResponse", "VerifyEmailRequest",
    # Document
    "DocumentCreate", "DocumentResponse", "DocumentUpdate",
    "DocumentListResponse", "ChunkRequest",
    # Chunk
    "ChunkResponse", "ChunkUpdate", "ChunkListResponse",
    # Question
    "QuestionCreate", "QuestionResponse", "QuestionUpdate",
    "GenerateQuestionsRequest", "GenerateProgressResponse",
    # Exam
    "ExamCreate", "ExamResponse", "ExamSubmit", "ExamResultResponse"
]
