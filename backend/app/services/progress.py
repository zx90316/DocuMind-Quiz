"""
DocuMind Quiz - Progress Tracking Service
問答生成進度追蹤 (SSE)
"""
import asyncio
import json
import logging
from typing import Dict, Any, AsyncGenerator
from datetime import datetime

logger = logging.getLogger(__name__)

# 進度資料儲存（簡單的記憶體存儲）
# 實際生產環境可使用 Redis
_progress_store: Dict[int, Dict[str, Any]] = {}


async def update_progress(
    document_id: int,
    status: str,
    current_chunk: int,
    total_chunks: int,
    questions_generated: int,
    progress: float,
    message: str = None,
    error: str = None
) -> None:
    """
    更新進度資料
    
    Args:
        document_id: 文檔 ID
        status: 狀態 (processing, completed, error)
        current_chunk: 當前處理的切片索引
        total_chunks: 總切片數
        questions_generated: 已生成的問題數
        progress: 進度百分比 (0-100)
        message: 訊息
        error: 錯誤訊息
    """
    _progress_store[document_id] = {
        "document_id": document_id,
        "status": status,
        "current_chunk": current_chunk,
        "total_chunks": total_chunks,
        "questions_generated": questions_generated,
        "progress": round(progress, 2),
        "message": message,
        "error": error,
        "timestamp": datetime.utcnow().isoformat()
    }


def get_progress(document_id: int) -> Dict[str, Any]:
    """
    取得進度資料
    """
    return _progress_store.get(document_id, {
        "document_id": document_id,
        "status": "unknown",
        "current_chunk": 0,
        "total_chunks": 0,
        "questions_generated": 0,
        "progress": 0,
        "message": "尚未開始或無進度資料",
        "error": None
    })


async def get_progress_stream(document_id: int) -> AsyncGenerator[str, None]:
    """
    取得進度的 SSE 串流
    
    返回 Server-Sent Events 格式的資料
    """
    last_status = None
    retry_count = 0
    max_retries = 300  # 最多等待 5 分鐘
    
    while retry_count < max_retries:
        progress = get_progress(document_id)
        current_status = progress.get("status")
        
        # 發送進度更新
        yield f"data: {json.dumps(progress, ensure_ascii=False)}\n\n"
        
        # 如果完成或錯誤，結束串流
        if current_status in ["completed", "error"]:
            # 清理進度資料
            if document_id in _progress_store:
                del _progress_store[document_id]
            break
        
        # 等待一秒後再檢查
        await asyncio.sleep(1)
        retry_count += 1
    
    # 超時
    if retry_count >= max_retries:
        yield f"data: {json.dumps({'status': 'timeout', 'message': '進度追蹤超時'}, ensure_ascii=False)}\n\n"
