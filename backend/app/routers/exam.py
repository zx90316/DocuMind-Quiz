"""
DocuMind Quiz - Exam Router
試卷管理 API 端點
"""
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.question import Question
from app.models.exam import Exam, ExamQuestion, ExamResult, ExamTemplateStyle
from app.schemas.exam import (
    ExamCreate, ExamResponse, ExamDetailResponse, ExamListResponse,
    ExamSubmit, ExamResultResponse, ExamQuestionItem, WrongQuestionItem
)
from app.dependencies import get_current_verified_user


router = APIRouter(prefix="/exams", tags=["試卷管理"])


@router.get("", response_model=ExamListResponse)
async def list_exams(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    列出當前用戶的所有試卷
    """
    query = db.query(Exam).filter(Exam.user_id == current_user.id)
    total = query.count()
    exams = query.order_by(Exam.created_at.desc()).offset(skip).limit(limit).all()
    
    return ExamListResponse(
        total=total,
        exams=[ExamResponse.model_validate(exam) for exam in exams]
    )


@router.post("", response_model=ExamResponse, status_code=status.HTTP_201_CREATED)
async def create_exam(
    exam_data: ExamCreate,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    建立試卷
    
    從指定的問答 ID 建立試卷
    """
    # 驗證問答所有權
    questions = db.query(Question).filter(
        Question.id.in_(exam_data.question_ids)
    ).all()
    
    if len(questions) != len(exam_data.question_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="部分問答不存在"
        )
    
    # 建立試卷
    exam = Exam(
        user_id=current_user.id,
        title=exam_data.title,
        description=exam_data.description,
        template_style=exam_data.template_style,
        total_questions=len(exam_data.question_ids)
    )
    
    db.add(exam)
    db.flush()  # 取得 exam.id
    
    # 建立試卷題目關聯
    for order, question_id in enumerate(exam_data.question_ids, start=1):
        exam_question = ExamQuestion(
            exam_id=exam.id,
            question_id=question_id,
            question_order=order
        )
        db.add(exam_question)
    
    db.commit()
    db.refresh(exam)
    
    return exam


@router.get("/{exam_id}", response_model=ExamDetailResponse)
async def get_exam(
    exam_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    取得試卷詳情（用於作答）
    
    注意：不包含正確答案
    """
    exam = db.query(Exam).filter(
        Exam.id == exam_id,
        Exam.user_id == current_user.id
    ).first()
    
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="試卷不存在"
        )
    
    # 取得題目（按順序）
    exam_questions = db.query(ExamQuestion).filter(
        ExamQuestion.exam_id == exam_id
    ).order_by(ExamQuestion.question_order).all()
    
    questions = []
    for eq in exam_questions:
        q = eq.question
        questions.append(ExamQuestionItem(
            id=q.id,
            question_order=eq.question_order,
            question_text=q.question_text,
            option_a=q.option_a,
            option_b=q.option_b,
            option_c=q.option_c,
            option_d=q.option_d
        ))
    
    return ExamDetailResponse(
        id=exam.id,
        title=exam.title,
        description=exam.description,
        template_style=exam.template_style,
        total_questions=exam.total_questions,
        questions=questions
    )


@router.post("/{exam_id}/start", response_model=dict)
async def start_exam(
    exam_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    開始作答試卷
    
    建立一個新的作答記錄
    """
    exam = db.query(Exam).filter(
        Exam.id == exam_id,
        Exam.user_id == current_user.id
    ).first()
    
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="試卷不存在"
        )
    
    # 建立作答記錄
    result = ExamResult(
        exam_id=exam_id,
        user_id=current_user.id,
        total=exam.total_questions
    )
    
    db.add(result)
    db.commit()
    db.refresh(result)
    
    return {
        "result_id": result.id,
        "message": "已開始作答",
        "started_at": result.started_at.isoformat()
    }


@router.post("/{exam_id}/submit", response_model=ExamResultResponse)
async def submit_exam(
    exam_id: int,
    submit_data: ExamSubmit,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    提交試卷答案
    
    計算分數並整理錯題
    """
    exam = db.query(Exam).filter(
        Exam.id == exam_id,
        Exam.user_id == current_user.id
    ).first()
    
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="試卷不存在"
        )
    
    # 取得最新的作答記錄
    result = db.query(ExamResult).filter(
        ExamResult.exam_id == exam_id,
        ExamResult.user_id == current_user.id,
        ExamResult.submitted_at.is_(None)
    ).order_by(ExamResult.started_at.desc()).first()
    
    if not result:
        # 如果沒有進行中的作答，建立新的
        result = ExamResult(
            exam_id=exam_id,
            user_id=current_user.id,
            total=exam.total_questions
        )
        db.add(result)
        db.flush()
    
    # 取得所有題目
    exam_questions = db.query(ExamQuestion).filter(
        ExamQuestion.exam_id == exam_id
    ).all()
    
    # 計算分數
    score = 0
    wrong_questions = []
    
    for eq in exam_questions:
        question = eq.question
        user_answer = submit_data.answers.get(str(question.id), "")
        
        if user_answer.upper() == question.correct_answer.value:
            score += 1
        else:
            wrong_questions.append({
                "question_id": question.id,
                "question_text": question.question_text,
                "option_a": question.option_a,
                "option_b": question.option_b,
                "option_c": question.option_c,
                "option_d": question.option_d,
                "user_answer": user_answer.upper() if user_answer else "未作答",
                "correct_answer": question.correct_answer.value,
                "explanation": question.explanation
            })
    
    # 更新結果
    result.answers = submit_data.answers
    result.score = score
    result.wrong_questions = wrong_questions
    result.submitted_at = datetime.utcnow()
    
    db.commit()
    db.refresh(result)
    
    return ExamResultResponse(
        id=result.id,
        exam_id=exam_id,
        exam_title=exam.title,
        score=result.score,
        total=result.total,
        percentage=result.percentage,
        wrong_questions=[WrongQuestionItem(**wq) for wq in wrong_questions],
        started_at=result.started_at,
        submitted_at=result.submitted_at
    )


@router.get("/{exam_id}/results", response_model=List[ExamResultResponse])
async def list_exam_results(
    exam_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    列出試卷的所有作答記錄
    """
    exam = db.query(Exam).filter(
        Exam.id == exam_id,
        Exam.user_id == current_user.id
    ).first()
    
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="試卷不存在"
        )
    
    results = db.query(ExamResult).filter(
        ExamResult.exam_id == exam_id,
        ExamResult.submitted_at.isnot(None)
    ).order_by(ExamResult.submitted_at.desc()).all()
    
    return [
        ExamResultResponse(
            id=r.id,
            exam_id=exam_id,
            exam_title=exam.title,
            score=r.score,
            total=r.total,
            percentage=r.percentage,
            wrong_questions=[WrongQuestionItem(**wq) for wq in (r.wrong_questions or [])],
            started_at=r.started_at,
            submitted_at=r.submitted_at
        )
        for r in results
    ]


@router.get("/{exam_id}/download")
async def download_exam_html(
    exam_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    下載試卷 HTML 檔案
    
    生成可離線使用的互動式試卷
    """
    exam = db.query(Exam).filter(
        Exam.id == exam_id,
        Exam.user_id == current_user.id
    ).first()
    
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="試卷不存在"
        )
    
    from app.services.exam_generator import generate_exam_html
    
    html_content = await generate_exam_html(exam_id, db)
    
    return HTMLResponse(
        content=html_content,
        headers={
            "Content-Disposition": f'attachment; filename="{exam.title}.html"'
        }
    )


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(
    exam_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    刪除試卷
    """
    exam = db.query(Exam).filter(
        Exam.id == exam_id,
        Exam.user_id == current_user.id
    ).first()
    
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="試卷不存在"
        )
    
    db.delete(exam)
    db.commit()
    
    return None
