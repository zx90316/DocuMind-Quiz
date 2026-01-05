"""
DocuMind Quiz - Chunks Router
切片管理 API 端點
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.chunk import Chunk
from app.schemas.chunk import ChunkResponse, ChunkUpdate, ChunkListResponse
from app.dependencies import get_current_verified_user


router = APIRouter(prefix="/chunks", tags=["切片管理"])


@router.get("/document/{document_id}", response_model=ChunkListResponse)
async def list_chunks(
    document_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    列出文檔的所有切片
    """
    # 驗證文檔所有權
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文檔不存在"
        )
    
    chunks = db.query(Chunk).filter(
        Chunk.document_id == document_id
    ).order_by(Chunk.chunk_index).all()
    
    return ChunkListResponse(
        total=len(chunks),
        chunks=[ChunkResponse.model_validate(chunk) for chunk in chunks]
    )


@router.get("/{chunk_id}", response_model=ChunkResponse)
async def get_chunk(
    chunk_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    取得切片詳情
    """
    chunk = db.query(Chunk).join(Document).filter(
        Chunk.id == chunk_id,
        Document.user_id == current_user.id
    ).first()
    
    if not chunk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="切片不存在"
        )
    
    return chunk


@router.put("/{chunk_id}", response_model=ChunkResponse)
async def update_chunk(
    chunk_id: int,
    update_data: ChunkUpdate,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    更新切片內容
    """
    chunk = db.query(Chunk).join(Document).filter(
        Chunk.id == chunk_id,
        Document.user_id == current_user.id
    ).first()
    
    if not chunk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="切片不存在"
        )
    
    chunk.content = update_data.content
    chunk.char_count = len(update_data.content)
    db.commit()
    db.refresh(chunk)
    
    return chunk


@router.delete("/{chunk_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chunk(
    chunk_id: int,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """
    刪除切片
    
    - 同時刪除相關的問答
    - 更新文檔的切片計數
    """
    chunk = db.query(Chunk).join(Document).filter(
        Chunk.id == chunk_id,
        Document.user_id == current_user.id
    ).first()
    
    if not chunk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="切片不存在"
        )
    
    document = chunk.document
    
    # 刪除切片
    db.delete(chunk)
    
    # 更新文檔統計
    document.chunk_count = db.query(Chunk).filter(
        Chunk.document_id == document.id
    ).count() - 1  # 減去即將刪除的
    
    db.commit()
    
    return None
