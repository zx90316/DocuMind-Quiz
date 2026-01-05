"""
DocuMind Quiz - BGE Embedding API Client
與本地 BGE API 服務通訊
"""
import httpx
from typing import List, Optional, Dict, Any
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class BGEClient:
    """BGE API 客戶端"""
    
    def __init__(self, base_url: Optional[str] = None):
        """
        初始化 BGE API 客戶端
        
        Args:
            base_url: API 基礎 URL（預設使用設定檔）
        """
        self.base_url = base_url or settings.bge_api_url
        self.timeout = httpx.Timeout(120.0)  # 2 分鐘超時
    
    async def health_check(self) -> bool:
        """
        檢查 BGE API 健康狀態
        
        Returns:
            True 如果服務正常，否則 False
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(f"{self.base_url}/health")
                if response.status_code == 200:
                    data = response.json()
                    return data.get("healthy", False)
                return False
        except Exception as e:
            logger.error(f"BGE API 健康檢查失敗: {e}")
            return False
    
    async def embed(self, sentences: List[str]) -> Optional[List[List[float]]]:
        """
        取得文本的向量嵌入
        
        Args:
            sentences: 要向量化的文本列表
            
        Returns:
            向量列表，每個向量對應一個文本
        """
        if not sentences:
            return []
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/embed",
                    json={"sentences": sentences}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return data.get("embeddings", [])
                else:
                    logger.error(
                        f"BGE API embed 失敗: {response.status_code} - {response.text}"
                    )
                    return None
                    
        except Exception as e:
            logger.error(f"BGE API embed 請求錯誤: {e}")
            return None
    
    async def semantic_search(
        self,
        query: str,
        references: List[str],
        rerank: bool = False,
        embed: bool = True,
        top_n: Optional[int] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """
        語義搜索
        
        Args:
            query: 查詢文本
            references: 參考文本列表
            rerank: 是否使用重排序
            embed: 是否使用向量評分
            top_n: 返回前 N 個結果
            
        Returns:
            搜索結果列表
        """
        if not query or not references:
            return []
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                payload = {
                    "query": query,
                    "references": references,
                    "rerank": rerank,
                    "embed": embed
                }
                
                if top_n is not None:
                    payload["top_n"] = top_n
                
                response = await client.post(
                    f"{self.base_url}/semantic_search",
                    json=payload
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return data.get("results", [])
                else:
                    logger.error(
                        f"BGE API semantic_search 失敗: {response.status_code} - {response.text}"
                    )
                    return None
                    
        except Exception as e:
            logger.error(f"BGE API semantic_search 請求錯誤: {e}")
            return None


# 全域客戶端實例
bge_client = BGEClient()
