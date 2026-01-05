"""
DocuMind Quiz - PDF Parser Service
使用 Marker 將 PDF 轉換為 Markdown
"""
import os
import logging
from datetime import datetime
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.document import Document, DocumentStatus

logger = logging.getLogger(__name__)


async def parse_pdf_to_markdown(document_id: int) -> None:
    """
    解析 PDF 文檔為 Markdown
    
    Args:
        document_id: 文檔 ID
    """
    db = SessionLocal()
    
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            logger.error(f"文檔不存在: {document_id}")
            return
        
        logger.info(f"開始解析文檔: {document.filename}")
        
        # 檢查檔案是否存在
        if not os.path.exists(document.original_path):
            document.status = DocumentStatus.ERROR
            document.error_message = "檔案不存在"
            db.commit()
            return
        
        try:
            # 嘗試使用 Marker 解析
            from marker.converters.pdf import PdfConverter
            from marker.models import create_model_dict
            
            # 初始化 Marker
            models = create_model_dict()
            converter = PdfConverter(
                artifact_dict=models,
            )
            
            # 執行轉換
            result = converter(document.original_path)
            markdown_content = result.markdown
            
            # 更新文檔
            document.markdown_content = markdown_content
            document.status = DocumentStatus.PARSED
            document.error_message = None
            
            logger.info(f"文檔解析完成: {document.filename}, 字數: {len(markdown_content)}")
            
        except ImportError:
            # Marker 未安裝，使用簡單的文字提取
            logger.warning("Marker 未安裝，使用 PyMuPDF 進行簡單文字提取")
            
            try:
                import fitz  # PyMuPDF
                
                doc = fitz.open(document.original_path)
                text_content = []
                
                for page_num, page in enumerate(doc, start=1):
                    text = page.get_text()
                    if text.strip():
                        text_content.append(f"## 第 {page_num} 頁\n\n{text}")
                
                doc.close()
                
                markdown_content = "\n\n---\n\n".join(text_content)
                
                document.markdown_content = markdown_content
                document.status = DocumentStatus.PARSED
                document.error_message = None
                
                logger.info(f"文檔解析完成 (PyMuPDF): {document.filename}")
                
            except ImportError:
                document.status = DocumentStatus.ERROR
                document.error_message = "PDF 解析工具未安裝 (需要 marker-pdf 或 PyMuPDF)"
                logger.error("PDF 解析工具未安裝")
                
            except Exception as e:
                document.status = DocumentStatus.ERROR
                document.error_message = f"PDF 解析失敗: {str(e)}"
                logger.error(f"PDF 解析失敗: {e}")
        
        except Exception as e:
            document.status = DocumentStatus.ERROR
            document.error_message = f"Marker 解析失敗: {str(e)}"
            logger.error(f"Marker 解析失敗: {e}", exc_info=True)
        
        db.commit()
        
    except Exception as e:
        logger.error(f"解析過程發生錯誤: {e}", exc_info=True)
        try:
            document.status = DocumentStatus.ERROR
            document.error_message = f"解析過程發生錯誤: {str(e)}"
            db.commit()
        except:
            pass
    finally:
        db.close()
