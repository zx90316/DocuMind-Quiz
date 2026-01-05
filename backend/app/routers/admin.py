"""
DocuMind Quiz - Admin Router
管理員專用 API 端點
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.document import Document
from app.schemas.user import UserResponse, AdminUserUpdate
from app.dependencies import get_current_admin_user


router = APIRouter(prefix="/admin", tags=["管理員"])


@router.get("/users")
async def list_users(
    skip: int = 0,
    limit: int = 50,
    role: Optional[UserRole] = None,
    is_verified: Optional[bool] = None,
    is_active: Optional[bool] = None,
    admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """
    列出所有用戶（管理員專用）
    """
    query = db.query(User)
    
    if role:
        query = query.filter(User.role == role)
    if is_verified is not None:
        query = query.filter(User.is_verified == is_verified)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    total = query.count()
    users = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "users": [UserResponse.model_validate(u) for u in users]
    }


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """
    取得用戶詳情（管理員專用）
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用戶不存在"
        )
    
    return user


@router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    update_data: AdminUserUpdate,
    admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """
    更新用戶資訊（管理員專用）
    
    可更新：
    - 角色
    - 啟用狀態
    - 驗證狀態
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用戶不存在"
        )
    
    # 防止管理員降級自己
    if user.id == admin_user.id and update_data.role == UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能降級自己的管理員權限"
        )
    
    # 更新欄位
    if update_data.role is not None:
        user.role = update_data.role
    if update_data.is_active is not None:
        user.is_active = update_data.is_active
    if update_data.is_verified is not None:
        user.is_verified = update_data.is_verified
    
    db.commit()
    db.refresh(user)
    
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """
    刪除用戶（管理員專用）
    
    注意：這會同時刪除該用戶的所有文檔、切片、問答和試卷
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用戶不存在"
        )
    
    # 防止刪除自己
    if user.id == admin_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能刪除自己的帳號"
        )
    
    db.delete(user)
    db.commit()
    
    return None


@router.get("/stats")
async def get_system_stats(
    admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """
    取得系統統計資訊（管理員專用）
    """
    from app.models.chunk import Chunk
    from app.models.question import Question
    from app.models.exam import Exam, ExamResult
    
    return {
        "users": {
            "total": db.query(User).count(),
            "verified": db.query(User).filter(User.is_verified == True).count(),
            "admins": db.query(User).filter(User.role == UserRole.ADMIN).count()
        },
        "documents": {
            "total": db.query(Document).count()
        },
        "chunks": {
            "total": db.query(Chunk).count()
        },
        "questions": {
            "total": db.query(Question).count()
        },
        "exams": {
            "total": db.query(Exam).count(),
            "submissions": db.query(ExamResult).filter(
                ExamResult.submitted_at.isnot(None)
            ).count()
        }
    }
