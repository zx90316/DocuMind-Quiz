"""
DocuMind Quiz - Document Chunker Service
文檔切片服務，支援三種切片方式
"""
import logging
from typing import List, Optional
from datetime import datetime
import numpy as np

from app.database import SessionLocal
from app.models.document import Document, DocumentStatus, ChunkingMethod
from app.models.chunk import Chunk
from app.utils.embedding import bge_client

logger = logging.getLogger(__name__)


async def chunk_document(
    document_id: int,
    method: ChunkingMethod,
    chunk_size: Optional[int] = None,
    overlap: Optional[int] = None,
    similarity_threshold: Optional[float] = None
) -> None:
    """
    執行文檔切片
    
    Args:
        document_id: 文檔 ID
        method: 切片方法
        chunk_size: 切片大小（固定大小方法使用）
        overlap: 重疊大小（固定大小方法使用）
        similarity_threshold: 相似度閾值（語義切片方法使用）
    """
    db = SessionLocal()
    
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            logger.error(f"文檔不存在: {document_id}")
            return
        
        if not document.markdown_content:
            document.status = DocumentStatus.ERROR
            document.error_message = "文檔內容為空"
            db.commit()
            return
        
        logger.info(f"開始切片文檔: {document.filename}, 方法: {method.value}")
        
        # 刪除舊的切片
        db.query(Chunk).filter(Chunk.document_id == document_id).delete()
        
        # 執行切片
        try:
            if method == ChunkingMethod.FIXED_SIZE:
                chunks = await chunk_fixed_size(
                    document.markdown_content,
                    chunk_size or 500,
                    overlap or 50
                )
            elif method == ChunkingMethod.SPACY:
                chunks = await chunk_spacy(document.markdown_content)
            elif method == ChunkingMethod.SEMANTIC:
                chunks = await chunk_semantic(
                    document.markdown_content,
                    similarity_threshold or 0.5
                )
            else:
                raise ValueError(f"不支援的切片方法: {method}")
            
            # 儲存切片
            for idx, content in enumerate(chunks):
                chunk = Chunk(
                    document_id=document_id,
                    chunk_index=idx,
                    content=content,
                    char_count=len(content),
                    is_processed=False
                )
                db.add(chunk)
            
            document.status = DocumentStatus.CHUNKED
            document.chunk_count = len(chunks)
            document.error_message = None
            
            logger.info(f"文檔切片完成: {document.filename}, 切片數: {len(chunks)}")
            
        except Exception as e:
            document.status = DocumentStatus.ERROR
            document.error_message = f"切片失敗: {str(e)}"
            logger.error(f"切片失敗: {e}", exc_info=True)
        
        db.commit()
        
    except Exception as e:
        logger.error(f"切片過程發生錯誤: {e}", exc_info=True)
    finally:
        db.close()


async def chunk_fixed_size(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50
) -> List[str]:
    """
    固定大小切片
    
    按字元數切割，並保留重疊部分
    """
    chunks = []
    start = 0
    text_length = len(text)
    
    while start < text_length:
        end = start + chunk_size
        
        # 嘗試在句子邊界切割
        if end < text_length:
            # 尋找最近的句子結束符號
            for sep in ['。', '！', '？', '。\n', '\n\n', '. ', '.\n']:
                pos = text.rfind(sep, start, end + 100)
                if pos > start:
                    end = pos + len(sep)
                    break
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        # 移動到下一個位置（考慮重疊）
        start = end - overlap if end < text_length else text_length
    
    return chunks


async def chunk_spacy(text: str) -> List[str]:
    """
    spaCy 分句切片
    
    使用 spaCy 進行智能分句，然後組合成合適大小的切片
    """
    try:
        import spacy
        
        # 載入中文模型
        try:
            nlp = spacy.load("zh_core_web_sm")
        except OSError:
            logger.warning("spaCy 中文模型未安裝，嘗試下載...")
            import subprocess
            subprocess.run(["python", "-m", "spacy", "download", "zh_core_web_sm"])
            nlp = spacy.load("zh_core_web_sm")
        
        # 設定最大長度
        nlp.max_length = len(text) + 1000
        
        # 分句
        doc = nlp(text)
        sentences = [sent.text.strip() for sent in doc.sents if sent.text.strip()]
        
        # 組合成切片（目標大小約 500 字）
        chunks = []
        current_chunk = []
        current_length = 0
        target_size = 500
        
        for sentence in sentences:
            sentence_length = len(sentence)
            
            if current_length + sentence_length > target_size and current_chunk:
                # 儲存當前切片
                chunks.append('\n'.join(current_chunk))
                current_chunk = [sentence]
                current_length = sentence_length
            else:
                current_chunk.append(sentence)
                current_length += sentence_length
        
        # 儲存最後一個切片
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
        
        return chunks
        
    except ImportError:
        logger.warning("spaCy 未安裝，fallback 到固定大小切片")
        return await chunk_fixed_size(text)


async def chunk_semantic(
    text: str,
    similarity_threshold: float = 0.5
) -> List[str]:
    """
    語義切片 (BGE-M3 + IQR 四分位距法)
    
    根據語義相似度判斷切分點
    """
    # 先用 spaCy 分句
    try:
        import spacy
        nlp = spacy.load("zh_core_web_sm")
        nlp.max_length = len(text) + 1000
        doc = nlp(text)
        sentences = [sent.text.strip() for sent in doc.sents if sent.text.strip()]
    except:
        # Fallback: 簡單分句
        sentences = [s.strip() for s in text.replace('。', '。\n').split('\n') if s.strip()]
    
    if len(sentences) < 2:
        return [text]
    
    # 取得句子向量
    embeddings = await bge_client.embed(sentences)
    
    if embeddings is None:
        logger.warning("BGE API 不可用，fallback 到 spaCy 切片")
        return await chunk_spacy(text)
    
    embeddings = np.array(embeddings)
    
    # 計算相鄰句子的相似度
    similarities = []
    for i in range(len(embeddings) - 1):
        # 餘弦相似度
        sim = np.dot(embeddings[i], embeddings[i + 1]) / (
            np.linalg.norm(embeddings[i]) * np.linalg.norm(embeddings[i + 1]) + 1e-8
        )
        similarities.append(sim)
    
    # IQR 四分位距法找出切分點
    similarities = np.array(similarities)
    q1 = np.percentile(similarities, 25)
    q3 = np.percentile(similarities, 75)
    iqr = q3 - q1
    threshold = q1 - 1.5 * iqr  # 低於此值視為切分點
    
    # 也要考慮用戶設定的閾值
    threshold = max(threshold, 1 - similarity_threshold)
    
    # 找出切分點
    split_points = [0]
    for i, sim in enumerate(similarities):
        if sim < threshold:
            split_points.append(i + 1)
    split_points.append(len(sentences))
    
    # 組合切片
    chunks = []
    for i in range(len(split_points) - 1):
        start = split_points[i]
        end = split_points[i + 1]
        chunk_sentences = sentences[start:end]
        if chunk_sentences:
            chunks.append('\n'.join(chunk_sentences))
    
    # 如果切片太少或太多，調整
    if len(chunks) < 2:
        return await chunk_spacy(text)
    
    return chunks
