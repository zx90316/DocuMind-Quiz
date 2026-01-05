/**
 * DocuMind Quiz - Document Upload Page
 */
import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { documentsAPI } from '../services/api';
import './DocumentUpload.css';

function DocumentUpload() {
    const navigate = useNavigate();
    const fileInputRef = useRef(null);
    const [file, setFile] = useState(null);
    const [uploading, setUploading] = useState(false);
    const [progress, setProgress] = useState(0);
    const [error, setError] = useState('');
    const [dragOver, setDragOver] = useState(false);

    const handleDragOver = (e) => {
        e.preventDefault();
        setDragOver(true);
    };

    const handleDragLeave = () => {
        setDragOver(false);
    };

    const handleDrop = (e) => {
        e.preventDefault();
        setDragOver(false);
        const droppedFile = e.dataTransfer.files[0];
        validateAndSetFile(droppedFile);
    };

    const handleFileChange = (e) => {
        const selectedFile = e.target.files[0];
        validateAndSetFile(selectedFile);
    };

    const validateAndSetFile = (file) => {
        setError('');

        if (!file) return;

        if (!file.name.toLowerCase().endsWith('.pdf')) {
            setError('只支援 PDF 檔案');
            return;
        }

        if (file.size > 50 * 1024 * 1024) {
            setError('檔案大小不能超過 50MB');
            return;
        }

        setFile(file);
    };

    const handleUpload = async () => {
        if (!file) return;

        setUploading(true);
        setProgress(0);
        setError('');

        try {
            const response = await documentsAPI.upload(file, (progressEvent) => {
                const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
                setProgress(percent);
            });

            // 上傳成功，跳轉到文檔頁面
            navigate(`/documents/${response.data.id}`);
        } catch (err) {
            setError(err.response?.data?.detail || '上傳失敗，請稍後再試');
            setUploading(false);
        }
    };

    const formatFileSize = (bytes) => {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    };

    return (
        <div className="upload-page">
            <div className="page-header">
                <h1>上傳文檔</h1>
                <p>上傳 PDF 文檔以生成問答</p>
            </div>

            <div className="card">
                <div className="card-body">
                    {error && <div className="alert alert-danger">{error}</div>}

                    {/* Drop Zone */}
                    <div
                        className={`drop-zone ${dragOver ? 'drag-over' : ''} ${file ? 'has-file' : ''}`}
                        onDragOver={handleDragOver}
                        onDragLeave={handleDragLeave}
                        onDrop={handleDrop}
                        onClick={() => fileInputRef.current?.click()}
                    >
                        <input
                            type="file"
                            ref={fileInputRef}
                            onChange={handleFileChange}
                            accept=".pdf"
                            hidden
                        />

                        {file ? (
                            <div className="file-preview">
                                <div className="file-icon">📄</div>
                                <div className="file-info">
                                    <span className="file-name">{file.name}</span>
                                    <span className="file-size">{formatFileSize(file.size)}</span>
                                </div>
                                <button
                                    className="remove-file"
                                    onClick={(e) => {
                                        e.stopPropagation();
                                        setFile(null);
                                    }}
                                >
                                    ✕
                                </button>
                            </div>
                        ) : (
                            <div className="drop-zone-content">
                                <div className="drop-icon">📤</div>
                                <h3>拖放 PDF 檔案到這裡</h3>
                                <p>或點擊選擇檔案</p>
                                <span className="file-hint">支援 PDF，最大 50MB</span>
                            </div>
                        )}
                    </div>

                    {/* Progress */}
                    {uploading && (
                        <div className="upload-progress">
                            <div className="progress">
                                <div className="progress-bar" style={{ width: `${progress}%` }}></div>
                            </div>
                            <span className="progress-text">{progress}%</span>
                        </div>
                    )}

                    {/* Upload Button */}
                    <div className="upload-actions">
                        <button
                            className="btn btn-primary"
                            onClick={handleUpload}
                            disabled={!file || uploading}
                        >
                            {uploading ? '上傳中...' : '開始上傳'}
                        </button>
                    </div>
                </div>
            </div>

            {/* Instructions */}
            <div className="card instructions-card">
                <div className="card-body">
                    <h3>📋 使用說明</h3>
                    <ol>
                        <li>上傳 PDF 文檔</li>
                        <li>系統會自動將 PDF 解析為 Markdown 格式</li>
                        <li>您可以編輯解析結果</li>
                        <li>選擇切片方式對文檔進行分割</li>
                        <li>為每個切片自動生成問答題目</li>
                        <li>建立試卷並進行測驗</li>
                    </ol>
                </div>
            </div>
        </div>
    );
}

export default DocumentUpload;
