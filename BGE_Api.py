# ⚠️ 重要：在導入任何庫之前先設定 CUDA 裝置
import os
import sys

# 設定 CUDA_VISIBLE_DEVICES 環境變數，只使用裝置 1
os.environ['CUDA_VISIBLE_DEVICES'] = '1'
# 禁用 tokenizers 的平行處理（避免多進程問題）
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

# 步驟 2: 撰寫 FastAPI 應用程式
import nest_asyncio
from fastapi import FastAPI, Response, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
# 從 FlagEmbedding 導入 Reranker 和 嵌入模型
from FlagEmbedding import FlagReranker,BGEM3FlagModel
import numpy as np
import traceback
import gc
import torch
import httpx # 用於壓力測試
import asyncio
from asyncio import Queue, Future
import logging
from contextlib import asynccontextmanager
import threading
from dataclasses import dataclass
import weakref
import psutil  # 新增: 用於系統資源監控

# 步驟 1: 設定日誌記錄
# --------------------
# 設定日誌格式，包括時間戳、日誌級別和訊息
# 這比 print() 更適合生產環境，方便日誌收集和分析
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',  # 優化: 添加 name 字段
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('bge_api.log', encoding='utf-8')  # 新增: 文件日誌
    ]
)
logger = logging.getLogger(__name__)

# 新增: 資源監控配置（性能優化版）
# 主要優化：
# 1. 大幅降低清理頻率 (5->50, 10->100)
# 2. 移除阻塞的 torch.cuda.synchronize() 
# 3. 移除 psutil.cpu_percent(interval=1) 的1秒等待
# 4. 使用異步清理避免阻塞主處理流程
@dataclass
class ResourceConfig:
    max_gpu_memory_usage: float = 0.85  # GPU記憶體使用上限
    max_queue_size: int = 1000
    request_timeout: float = 120.0
    batch_size: int = 5
    cleanup_interval: int = 50  # 清理間隔（批次數）- 降低清理頻率
    resource_check_interval: int = 100  # 資源檢查間隔（批次數）- 降低檢查頻率

config = ResourceConfig()

# 新增: 線程安全的模型容器
class ModelContainer:
    """線程安全的模型容器，避免全域變數競爭問題"""
    def __init__(self):
        self._lock = threading.RLock()
        self._reranker: Optional[FlagReranker] = None
        self._embedding_model: Optional[BGEM3FlagModel] = None
        self._models_loaded = False
        
    @property
    def reranker(self) -> Optional[FlagReranker]:
        with self._lock:
            return self._reranker
    
    @reranker.setter
    def reranker(self, value: Optional[FlagReranker]):
        with self._lock:
            self._reranker = value
    
    @property
    def embedding_model(self) -> Optional[BGEM3FlagModel]:
        with self._lock:
            return self._embedding_model
    
    @embedding_model.setter
    def embedding_model(self, value: Optional[BGEM3FlagModel]):
        with self._lock:
            self._embedding_model = value
    
    @property
    def models_loaded(self) -> bool:
        with self._lock:
            return self._models_loaded and self._reranker is not None and self._embedding_model is not None
    
    def mark_loaded(self):
        with self._lock:
            self._models_loaded = True
    
    def cleanup(self):
        """安全清理模型資源"""
        with self._lock:
            if self._reranker is not None:
                try:
                    del self._reranker
                except Exception as e:
                    logger.warning(f"清理 reranker 時發生警告: {e}")
                self._reranker = None
            
            if self._embedding_model is not None:
                try:
                    del self._embedding_model
                except Exception as e:
                    logger.warning(f"清理 embedding_model 時發生警告: {e}")
                self._embedding_model = None
            
            self._models_loaded = False

# 使用模型容器替代全域變數
model_container = ModelContainer()

