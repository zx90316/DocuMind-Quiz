"""
DocuMind Quiz - Documents Router
文檔管理 API 端點
"""
import os
import shutil
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.document import Document, DocumentStatus, ChunkingMethod
from app.schemas.document import (
    DocumentResponse, DocumentListResponse, 
    DocumentUpdate, ChunkRequest, DocumentProgressResponse
)
from app.dependencies import get_current_verified_user
from app.config import settings


router = APIRouter(prefix="/documents", tags=["文檔管理"])


def get_upload_path(user_id: int, filename: str) -> str:
    """取得上傳檔案路徑"""
    user_dir = os.path.join(settings.upload_dir, str(user_id))
    os.makedirs(user_dir, exist_ok=True)
    return os.path.join(user_dir, filename)


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    skip: int = 0,
    limit: int = 20,
    status_filter: Optional[DocumentStatus] = None,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    列出當前用戶的所有文檔
    """
    query = db.query(Document).filter(Document.user_id == current_user.id)
    
    if status_filter:
        query = query.filter(Document.status == status_filter)
    
    total = query.count()
    documents = query.order_by(Document.created_at.desc()).offset(skip).limit(limit).all()
    
    return DocumentListResponse(
        total=total,
        documents=[DocumentResponse.model_validate(doc) for doc in documents]
    )


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    上傳 PDF 文檔
    
    - 最大檔案大小: 50MB
    - 支援格式: PDF
    """
    # 驗證檔案類型
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="只支援 PDF 檔案"
        )
    
    # 檢查檔案大小
    file_size = 0
    content = await file.read()
    file_size = len(content)
    
    max_size = settings.max_pdf_size_mb * 1024 * 1024
    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"檔案大小超過限制 ({settings.max_pdf_size_mb}MB)"
        )
    
    # 儲存檔案
    file_path = get_upload_path(current_user.id, file.filename)
    
    # 如果檔案已存在，添加時間戳
    if os.path.exists(file_path):
        import time
        name, ext = os.path.splitext(file.filename)
        file.filename = f"{name}_{int(time.time())}{ext}"
        file_path = get_upload_path(current_user.id, file.filename)
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    # 建立文檔記錄
    document = Document(
        user_id=current_user.id,
        filename=file.filename,
        original_path=file_path,
        file_size=file_size,
        status=DocumentStatus.UPLOADED
    )
    
    db.add(document)
    db.commit()
    db.refresh(document)
    
    return document


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    取得文檔詳情
    """
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    return document


@router.post("/{document_id}/parse", response_model=DocumentResponse)
async def parse_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    解析 PDF 文檔為 Markdown
    
    - 使用 Marker 進行 PDF 解析
    - 非同步處理，立即返回
    """
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    if document.status not in [DocumentStatus.UPLOADED, DocumentStatus.ERROR]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文檔狀態不正確，當前狀態: {document.status.value}"
        )
    
    # 更新狀態
    document.status = DocumentStatus.PARSING
    db.commit()
    
    # 背景執行解析
    from app.services.pdf_parser import parse_pdf_to_markdown
    background_tasks.add_task(parse_pdf_to_markdown, document_id)
    
    db.refresh(document)
    return document


@router.put("/{document_id}/markdown", response_model=DocumentResponse)
async def update_markdown(
    document_id: int,
    update_data: DocumentUpdate,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    更新文檔的 Markdown 內容
    """
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    document.markdown_content = update_data.markdown_content
    db.commit()
    db.refresh(document)
    
    return document


@router.post("/{document_id}/chunk", response_model=DocumentResponse)
async def chunk_document(
    document_id: int,
    chunk_request: ChunkRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    執行文檔切片
    
    支援三種切片方式：
    - fixed_size: 固定大小切片
    - spacy: spaCy 分句切片
    - semantic: 語義切片 (BGE-M3 + IQR)
    """
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    if not document.markdown_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文檔尚未解析，請先執行 PDF 解析"
        )
    
    # 驗證切片參數
    if chunk_request.method == ChunkingMethod.FIXED_SIZE:
        if not chunk_request.chunk_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="固定大小切片需要指定 chunk_size"
            )
    
    # 更新狀態
    document.status = DocumentStatus.CHUNKING
    document.chunking_method = chunk_request.method
    db.commit()
    
    # 背景執行切片
    from app.services.chunker import chunk_document as do_chunk
    background_tasks.add_task(
        do_chunk,
        document_id,
        chunk_request.method,
        chunk_request.chunk_size,
        chunk_request.overlap,
        chunk_request.similarity_threshold
    )
    
    db.refresh(document)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    刪除文檔
    
    - 同時刪除相關的切片和問答
    - 刪除上傳的檔案
    """
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    # 刪除實體檔案
    if document.original_path and os.path.exists(document.original_path):
        try:
            os.remove(document.original_path)
        except Exception:
            pass  # 忽略檔案刪除錯誤
    
    # 刪除資料庫記錄（級聯刪除切片和問答）
    db.delete(document)
    db.commit()
    
    return None
