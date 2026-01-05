"""
DocuMind Quiz - Exam Models
試卷相關資料模型：試卷、試卷題目、作答結果
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class ExamTemplateStyle(str, enum.Enum):
    """試卷模板樣式枚舉"""
    MODERN = "modern"       # 現代風格
    CLASSIC = "classic"     # 經典風格
    MINIMAL = "minimal"     # 極簡風格


class Exam(Base):
    """試卷資料表"""
    __tablename__ = "exams"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # 試卷資訊
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    
    # 模板樣式
    template_style = Column(SQLEnum(ExamTemplateStyle), default=ExamTemplateStyle.MODERN)
    
    # 統計資訊
    total_questions = Column(Integer, default=0)
    
    # 時間戳記
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 關聯
    creator = relationship("User", back_populates="exams")
    exam_questions = relationship("ExamQuestion", back_populates="exam", cascade="all, delete-orphan")
    results = relationship("ExamResult", back_populates="exam", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Exam {self.title}>"


class ExamQuestion(Base):
    """試卷題目關聯表（多對多）"""
    __tablename__ = "exam_questions"
    
    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False, index=True)
    
    # 題目在試卷中的順序
    question_order = Column(Integer, nullable=False)
    
    # 關聯
    exam = relationship("Exam", back_populates="exam_questions")
    question = relationship("Question", back_populates="exam_questions")
    
    def __repr__(self):
        return f"<ExamQuestion exam={self.exam_id} question={self.question_id}>"


class ExamResult(Base):
    """試卷作答結果資料表"""
    __tablename__ = "exam_results"
    
    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # 作答資料 (JSON 格式: {"question_id": "answer", ...})
    answers = Column(JSON, nullable=True)
    
    # 成績
    score = Column(Integer, default=0)          # 正確題數
    total = Column(Integer, default=0)          # 總題數
    
    # 錯題 (JSON 格式: [{"question_id": 1, "user_answer": "A", "correct_answer": "B", ...}, ...])
    wrong_questions = Column(JSON, nullable=True)
    
    # 時間戳記
    started_at = Column(DateTime, default=datetime.utcnow)
    submitted_at = Column(DateTime, nullable=True)
    
    # 關聯
    exam = relationship("Exam", back_populates="results")
    user = relationship("User", back_populates="exam_results")
    
    def __repr__(self):
        return f"<ExamResult exam={self.exam_id} user={self.user_id} score={self.score}/{self.total}>"
    
    @property
    def percentage(self) -> float:
        """計算得分百分比"""
        if self.total == 0:
            return 0.0
        return round((self.score / self.total) * 100, 2)
    
    @property
    def is_submitted(self) -> bool:
        """檢查是否已交卷"""
        return self.submitted_at is not None
