"""
DocuMind Quiz - Questions Router
問答管理 API 端點
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import json

from app.database import get_db
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.chunk import Chunk
from app.models.question import Question
from app.schemas.question import (
    QuestionCreate, QuestionResponse, QuestionUpdate,
    QuestionListResponse, GenerateQuestionsRequest
)
from app.dependencies import get_current_verified_user


router = APIRouter(prefix="/questions", tags=["問答管理"])


@router.get("/document/{document_id}", response_model=QuestionListResponse)
async def list_questions(
    document_id: int,
    chunk_id: Optional[int] = None,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    列出文檔的所有問答
    
    可選擇只列出特定切片的問答
    """
    # 驗證文檔所有權
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    # 查詢問答
    query = db.query(Question).join(Chunk).filter(
        Chunk.document_id == document_id
    )
    
    if chunk_id:
        query = query.filter(Chunk.id == chunk_id)
    
    questions = query.order_by(Chunk.chunk_index, Question.id).all()
    
    return QuestionListResponse(
        total=len(questions),
        questions=[QuestionResponse.model_validate(q) for q in questions]
    )


@router.post("/document/{document_id}/generate")
async def generate_questions(
    document_id: int,
    request: GenerateQuestionsRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    生成問答
    
    - 使用 Ollama LLM 為每個切片生成問答
    - 非同步處理，立即返回
    - 可透過 SSE 端點追蹤進度
    """
    # 驗證文檔所有權
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    # 檢查切片是否存在
    chunk_count = db.query(Chunk).filter(
        Chunk.document_id == document_id
    ).count()
    
    if chunk_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文檔尚未切片，請先執行切片"
        )
    
    # 更新狀態
    document.status = DocumentStatus.GENERATING
    db.commit()
    
    # 背景執行問答生成
    from app.services.agent import generate_questions_for_document
    background_tasks.add_task(
        generate_questions_for_document,
        document_id,
        request.questions_per_chunk,
        request.max_questions,
        request.overwrite,
        request.chunk_range
    )
    
    return {
        "message": "問答生成已開始",
        "document_id": document_id,
        "status": "generating"
    }


@router.get("/document/{document_id}/generate/progress")
async def generate_progress(
    document_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    取得問答生成進度 (SSE)
    
    返回 Server-Sent Events 流
    """
    # 驗證文檔所有權
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    from app.services.progress import get_progress_stream
    
    return StreamingResponse(
        get_progress_stream(document_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    取得問答詳情
    """
    question = db.query(Question).join(Chunk).join(Document).filter(
        Question.id == question_id,
        Document.user_id == current_user.id
    ).first()
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="問答不存在"
        )
    
    return question


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    question_data: QuestionCreate,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    手動建立問答
    """
    # 驗證切片所有權
    chunk = db.query(Chunk).join(Document).filter(
        Chunk.id == question_data.chunk_id,
        Document.user_id == current_user.id
    ).first()
    
    if not chunk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="切片不存在"
        )
    
    question = Question(
        chunk_id=question_data.chunk_id,
        question_text=question_data.question_text,
        option_a=question_data.option_a,
        option_b=question_data.option_b,
        option_c=question_data.option_c,
        option_d=question_data.option_d,
        correct_answer=question_data.correct_answer,
        explanation=question_data.explanation
    )
    
    db.add(question)
    
    # 更新統計
    chunk.question_count += 1
    chunk.document.question_count += 1
    
    db.commit()
    db.refresh(question)
    
    return question


@router.put("/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: int,
    update_data: QuestionUpdate,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    更新問答
    """
    question = db.query(Question).join(Chunk).join(Document).filter(
        Question.id == question_id,
        Document.user_id == current_user.id
    ).first()
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="問答不存在"
        )
    
    # 更新非 None 欄位
    update_dict = update_data.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        if value is not None:
            setattr(question, key, value)
    
    db.commit()
    db.refresh(question)
    
    return question


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    刪除問答
    """
    question = db.query(Question).join(Chunk).join(Document).filter(
        Question.id == question_id,
        Document.user_id == current_user.id
    ).first()
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="問答不存在"
        )
    
    chunk = question.chunk
    document = chunk.document
    
    # 刪除問答
    db.delete(question)
    
    # 更新統計
    chunk.question_count -= 1
    document.question_count -= 1
    
    db.commit()
    
    return None
