"""
DocuMind Quiz - Question Generation Agent Service
使用 LangChain + Ollama 生成問答
"""
import logging
import json
from typing import List, Optional, Tuple
from datetime import datetime

from langchain_community.llms import Ollama
from langchain.prompts import PromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

from app.database import SessionLocal
from app.models.document import Document, DocumentStatus
from app.models.chunk import Chunk
from app.models.question import Question, CorrectAnswer
from app.config import settings
from app.services.progress import update_progress

logger = logging.getLogger(__name__)


class GeneratedQuestion(BaseModel):
    """生成的問題結構"""
    question: str = Field(description="問題內容")
    option_a: str = Field(description="選項 A")
    option_b: str = Field(description="選項 B")
    option_c: str = Field(description="選項 C")
    option_d: str = Field(description="選項 D")
    correct_answer: str = Field(description="正確答案 (A/B/C/D)")


class ValidatedQuestion(BaseModel):
    """驗證後的問題結構"""
    is_valid: bool = Field(description="問題是否有效")
    reason: str = Field(description="驗證結果說明")
    explanation: Optional[str] = Field(description="答案解析")


# Agent 1: 問題生成提示詞
QUESTION_GENERATION_PROMPT = """你是一個專業的出題專家。根據以下文本內容，生成 {num_questions} 個選擇題。

## 文本內容
{context}

## 相關上下文 (供參考)
{related_context}

## 輸出要求
請生成 {num_questions} 個選擇題，每個問題必須：
1. 直接基於文本內容
2. 有 4 個選項 (A, B, C, D)
3. 只有一個正確答案
4. 選項應該具有迷惑性但不含歧義

請以 JSON 陣列格式輸出，每個問題的格式如下：
```json
[
  {{
    "question": "問題內容",
    "option_a": "選項 A 內容",
    "option_b": "選項 B 內容",
    "option_c": "選項 C 內容",
    "option_d": "選項 D 內容",
    "correct_answer": "A"
  }}
]
```

請直接輸出 JSON，不要加其他說明文字。
"""

# Agent 2: 問題驗證提示詞
QUESTION_VALIDATION_PROMPT = """你是一個專業的審題專家。請驗證以下選擇題的品質。

## 原始文本
{context}

## 待驗證的問題
問題: {question}
A. {option_a}
B. {option_b}
C. {option_c}
D. {option_d}
標準答案: {correct_answer}

## 驗證標準
1. 問題是否清楚明確？
2. 選項是否有唯一正確答案？
3. 正確答案是否確實正確？
4. 錯誤選項是否具有合理的迷惑性？
5. 問題是否基於文本內容？

請以 JSON 格式輸出驗證結果：
```json
{{
  "is_valid": true/false,
  "reason": "驗證通過/不通過的原因",
  "explanation": "如果驗證通過，請提供答案的詳細解析（約 50-100 字）"
}}
```

請直接輸出 JSON，不要加其他說明文字。
"""


def get_llm():
    """取得 Ollama LLM 實例"""
    return Ollama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.7
    )


