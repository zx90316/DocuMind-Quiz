# DocuMind Quiz Backend

PDF 問答生成系統後端服務

## 技術棧

- **框架**: FastAPI
- **資料庫**: SQLite + SQLAlchemy
- **認證**: JWT + Email 驗證
- **LLM**: LangChain + Ollama
- **PDF 解析**: Marker

## 快速開始

```bash
# 建立虛擬環境
python -m venv venv
venv\Scripts\activate  # Windows

# 安裝依賴
pip install -r requirements.txt

# 下載 spaCy 中文模型
python -m spacy download zh_core_web_sm

# 執行資料庫遷移
alembic upgrade head

# 啟動開發伺服器
uvicorn app.main:app --reload --port 8000
```

## 環境變數

複製 `.env.example` 到 `.env` 並填入設定值。

## API 文檔

啟動後訪問：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
