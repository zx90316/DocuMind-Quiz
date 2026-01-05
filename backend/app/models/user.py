"""
DocuMind Quiz - User Model
用戶資料模型，包含管理員角色
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class UserRole(str, enum.Enum):
    """用戶角色枚舉"""
    USER = "user"
    ADMIN = "admin"


class User(Base):
    """用戶資料表"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    
    # 用戶角色
    role = Column(SQLEnum(UserRole), default=UserRole.USER, nullable=False)
    
    # Email 驗證
    is_verified = Column(Boolean, default=False)
    verification_token = Column(String(255), nullable=True)
    token_expires_at = Column(DateTime, nullable=True)
    
    # 帳號狀態
    is_active = Column(Boolean, default=True)
    
    # 時間戳記
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login_at = Column(DateTime, nullable=True)
    
    # 關聯
    documents = relationship("Document", back_populates="owner", cascade="all, delete-orphan")
    exams = relationship("Exam", back_populates="creator", cascade="all, delete-orphan")
    exam_results = relationship("ExamResult", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User {self.email}>"
    
    @property
    def is_admin(self) -> bool:
        """檢查是否為管理員"""
        return self.role == UserRole.ADMIN