# 步驟 2: 定義 Lifespan 事件，取代 on_event("startup")
# ----------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    管理應用程式的生命週期。模型載入和背景任務在此啟動，確保只執行一次。
    """
    logger.info("🚀 應用程式啟動中，開始載入模型...")
    logger.info("環境變數 CUDA_VISIBLE_DEVICES: %s", os.environ.get('CUDA_VISIBLE_DEVICES'))

    # 自動切換到專案根目錄
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
    os.chdir(project_root)
    sys.path.append(project_root)

    # 驗證 CUDA 設定（此時應該只看到一個裝置）
    if torch.cuda.is_available():
        device_count = torch.cuda.device_count()
        logger.info(f"可用的 CUDA 裝置數量: {device_count}")
        for i in range(device_count):
            logger.info(f"CUDA 裝置 {i}: {torch.cuda.get_device_name(i)}")
        torch.cuda.set_device(0)  # 使用第一個（也是唯一的）可見裝置
        logger.info("PyTorch 已設定為使用 CUDA 裝置: %s (%s)", 
                   torch.cuda.current_device(), 
                   torch.cuda.get_device_name(0))

    try:
        # -------------------- 載入 Reranker 模型 --------------------
        logger.info("⏳ 正在載入 BAAI/bge-reranker-v2-m3 Reranker 模型...")
        try:
            reranker_kwargs = {
                'use_fp16': True,
                'cache_dir': './Model_Files',
                'device': 'cuda:0',  # 使用唯一可見的裝置（設定 CUDA_VISIBLE_DEVICES='1' 後，裝置 1 變成裝置 0）
                'devices': None  # 禁用多裝置（如果支援）
            }
            MODEL_RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
            MODEL_RERANKER_PATH = os.path.join("Model_Files", MODEL_RERANKER_NAME.replace("/", "_"))
            
            if not os.path.exists(MODEL_RERANKER_PATH):
                raise FileNotFoundError(f"模型路徑不存在: {MODEL_RERANKER_PATH}")
            
            reranker = FlagReranker(MODEL_RERANKER_PATH, **reranker_kwargs)
            if hasattr(reranker, 'model'):
                reranker.model.eval()
                for param in reranker.model.parameters():
                    param.requires_grad = False
            
            model_container.reranker = reranker
            logger.info("✅ Reranker 模型 BAAI/bge-reranker-v2-m3 載入成功！")
        except Exception as e:
            logger.error(f"❌ Reranker 模型載入失敗: {e}", exc_info=True)
            # 不設為 None，保持異常狀態以便錯誤處理

        # -------------------- 載入 Embedding 模型 --------------------
        logger.info("⏳ 正在載入 BAAI/bge-m3 Embedding 模型...")
        try:
            embedding_kwargs = {
                'use_fp16': True,
                'cache_dir': './Model_Files',
                'device': 'cuda:0',  # 使用唯一可見的裝置（設定 CUDA_VISIBLE_DEVICES='1' 後，裝置 1 變成裝置 0）
                'devices': None  # 禁用多裝置（如果支援）
            }
            MODEL_GENERAL_NAME = "BAAI/bge-m3"
            MODEL_GENERAL_PATH = os.path.join("Model_Files", MODEL_GENERAL_NAME.replace("/", "_"))
            
            if not os.path.exists(MODEL_GENERAL_PATH):
                raise FileNotFoundError(f"模型路徑不存在: {MODEL_GENERAL_PATH}")
            
            embedding_model = BGEM3FlagModel(MODEL_GENERAL_PATH, **embedding_kwargs)
            if hasattr(embedding_model, 'model'):
                embedding_model.model.eval()
                for param in embedding_model.model.parameters():
                    param.requires_grad = False
            
            model_container.embedding_model = embedding_model
            logger.info("✅ Embedding 模型 BAAI/bge-m3 載入成功！")
        except Exception as e:
            logger.error(f"❌ Embedding 模型載入失敗: {e}", exc_info=True)
            # 不設為 None，保持異常狀態以便錯誤處理
        
        # 標記模型載入完成
        if model_container.reranker is not None and model_container.embedding_model is not None:
            model_container.mark_loaded()
        
        # 啟動背景 GPU 工作者
        worker_task = asyncio.create_task(gpu_processor_worker())
        
        yield
        
    except Exception as e:
        logger.error(f"啟動過程中發生錯誤: {e}", exc_info=True)
        raise
    finally:
        # 清理資源 (應用程式關閉時執行)
        logger.info("Shutting down... Releasing resources.")
        
        # 取消背景任務
        try:
            worker_task.cancel()
            await worker_task
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.warning(f"取消背景任務時發生警告: {e}")
        
        # 清理模型資源
        model_container.cleanup()
        
        # 清理系統資源（移除同步操作以加快關閉速度）
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            # 移除 torch.cuda.synchronize() 以加快應用程式關閉速度

nest_asyncio.apply()

# PyTorch 優化設定
if torch.cuda.is_available():
    # 啟用 cuDNN 自動調優
    torch.backends.cudnn.benchmark = True
    torch.backends.cudnn.enabled = True
    # 設定記憶體分配策略
    os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'max_split_size_mb:128'
    logger.info("🔧 啟用 CUDA 優化設定")
    
    # 設定 CUDA_VISIBLE_DEVICES 環境變數，指定使用裝置 1
    os.environ['CUDA_VISIBLE_DEVICES'] = '1'
    logger.info("環境變數 CUDA_VISIBLE_DEVICES 已設定為: %s", os.environ.get('CUDA_VISIBLE_DEVICES'))

    # 明確設定 PyTorch 使用的 CUDA 裝置為裝置 0 (此時對應系統中的裝置 1)
    torch.cuda.set_device(0)
    logger.info("PyTorch 已設定為使用 CUDA 裝置: %s", torch.cuda.current_device())


# 建立 FastAPI 應用程式實例，並傳入 lifespan
app = FastAPI(
    title="BGE M3 Reranker & Embedding API (Cloudflare)",
    description="使用 BAAI/bge-reranker-v2-m3 和 BAAI/bge-m3 部署的 Reranker 與 Embedding API。",
    version="2.1.0",  # 更新版本號
    lifespan=lifespan,
)

# 步驟 4: 定義請求的資料結構 (Pydantic Models)
# -------------------- Reranker 請求模型 --------------------
class RerankRequest(BaseModel):
    pairs: List[List[str]] = Field(
        ...,
        example=[
            ['what is panda?', 'hi'],
            ['what is panda?', 'The giant panda (Ailuropoda melanoleuca) is a bear species endemic to China.']
        ],
        description="需要計算分數的文本對列表，格式為 [query, document]"
    )
    normalize: bool = Field(
        default=True,
        description="是否對分數進行正規化"
    )

# -------------------- Embedding 請求模型 (新增) --------------------
class EmbeddingRequest(BaseModel):
    sentences: List[str] = Field(
        ...,
        example=['你好', '世界', 'Hello', 'World'],
        description="需要進行向量化的文本列表"
    )

# -------------------- 壓力測試請求模型 (新增) --------------------
class StressTestRequest(BaseModel):
    target_endpoint: str = Field(
        default="embed", 
        description="要進行壓力測試的端點 ('embed' 或 'rerank')"
    )
    num_requests: int = Field(
        default=100, 
        ge=1, 
        le=500,
        description="要並行發送的請求數量"
    )
    items_per_request: int = Field(
        default=10, 
        ge=1,
        le=200,
        description="每個請求中包含的句子/文本對數量"
    )

# -------------------- 語義搜索請求模型 (新增) --------------------
class SemanticSearchRequest(BaseModel):
    query: str = Field(
        ...,
        example="什麼是熊貓?",
        description="要搜索的問題或查詢文本"
    )
    references: List[str] = Field(
        ...,
        example=["你好", "大熊貓是中國特有的熊科動物", "今天天氣很好"],
        description="參考文本列表"
    )
    rerank: bool = Field(
        default=False,
        description="是否使用重排序模型進行二次排序"
    )
    embed: bool = Field(
        default=True,
        description="是否使用向量模型進行評分"
    )
    top_n: Optional[int] = Field(
        default=None,
        ge=1,
        description="僅返回前 N 個最相似的結果（可選，不指定則返回所有結果）"
    )

# 步驟 5: 核心架構重構 - 從線程鎖到異步請求隊列
# -------------------- GPU 資源管理與請求隊列 --------------------

# 建立一個有最大長度限制的異步隊列，防止記憶體耗盡
request_queue: Queue = Queue(maxsize=config.max_queue_size)

# 新增: 系統資源監控（優化版）
def check_system_resources() -> Dict[str, Any]:
    """檢查系統資源使用情況（優化：移除阻塞操作）"""
    try:
        # CPU 使用率（不等待，使用快照）
        cpu_percent = psutil.cpu_percent(interval=None)  # 改為不等待的版本
        memory = psutil.virtual_memory()
        
        # GPU 記憶體使用情況
        gpu_info = {}
        if torch.cuda.is_available():
            device = torch.cuda.current_device()
            memory_allocated = torch.cuda.memory_allocated(device) / (1024**3)
            memory_reserved = torch.cuda.memory_reserved(device) / (1024**3)
            memory_total = torch.cuda.get_device_properties(device).total_memory / (1024**3)
            gpu_memory_usage = memory_reserved / memory_total
            
            gpu_info = {
                "memory_allocated_gb": round(memory_allocated, 2),
                "memory_reserved_gb": round(memory_reserved, 2),
                "memory_total_gb": round(memory_total, 2),
                "memory_usage_percent": round(gpu_memory_usage * 100, 2)
            }
        
        return {
            "cpu_percent": cpu_percent,
            "memory_percent": memory.percent,
            "memory_available_gb": round(memory.available / (1024**3), 2),
            "gpu_info": gpu_info
        }
    except Exception as e:
        logger.warning(f"資源監控檢查失敗: {e}")
        return {}

async def gpu_processor_worker():
    """
    在背景運行的獨立工作者，加強錯誤處理和資源監控。
    """
    logger.info("🚀 GPU 處理器背景工作已啟動。")
    batch_count = 0
    consecutive_errors = 0
    max_consecutive_errors = 5
    
    while True:
        try:
            # 檢查系統資源（降低頻率避免性能影響）
            if batch_count % config.resource_check_interval == 0 and batch_count > 0:  # 每100個批次檢查一次
                resources = check_system_resources()
                if resources and "gpu_info" in resources:
                    gpu_usage = resources["gpu_info"].get("memory_usage_percent", 0)
                    if gpu_usage > config.max_gpu_memory_usage * 100:
                        logger.warning(f"GPU 記憶體使用率過高: {gpu_usage:.1f}%")
                        # 使用非同步清理避免阻塞
                        asyncio.create_task(async_cleanup_gpu_memory())
            
            # 從隊列中等待並獲取下一個任務
            target_model, data, future = await request_queue.get()
            
            # 檢查 future 是否已經被取消
            if future.cancelled():
                request_queue.task_done()
                continue
            
            try:
                # 使用 torch.no_grad() 優化推理性能
                with torch.no_grad():
                    if target_model == 'reranker':
                        if model_container.reranker is None:
                            raise RuntimeError("Reranker 模型未載入")
                        
                        def rerank_blocking_call():
                            try:
                                # 複製需要的數據以避免作用域問題
                                pairs = data['pairs']
                                normalize = data['normalize']
                                result = model_container.reranker.compute_score(
                                    pairs,
                                    batch_size=config.batch_size, 
                                    normalize=normalize
                                )
                                return result
                            except Exception as e:
                                logger.error(f"Reranker 計算錯誤: {e}")
                                raise
                        
                        result = await asyncio.to_thread(rerank_blocking_call)
                        if not future.cancelled():
                            future.set_result(result)
                    
                    elif target_model == 'embedding':
                        if model_container.embedding_model is None:
                            raise RuntimeError("Embedding 模型未載入")
                        
                        def embed_blocking_call():
                            try:
                                # 複製需要的數據以避免作用域問題
                                sentences = data['sentences']
                                embeddings = process_embeddings_in_batches(sentences)
                                result = embeddings.tolist()
                                # 立即清理中間變數
                                del embeddings
                                return result
                            except Exception as e:
                                logger.error(f"Embedding 計算錯誤: {e}")
                                raise
                        
                        result = await asyncio.to_thread(embed_blocking_call)
                        if not future.cancelled():
                            future.set_result(result)
                    
                    elif target_model == 'semantic_search':
                        def semantic_search_blocking_call():
                            try:
                                # 複製需要的數據以避免作用域問題
                                query = data['query']
                                references = data['references']
                                rerank = data.get('rerank', False)
                                embed = data.get('embed', True)
                                top_n = data.get('top_n', None)

                                # 檢查所需模型是否載入
                                if embed and model_container.embedding_model is None:
                                    raise RuntimeError("Embedding 模型未載入，無法進行向量評分")

                                if rerank and model_container.reranker is None:
                                    raise RuntimeError("Reranker 模型未載入，無法進行重排序")

                                result = process_semantic_search(query, references, rerank, embed, top_n)
                                return result
                            except Exception as e:
                                logger.error(f"語義搜索計算錯誤: {e}")
                                raise
                        
                        result = await asyncio.to_thread(semantic_search_blocking_call)
                        if not future.cancelled():
                            future.set_result(result)
                    
                    else:
                        error = ValueError(f"未知的模型目標: {target_model}")
                        if not future.cancelled():
                            future.set_exception(error)
                
                # 每次處理完一個重量級任務後，進行一次輕量級清理（降低頻率）
                batch_count += 1
                if batch_count % config.cleanup_interval == 0:
                    # 使用非同步清理避免阻塞主處理流程
                    asyncio.create_task(async_efficient_cleanup_gpu_memory())
                
                # 重置錯誤計數
                consecutive_errors = 0
                
            except Exception as e:
                consecutive_errors += 1
                logger.error(f"處理請求時發生錯誤 (連續錯誤: {consecutive_errors}): {e}", exc_info=True)
                
                if not future.cancelled():
                    future.set_exception(e)
                
                # 如果連續錯誤過多，強制清理並休息
                if consecutive_errors >= max_consecutive_errors:
                    logger.warning(f"連續錯誤過多 ({consecutive_errors})，執行強制清理")
                    # 使用異步清理避免阻塞
                    asyncio.create_task(async_cleanup_gpu_memory())
                    await asyncio.sleep(1)  # 短暫休息
                    consecutive_errors = 0

        except asyncio.CancelledError:
            logger.info("GPU 工作者收到取消信號，正在退出")
            break
        except Exception as e:
            logger.error(f"❌ GPU 工作者發生嚴重錯誤: {e}", exc_info=True)
            # 等待一段時間再繼續，避免錯誤循環
            await asyncio.sleep(5)
        finally:
            # 確保 task_done() 總是被調用
            try:
                request_queue.task_done()
            except ValueError:
                # 隊列可能已經空了
                pass

# -------------------- 記憶體清理函數（優化版） --------------------
def cleanup_gpu_memory():
    """優化的 GPU 記憶體清理函數（移除同步操作）"""
    try:
        if torch.cuda.is_available():
            # 更全面的記憶體清理（移除 synchronize 以避免阻塞）
            gc.collect()
            torch.cuda.empty_cache()
            # 移除 torch.cuda.synchronize() 以減少延遲
            # 可選：強制清理所有快取的分配器
            if hasattr(torch.cuda, 'reset_peak_memory_stats'):
                try:
                    torch.cuda.reset_peak_memory_stats()
                except Exception:
                    pass
            logger.debug("執行完整 GPU 記憶體清理")
    except Exception as e:
        logger.warning(f"GPU 記憶體清理時發生警告: {e}")

def efficient_cleanup_gpu_memory():
    """輕量級 GPU 記憶體清理，減少性能影響"""
    try:
        if torch.cuda.is_available():
            gc.collect()
            torch.cuda.empty_cache()
    except Exception as e:
        logger.warning(f"輕量級 GPU 記憶體清理時發生警告: {e}")

# 新增：異步記憶體清理函數
async def async_cleanup_gpu_memory():
    """異步版本的完整 GPU 記憶體清理"""
    await asyncio.to_thread(cleanup_gpu_memory)

async def async_efficient_cleanup_gpu_memory():
    """異步版本的輕量級 GPU 記憶體清理"""
    await asyncio.to_thread(efficient_cleanup_gpu_memory)

def process_embeddings_in_batches(sentences, batch_size=None):
    """批次處理嵌入向量，優化記憶體使用"""
    if batch_size is None:
        batch_size = config.batch_size
    
    if not sentences:
        return np.array([])
    
    all_embeddings = []
    total_batches = (len(sentences) + batch_size - 1) // batch_size
    
    try:
        for i in range(0, len(sentences), batch_size):
            batch = sentences[i:i + batch_size]
            
            # 檢查批次是否為空
            if not batch:
                continue
            
            # 使用 torch.no_grad() 進一步優化記憶體
            with torch.no_grad():
                try:
                    batch_embeddings = model_container.embedding_model.encode(
                        batch, 
                        return_dense=True, 
                        return_sparse=False, 
                        return_colbert_vecs=False,
                        batch_size=len(batch)  # 內部批次大小
                    )['dense_vecs']
                    
                    all_embeddings.append(batch_embeddings)
                    
                except Exception as e:
                    logger.error(f"批次 {i//batch_size + 1}/{total_batches} 處理失敗: {e}")
                    raise
            
            # 輕量級記憶體清理（降低頻率，每隔更多批次）
            if (i // batch_size) % (config.cleanup_interval * 2) == (config.cleanup_interval * 2 - 1):
                efficient_cleanup_gpu_memory()
        
        # 合併所有批次結果
        if all_embeddings:
            result = np.vstack(all_embeddings)
            # 清理中間變數
            del all_embeddings
            return result
        else:
            return np.array([])
            
    except Exception as e:
        logger.error(f"批次處理嵌入向量時發生錯誤: {e}")
        # 清理已分配的記憶體
        del all_embeddings
        efficient_cleanup_gpu_memory()
        raise

def compute_cosine_similarity(query_embedding, reference_embeddings):
    """
    計算查詢向量與參考向量之間的餘弦相似度
    
    Args:
        query_embedding: 查詢的向量 (1D array)
        reference_embeddings: 參考文本的向量矩陣 (2D array, 每行是一個向量)
    
    Returns:
        相似度分數列表 (1D array)
    """
    try:
        # 正規化向量
        query_norm = query_embedding / (np.linalg.norm(query_embedding) + 1e-8)
        reference_norms = reference_embeddings / (np.linalg.norm(reference_embeddings, axis=1, keepdims=True) + 1e-8)
        
        # 計算餘弦相似度（點積）
        similarities = np.dot(reference_norms, query_norm)
        
        return similarities
    except Exception as e:
        logger.error(f"計算餘弦相似度時發生錯誤: {e}")
        raise

def process_semantic_search(query, references, rerank=False, embed=True, top_n=None):
    """
    處理語義搜索請求

    Args:
        query: 查詢文本
        references: 參考文本列表
        rerank: 是否使用重排序模型進行二次排序
        embed: 是否使用向量模型進行評分
        top_n: 僅返回前 N 個最相似的結果（可選）

    Returns:
        包含相似度和參考文本的結果列表
    """
    try:
        # 創建結果列表（包含索引和參考文本）
        results = []
        for idx, reference in enumerate(references):
            result_item = {
                "index": idx,
                "reference": reference
            }
            results.append(result_item)

        if embed and model_container.embedding_model is not None:
            # 1. 對查詢和參考文本進行 embedding
            all_texts = [query] + references
            embeddings = process_embeddings_in_batches(all_texts)

            # 分離查詢和參考的 embeddings
            query_embedding = embeddings[0]
            reference_embeddings = embeddings[1:]

            # 2. 計算相似度
            similarities = compute_cosine_similarity(query_embedding, reference_embeddings)

            # 將 embed 分數添加到結果中
            if isinstance(similarities, (list, np.ndarray)):
                for i, score in enumerate(similarities):
                    results[i]["embed_score"] = float(score)
            else:
                # 如果只有一個結果，rerank_scores 可能是單一值
                results[0]["embed_score"] = float(similarities)

            # 4. 按相似度降序排序
            results.sort(key=lambda x: x["embed_score"], reverse=True)
            # 清理記憶體
            del embeddings, query_embedding, reference_embeddings, similarities

        # 5. 如果啟用重排序，使用 reranker 模型進行二次排序
        if rerank and model_container.reranker is not None:
            # 構建文本對列表 [[query, reference], ...]
            pairs = [[query, item["reference"]] for item in results]

            # 使用 reranker 計算分數
            rerank_scores = model_container.reranker.compute_score(
                pairs,
                batch_size=config.batch_size,
                normalize=True
            )

            # 將 rerank 分數添加到結果中
            if isinstance(rerank_scores, (list, np.ndarray)):
                for i, score in enumerate(rerank_scores):
                    results[i]["rerank_score"] = float(score)
            else:
                # 如果只有一個結果，rerank_scores 可能是單一值
                results[0]["rerank_score"] = float(rerank_scores)

            # 按 rerank_score 重新排序
            results.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)

            # 清理記憶體
            del pairs
            del rerank_scores

        # 6. 如果指定了 top_n，則僅返回前 N 個結果
        if top_n is not None and top_n > 0:
            results = results[:top_n]

        return results

    except Exception as e:
        logger.error(f"處理語義搜索時發生錯誤: {e}")
        raise

# 步驟 6: 定義 API 端點 (已重構為異步)
# -------------------- 根目錄與健康檢查 --------------------
@app.get("/", summary="API 根目錄")
def read_root():
    return {
        "message": "歡迎使用 BGE M3 整合 API！",
        "version": "2.2.0",
        "endpoints": {
            "/rerank": "POST 計算文本對的相關性分數 (異步)",
            "/embed": "POST 生成文本的向量嵌入 (異步)",
            "/semantic_search": "POST 語義搜索：找出最相似的參考文本 (異步)",
            "/health": "GET 健康檢查端點",
            "/stress_test": "POST 對 API 進行壓力測試"
        }
    }

@app.get("/health", summary="健康檢查端點")
def health_check():
    """僅檢查 BGE API 服務和 GPU 的健康狀態"""
    import time
    
    health_status = {
        "healthy": True,
        "timestamp": time.time(),
        "service": "BGE M3 API",
        "version": "2.2.0",
        "gpu_info": {},
        "queue_status": {
            "current_size": request_queue.qsize(),
            "max_size": request_queue.maxsize
        },
        "models": {
            "reranker_loaded": model_container.reranker is not None,
            "embedding_loaded": model_container.embedding_model is not None,
            "all_models_ready": model_container.models_loaded
        }
    }
    
    # 檢查模型狀態
    if not model_container.models_loaded:
        health_status["healthy"] = False
        health_status["error"] = "模型未完全載入"
    
    # 檢查 GPU 狀態（避免阻塞）
    try:
        # 只在必要時檢查系統資源，避免健康檢查變慢
        if torch.cuda.is_available():
            device_count = torch.cuda.device_count()
            current_device = torch.cuda.current_device()
            gpu_memory = torch.cuda.get_device_properties(current_device)
            memory_allocated = torch.cuda.memory_allocated(current_device) / (1024**3)
            memory_reserved = torch.cuda.memory_reserved(current_device) / (1024**3)
            memory_total = gpu_memory.total_memory / (1024**3)
            
            health_status["gpu_info"] = {
                "available": True,
                "device_count": device_count,
                "current_device": current_device,
                "device_name": gpu_memory.name,
                "memory_allocated_gb": round(memory_allocated, 2),
                "memory_reserved_gb": round(memory_reserved, 2),
                "memory_total_gb": round(memory_total, 2),
                "memory_free_gb": round(memory_total - memory_reserved, 2),
                "memory_usage_percent": round((memory_reserved / memory_total) * 100, 2)
            }
            
            # 檢查 GPU 記憶體使用是否過高
            if (memory_reserved / memory_total) > config.max_gpu_memory_usage:
                health_status["warnings"] = health_status.get("warnings", [])
                health_status["warnings"].append("GPU 記憶體使用率過高")
        else:
            health_status["gpu_info"] = {
                "available": False,
                "device": "CPU"
            }

    except Exception as e:
        health_status["healthy"] = False
        health_status["gpu_info"] = {
            "error": f"GPU 狀態檢查失敗: {str(e)}"
        }

    # 根據健康狀態返回適當的 HTTP 狀態碼
    status_code = 200 if health_status["healthy"] else 503
    return JSONResponse(content=health_status, status_code=status_code)

# -------------------- Reranker 與 Embedding 異步端點 --------------------
async def process_request(model_name: str, data: Dict[str, Any], timeout: float = None):
    """通用請求處理函數，將任務放入隊列並等待結果。"""
    if timeout is None:
        timeout = config.request_timeout
    
    # 檢查模型是否載入
    if not model_container.models_loaded:
        raise HTTPException(
            status_code=503, 
            detail="模型尚未完全載入，請稍後再試"
        )
    
    if request_queue.full():
        raise HTTPException(
            status_code=503, 
            detail="伺服器忙碌，請求隊列已滿，請稍後再試"
        )
    
    loop = asyncio.get_running_loop()
    future: Future = loop.create_future()
    
    try:
        await request_queue.put((model_name, data, future))
        
        # 等待背景工作者完成處理並返回結果，帶有超時控制
        result = await asyncio.wait_for(future, timeout=timeout)
        return result
    except asyncio.TimeoutError:
        # 取消 future 以避免內存洩漏
        if not future.done():
            future.cancel()
        raise HTTPException(status_code=504, detail="處理請求超時")
    except Exception as e:
        # 取消 future 以避免內存洩漏
        if not future.done():
            future.cancel()
        logger.error("處理請求時發生內部錯誤", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"處理請求時發生內部錯誤: {str(e)}"
        )

@app.post("/rerank", summary="計算文本對的相關性分數")
async def compute_rerank_scores(request: RerankRequest):
    try:
        # 輸入驗證
        if not request.pairs:
            raise HTTPException(status_code=400, detail="文本對列表不能為空")
        
        for i, pair in enumerate(request.pairs):
            if len(pair) != 2:
                raise HTTPException(
                    status_code=400, 
                    detail=f"第 {i+1} 個文本對格式錯誤，應包含兩個元素"
                )
        
        result = await process_request('reranker', request.model_dump())
        return {"scores": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Rerank 端點錯誤: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Rerank 處理失敗")

@app.post("/embed", summary="生成文本的向量嵌入 (Embedding)")
async def create_embeddings(request: EmbeddingRequest):
    try:
        # 輸入驗證
        if not request.sentences:
            raise HTTPException(status_code=400, detail="句子列表不能為空")

        result = await process_request('embedding', request.model_dump())
        return {"embeddings": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Embedding 端點錯誤: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Embedding 處理失敗")

# -------------------- 語義搜索端點 (新增) --------------------
@app.post("/semantic_search", summary="語義搜索：找出最相似的參考文本")
async def semantic_search(request: SemanticSearchRequest):
    """
    使用向量模型找出與查詢問題最相似的參考文本

    - **query**: 要搜索的問題或查詢文本
    - **references**: 參考文本列表
    - **rerank**: 是否使用重排序模型進行二次排序（預設 False）
    - **embed**: 是否使用向量模型進行評分 (預設 True)
    - **top_n**: 僅返回前 N 個最相似的結果（可選，不指定則返回所有結果）

    返回：
    - **results**: 包含相似度、索引和參考文本的結果列表（按相似度或重排序分數降序排列）
      - 當 embed=True 時：包含 embed_score（餘弦相似度）
      - 當 rerank=True 時：包含 rerank_score（重排序分數），並按 rerank_score 排序
      - 可同時包含 embed_score 和 rerank_score
      - 如果指定了 top_n，則僅包含前 N 個結果
    - **total_matches**: 結果總數
    - **query**: 輸入的查詢文本
    - **rerank_enabled**: 是否啟用了重排序
    - **embed_enabled**: 是否啟用了向量評分
    """
    try:
        # 輸入驗證
        if not request.query or not request.query.strip():
            raise HTTPException(status_code=400, detail="查詢文本不能為空")
        
        if not request.references:
            raise HTTPException(status_code=400, detail="參考文本列表不能為空")
        
        if len(request.references) == 0:
            raise HTTPException(status_code=400, detail="參考文本列表必須至少包含一個元素")
        
        # 檢查所需模型是否載入
        if request.embed and model_container.embedding_model is None:
            raise HTTPException(
                status_code=503, 
                detail="Embedding 模型未載入，無法使用向量評分功能"
            )
        
        if request.rerank and model_container.reranker is None:
            raise HTTPException(
                status_code=503, 
                detail="Reranker 模型未載入，無法使用重排序功能"
            )
        
        # 至少需要啟用一種評分方式
        if not request.embed and not request.rerank:
            raise HTTPException(
                status_code=400, 
                detail="必須至少啟用一種評分方式（embed 或 rerank）"
            )
        
        # 處理請求
        result = await process_request('semantic_search', request.model_dump())
        
        return {
            "query": request.query,
            "results": result,
            "total_matches": len(result),
            "embed_enabled": request.embed,
            "rerank_enabled": request.rerank
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"語義搜索端點錯誤: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="語義搜索處理失敗")

# -------------------- 壓力測試端點 (新增) --------------------
@app.post("/stress_test", summary="對 API 進行壓力測試")
async def stress_test(request: StressTestRequest):
    """
    模擬大量並行請求，以測試系統在壓力下的穩定性。
    需要安裝 `httpx` 才能使用此功能。
    """
    if request.target_endpoint not in ["embed", "rerank"]:
        raise HTTPException(
            status_code=400,
            detail="目標端點必須是 'embed' 或 'rerank'"
        )

    # API 服務運行在本地的 80 Port
    base_url = "http://127.0.0.1:80"
    
    async def send_request(session, url, payload):
        """異步發送單個請求並返回結果"""
        try:
            # 設定較長的超時時間以應對高負載下的延遲
            response = await session.post(url, json=payload, timeout=180.0)
            # 檢查 HTTP 狀態碼，如果不是 2xx，則引發異常
            response.raise_for_status()
            return "success", response.json()
        except httpx.ReadTimeout:
            return "failure", "請求超時 (Timeout)"
        except httpx.HTTPStatusError as e:
            return "failure", f"HTTP 錯誤: {e.response.status_code}, 回應: {e.response.text}"
        except Exception as e:
            return "failure", f"請求失敗: {str(e)}"

    try:
        async with httpx.AsyncClient() as client:
            tasks = []
            if request.target_endpoint == "embed":
                url = f"{base_url}/embed"
                # 建立測試用的句子
                sentences = [f"This is a test sentence number {i}" for i in range(request.items_per_request)]
                payload = {"sentences": sentences}
            else:  # 'rerank'
                url = f"{base_url}/rerank"
                # 建立測試用的文本對
                pairs = [[f"query {i}", f"document {i}"] for i in range(request.items_per_request)]
                payload = {"pairs": pairs, "normalize": True}

            # 建立所有並行任務
            for _ in range(request.num_requests):
                tasks.append(send_request(client, url, payload))
            
            # 執行所有任務並等待結果
            results = await asyncio.gather(*tasks)

        # 統計結果
        success_count = sum(1 for status, _ in results if status == "success")
        failure_count = len(results) - success_count
        
        # 收集失敗的詳細資訊 (最多顯示前 10 筆)
        failure_details = [res for status, res in results if status == "failure"]

        return {
            "message": f"壓力測試完成。向 /{request.target_endpoint} 發送了 {request.num_requests} 個並行請求。",
            "summary": {
                "total_requests": request.num_requests,
                "items_per_request": request.items_per_request,
                "successful_requests": success_count,
                "failed_requests": failure_count,
                "success_rate": round((success_count / request.num_requests) * 100, 2)
            },
            "failure_details": failure_details[:10]
        }
    except Exception as e:
        logger.error(f"壓力測試錯誤: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="壓力測試執行失敗")

# 步驟 7: 啟動 Uvicorn 伺服器
import uvicorn

if __name__ == "__main__":
    logger.info("🚀 正在啟動 FastAPI 應用程式...")
    uvicorn.run(
        app,  # 直接傳入 app 物件
        host="0.0.0.0", 
        port=80,
        workers=1,
        loop="asyncio",
        http="httptools",
        reload=False, # 生產環境建議設為 False
        # reload_dirs=["app"] # 開發時可選
    )
