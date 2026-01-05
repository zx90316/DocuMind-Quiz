"""
DocuMind Quiz - Question Model
問答資料模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class CorrectAnswer(str, enum.Enum):
    """正確答案選項枚舉"""
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class Question(Base):
    """問答資料表"""
    __tablename__ = "questions"
    
    id = Column(Integer, primary_key=True, index=True)
    chunk_id = Column(Integer, ForeignKey("chunks.id"), nullable=False, index=True)
    
    # 問題內容
    question_text = Column(Text, nullable=False)
    
    # 四個選項
    option_a = Column(Text, nullable=False)
    option_b = Column(Text, nullable=False)
    option_c = Column(Text, nullable=False)
    option_d = Column(Text, nullable=False)
    
    # 正確答案
    correct_answer = Column(SQLEnum(CorrectAnswer), nullable=False)
    
    # 答案解析
    explanation = Column(Text, nullable=True)
    
    # 時間戳記
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 關聯
    chunk = relationship("Chunk", back_populates="questions")
    exam_questions = relationship("ExamQuestion", back_populates="question", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Question {self.id}: {self.question_text[:50]}...>"
    
    def to_dict(self) -> dict:
        """轉換為字典格式"""
        return {
            "id": self.id,
            "question": self.question_text,
            "options": {
                "A": self.option_a,
                "B": self.option_b,
                "C": self.option_c,
                "D": self.option_d
            },
            "correct_answer": self.correct_answer.value,
            "explanation": self.explanation
        }
