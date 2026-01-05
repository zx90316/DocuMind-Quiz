"""
DocuMind Quiz - Email Service
郵件發送服務（支援模擬模式）
"""
import logging
from typing import Optional
from datetime import datetime

import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """郵件發送服務"""
    
    def __init__(self):
        self.simulation_mode = settings.email_simulation_mode
        self.smtp_host = settings.smtp_host
        self.smtp_port = settings.smtp_port
        self.smtp_user = settings.smtp_user
        self.smtp_password = settings.smtp_password
        self.smtp_from = settings.smtp_from
    
    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """
        發送郵件
        
        Args:
            to_email: 收件人 Email
            subject: 郵件主題
            html_content: HTML 內容
            text_content: 純文字內容（選填）
            
        Returns:
            True 如果發送成功
        """
        if self.simulation_mode:
            return await self._simulate_send(to_email, subject, html_content)
        else:
            return await self._send_smtp(to_email, subject, html_content, text_content)
    
    async def _simulate_send(
        self,
        to_email: str,
        subject: str,
        html_content: str
    ) -> bool:
        """
        模擬發送郵件（輸出到 console）
        """
        logger.info("=" * 60)
        logger.info("📧 [EMAIL SIMULATION MODE]")
        logger.info(f"To: {to_email}")
        logger.info(f"Subject: {subject}")
        logger.info(f"Time: {datetime.now().isoformat()}")
        logger.info("-" * 40)
        logger.info("Content:")
        logger.info(html_content)
        logger.info("=" * 60)
        return True
    
    async def _send_smtp(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """
        透過 SMTP 發送郵件
        """
        try:
            message = MIMEMultipart("alternative")
            message["From"] = self.smtp_from
            message["To"] = to_email
            message["Subject"] = subject
            
            # 純文字版本
            if text_content:
                part1 = MIMEText(text_content, "plain", "utf-8")
                message.attach(part1)
            
            # HTML 版本
            part2 = MIMEText(html_content, "html", "utf-8")
            message.attach(part2)
            
            # 發送
            await aiosmtplib.send(
                message,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.smtp_user,
                password=self.smtp_password,
                start_tls=True
            )
            
            logger.info(f"郵件發送成功: {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"郵件發送失敗: {e}")
            return False
    
    async def send_verification_email(
        self,
        to_email: str,
        verification_token: str
    ) -> bool:
        """
        發送 Email 驗證信
        """
        verification_url = f"{settings.frontend_url}/verify-email?token={verification_token}"
        
        subject = f"[{settings.app_name}] 請驗證您的電子郵件"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
                .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
                .button {{ display: inline-block; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 15px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; color: #888; font-size: 12px; margin-top: 20px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🎓 {settings.app_name}</h1>
                </div>
                <div class="content">
                    <h2>歡迎加入！</h2>
                    <p>感謝您註冊 {settings.app_name}。請點擊下方按鈕驗證您的電子郵件地址：</p>
                    <p style="text-align: center;">
                        <a href="{verification_url}" class="button">驗證電子郵件</a>
                    </p>
                    <p>或複製以下連結到瀏覽器：</p>
                    <p style="word-break: break-all; background: #eee; padding: 10px; border-radius: 5px;">
                        {verification_url}
                    </p>
                    <p>此連結將在 24 小時後失效。</p>
                </div>
                <div class="footer">
                    <p>如果您沒有註冊 {settings.app_name}，請忽略此郵件。</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(to_email, subject, html_content)


# 全域服務實例
email_service = EmailService()