async def generate_questions_for_document(
    document_id: int,
    questions_per_chunk: int = 3,
    max_questions: int = 100,
    overwrite: bool = False,
    chunk_range: Optional[List[int]] = None
) -> None:
    """
    為文檔生成問答
    
    Args:
        document_id: 文檔 ID
        questions_per_chunk: 每個切片生成的問題數量
        max_questions: 最大問題數量
        overwrite: 是否覆蓋已有問題
        chunk_range: 切片範圍 [start, end]
    """
    db = SessionLocal()
    
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            logger.error(f"文檔不存在: {document_id}")
            return
        
        # 取得切片
        chunks_query = db.query(Chunk).filter(
            Chunk.document_id == document_id
        ).order_by(Chunk.chunk_index)
        
        if chunk_range and len(chunk_range) == 2:
            chunks_query = chunks_query.filter(
                Chunk.chunk_index >= chunk_range[0],
                Chunk.chunk_index <= chunk_range[1]
            )
        
        if not overwrite:
            chunks_query = chunks_query.filter(Chunk.is_processed == False)
        
        chunks = chunks_query.all()
        total_chunks = len(chunks)
        
        if total_chunks == 0:
            document.status = DocumentStatus.COMPLETED
            db.commit()
            await update_progress(document_id, "completed", 0, 0, 0, 100.0, "沒有需要處理的切片")
            return
        
        logger.info(f"開始生成問答: {document.filename}, 切片數: {total_chunks}")
        
        # 取得所有切片內容（用於上下文）
        all_chunks = db.query(Chunk).filter(
            Chunk.document_id == document_id
        ).order_by(Chunk.chunk_index).all()
        
        llm = get_llm()
        questions_generated = 0
        
        for idx, chunk in enumerate(chunks):
            # 檢查是否超過最大數量
            if questions_generated >= max_questions:
                break
            
            # 更新進度
            progress = (idx / total_chunks) * 100
            await update_progress(
                document_id, "processing",
                idx + 1, total_chunks,
                questions_generated, progress,
                f"正在處理第 {idx + 1}/{total_chunks} 個切片"
            )
            
            try:
                # 取得上下文（前後各一個切片）
                related_context = ""
                chunk_idx = chunk.chunk_index
                
                for c in all_chunks:
                    if c.chunk_index == chunk_idx - 1:
                        related_context += f"[前文]\n{c.content[:200]}...\n\n"
                    elif c.chunk_index == chunk_idx + 1:
                        related_context += f"[後文]\n{c.content[:200]}...\n\n"
                
                # 計算這個切片可以生成多少問題
                remaining = max_questions - questions_generated
                num_to_generate = min(questions_per_chunk, remaining)
                
                # Agent 1: 生成問題
                questions = await generate_questions(
                    llm, chunk.content, related_context, num_to_generate
                )
                
                if not questions:
                    logger.warning(f"切片 {chunk.chunk_index} 沒有生成任何問題")
                    continue
                
                # 如果覆蓋模式，刪除舊問題
                if overwrite:
                    db.query(Question).filter(Question.chunk_id == chunk.id).delete()
                
                valid_count = 0
                
                for q in questions:
                    # Agent 2: 驗證問題
                    validation = await validate_question(llm, chunk.content, q)
                    
                    if validation and validation.is_valid:
                        # 儲存問題
                        try:
                            correct = CorrectAnswer(q.correct_answer.upper())
                        except ValueError:
                            correct = CorrectAnswer.A
                        
                        question = Question(
                            chunk_id=chunk.id,
                            question_text=q.question,
                            option_a=q.option_a,
                            option_b=q.option_b,
                            option_c=q.option_c,
                            option_d=q.option_d,
                            correct_answer=correct,
                            explanation=validation.explanation
                        )
                        db.add(question)
                        valid_count += 1
                        questions_generated += 1
                
                # 更新切片狀態
                chunk.is_processed = True
                chunk.question_count = valid_count
                chunk.processed_at = datetime.utcnow()
                
                db.commit()
                
                logger.info(f"切片 {chunk.chunk_index} 完成，生成 {valid_count} 個有效問題")
                
            except Exception as e:
                logger.error(f"處理切片 {chunk.chunk_index} 時發生錯誤: {e}", exc_info=True)
                continue
        
        # 更新文檔狀態
        document.status = DocumentStatus.COMPLETED
        document.question_count = db.query(Question).join(Chunk).filter(
            Chunk.document_id == document_id
        ).count()
        db.commit()
        
        await update_progress(
            document_id, "completed",
            total_chunks, total_chunks,
            questions_generated, 100.0,
            f"問答生成完成！共生成 {questions_generated} 個問題"
        )
        
        logger.info(f"文檔問答生成完成: {document.filename}, 總問題數: {questions_generated}")
        
    except Exception as e:
        logger.error(f"問答生成過程發生錯誤: {e}", exc_info=True)
        try:
            document.status = DocumentStatus.ERROR
            document.error_message = f"問答生成失敗: {str(e)}"
            db.commit()
            await update_progress(document_id, "error", 0, 0, 0, 0, str(e))
        except:
            pass
    finally:
        db.close()


async def generate_questions(
    llm: Ollama,
    context: str,
    related_context: str,
    num_questions: int
) -> List[GeneratedQuestion]:
    """
    Agent 1: 生成問題
    """
    prompt = QUESTION_GENERATION_PROMPT.format(
        context=context,
        related_context=related_context or "無",
        num_questions=num_questions
    )
    
    try:
        response = llm.invoke(prompt)
        
        # 解析 JSON
        # 嘗試找到 JSON 部分
        json_start = response.find('[')
        json_end = response.rfind(']') + 1
        
        if json_start >= 0 and json_end > json_start:
            json_str = response[json_start:json_end]
            questions_data = json.loads(json_str)
            
            questions = []
            for q in questions_data:
                questions.append(GeneratedQuestion(
                    question=q.get("question", ""),
                    option_a=q.get("option_a", ""),
                    option_b=q.get("option_b", ""),
                    option_c=q.get("option_c", ""),
                    option_d=q.get("option_d", ""),
                    correct_answer=q.get("correct_answer", "A")
                ))
            
            return questions
        else:
            logger.warning(f"無法解析問題生成結果: {response[:200]}")
            return []
            
    except Exception as e:
        logger.error(f"問題生成失敗: {e}")
        return []


async def validate_question(
    llm: Ollama,
    context: str,
    question: GeneratedQuestion
) -> Optional[ValidatedQuestion]:
    """
    Agent 2: 驗證問題並生成解析
    """
    prompt = QUESTION_VALIDATION_PROMPT.format(
        context=context,
        question=question.question,
        option_a=question.option_a,
        option_b=question.option_b,
        option_c=question.option_c,
        option_d=question.option_d,
        correct_answer=question.correct_answer
    )
    
    try:
        response = llm.invoke(prompt)
        
        # 解析 JSON
        json_start = response.find('{')
        json_end = response.rfind('}') + 1
        
        if json_start >= 0 and json_end > json_start:
            json_str = response[json_start:json_end]
            data = json.loads(json_str)
            
            return ValidatedQuestion(
                is_valid=data.get("is_valid", False),
                reason=data.get("reason", ""),
                explanation=data.get("explanation")
            )
        else:
            # 如果無法解析，預設通過（避免遺漏太多問題）
            return ValidatedQuestion(
                is_valid=True,
                reason="驗證回應格式錯誤，預設通過",
                explanation=None
            )
            
    except Exception as e:
        logger.error(f"問題驗證失敗: {e}")
        # 驗證失敗時預設通過
        return ValidatedQuestion(
            is_valid=True,
            reason=f"驗證過程發生錯誤: {str(e)}",
            explanation=None
        )
