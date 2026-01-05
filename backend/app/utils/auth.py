"""
DocuMind Quiz - Authentication Utilities
JWT Token 處理與密碼加密
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import secrets

from jose import jwt, JWTError
from passlib.context import CryptContext

from app.config import settings


# 密碼加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """驗證密碼"""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """取得密碼雜湊值"""
    return pwd_context.hash(password)


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    建立存取 Token
    
    Args:
        data: Token 內容資料
        expires_delta: 過期時間差
        
    Returns:
        編碼後的 JWT Token
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )
    
    to_encode.update({
        "exp": expire,
        "type": "access"
    })
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.jwt_algorithm
    )
    
    return encoded_jwt


def create_refresh_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    建立刷新 Token
    
    Args:
        data: Token 內容資料
        expires_delta: 過期時間差
        
    Returns:
        編碼後的 JWT Token
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            days=settings.jwt_refresh_token_expire_days
        )
    
    to_encode.update({
        "exp": expire,
        "type": "refresh"
    })
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.jwt_algorithm
    )
    
    return encoded_jwt


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    解碼 Token
    
    Args:
        token: JWT Token
        
    Returns:
        Token 內容資料，無效則返回 None
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm]
        )
        return payload
    except JWTError:
        return None


def generate_verification_token() -> str:
    """
    產生 Email 驗證 Token
    
    Returns:
        隨機產生的驗證 Token
    """
    return secrets.token_urlsafe(32)


def get_token_expiry_seconds() -> int:
    """取得 Token 過期時間（秒）"""
    return settings.jwt_access_token_expire_minutes * 60
