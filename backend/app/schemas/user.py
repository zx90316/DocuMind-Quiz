"""
DocuMind Quiz - User Schemas
用戶相關的 Pydantic 模型
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field

from app.models.user import UserRole


class UserCreate(BaseModel):
    """用戶註冊請求"""
    email: EmailStr = Field(..., description="電子郵件地址")
    password: str = Field(..., min_length=8, max_length=100, description="密碼（至少 8 個字元）")
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "password123"
            }
        }


class UserLogin(BaseModel):
    """用戶登入請求"""
    email: EmailStr = Field(..., description="電子郵件地址")
    password: str = Field(..., description="密碼")


class UserResponse(BaseModel):
    """用戶資訊回應"""
    id: int
    email: EmailStr
    role: UserRole
    is_verified: bool
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """用戶資訊更新請求"""
    password: Optional[str] = Field(None, min_length=8, max_length=100)


class TokenResponse(BaseModel):
    """Token 回應"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token 過期時間（秒）")
    user: UserResponse


class VerifyEmailRequest(BaseModel):
    """重新發送驗證信請求"""
    email: EmailStr


class AdminUserUpdate(BaseModel):
    """管理員更新用戶請求"""
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
