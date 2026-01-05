"""
DocuMind Quiz - Auth Router
認證相關 API 端點
"""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import (
    UserCreate, UserLogin, UserResponse, 
    TokenResponse, VerifyEmailRequest
)
from app.utils.auth import (
    get_password_hash, verify_password,
    create_access_token, create_refresh_token,
    decode_token, generate_verification_token,
    get_token_expiry_seconds
)
from app.services.email_service import email_service
from app.dependencies import get_current_user
from app.config import settings


router = APIRouter(prefix="/auth", tags=["認證"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    """
    用戶註冊
    
    - 建立新用戶帳號
    - 發送 Email 驗證信（模擬模式會輸出到 console）
    """
    # 檢查 Email 是否已存在
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="此電子郵件已被註冊"
        )
    
    # 產生驗證 Token
    verification_token = generate_verification_token()
    token_expires = datetime.utcnow() + timedelta(hours=24)
    
    # 建立用戶
    user = User(
        email=user_data.email,
        password_hash=get_password_hash(user_data.password),
        verification_token=verification_token,
        token_expires_at=token_expires,
        is_verified=False,
        is_active=True
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # 發送驗證信
    await email_service.send_verification_email(
        to_email=user.email,
        verification_token=verification_token
    )
    
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):
    """
    用戶登入
    
    - 驗證帳號密碼
    - 返回 JWT Token
    """
    # 查找用戶
    user = db.query(User).filter(User.email == login_data.email).first()
    
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="電子郵件或密碼錯誤"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="帳號已被停用"
        )
    
    # 更新最後登入時間
    user.last_login_at = datetime.utcnow()
    db.commit()
    
    # 產生 Token
    token_data = {"sub": str(user.id)}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=get_token_expiry_seconds(),
        user=UserResponse.model_validate(user)
    )


@router.get("/verify/{token}")
async def verify_email(
    token: str,
    db: Session = Depends(get_db)
):
    """
    驗證 Email
    
    - 透過驗證連結中的 Token 驗證用戶 Email
    """
    user = db.query(User).filter(User.verification_token == token).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="驗證連結無效"
        )
    
    if user.token_expires_at and user.token_expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="驗證連結已過期，請重新發送驗證信"
        )
    
    # 標記為已驗證
    user.is_verified = True
    user.verification_token = None
    user.token_expires_at = None
    db.commit()
    
    return {"message": "電子郵件驗證成功！您現在可以登入了。"}


@router.post("/resend-verification")
async def resend_verification(
    request: VerifyEmailRequest,
    db: Session = Depends(get_db)
):
    """
    重新發送驗證信
    """
    user = db.query(User).filter(User.email == request.email).first()
    
    if not user:
        # 不透露用戶是否存在
        return {"message": "如果您的電子郵件已註冊，將會收到驗證信。"}
    
    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="此帳號已經驗證過了"
        )
    
    # 產生新的驗證 Token
    verification_token = generate_verification_token()
    user.verification_token = verification_token
    user.token_expires_at = datetime.utcnow() + timedelta(hours=24)
    db.commit()
    
    # 發送驗證信
    await email_service.send_verification_email(
        to_email=user.email,
        verification_token=verification_token
    )
    
    return {"message": "驗證信已發送，請檢查您的電子郵件。"}


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    refresh_token: str,
    db: Session = Depends(get_db)
):
    """
    刷新 Access Token
    """
    payload = decode_token(refresh_token)
    
    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh Token 無效或已過期"
        )
    
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用戶不存在或已被停用"
        )
    
    # 產生新的 Token
    token_data = {"sub": str(user.id)}
    new_access_token = create_access_token(token_data)
    new_refresh_token = create_refresh_token(token_data)
    
    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        expires_in=get_token_expiry_seconds(),
        user=UserResponse.model_validate(user)
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user)
):
    """
    取得當前用戶資訊
    """
    return current_user
