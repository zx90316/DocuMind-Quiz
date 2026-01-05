"""
DocuMind Quiz - Routers Package
"""
from app.routers.auth import router as auth_router
from app.routers.documents import router as documents_router
from app.routers.chunks import router as chunks_router
from app.routers.questions import router as questions_router
from app.routers.exam import router as exam_router
from app.routers.admin import router as admin_router

__all__ = [
    "auth_router",
    "documents_router",
    "chunks_router",
    "questions_router",
    "exam_router",
    "admin_router"
]
