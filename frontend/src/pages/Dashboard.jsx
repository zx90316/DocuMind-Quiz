/**
 * DocuMind Quiz - Dashboard Page
 */
import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { documentsAPI } from '../services/api';
import './Dashboard.css';

function Dashboard() {
    const [documents, setDocuments] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        loadDocuments();
    }, []);

    const loadDocuments = async () => {
        try {
            const response = await documentsAPI.list({ limit: 10 });
            setDocuments(response.data.documents);
        } catch (err) {
            setError('載入文檔失敗');
        } finally {
            setLoading(false);
        }
    };

    const getStatusBadge = (status) => {
        const statusMap = {
            uploaded: { text: '已上傳', class: 'badge-primary' },
            parsing: { text: '解析中', class: 'badge-warning' },
            parsed: { text: '已解析', class: 'badge-success' },
            chunking: { text: '切片中', class: 'badge-warning' },
            chunked: { text: '已切片', class: 'badge-success' },
            generating: { text: '生成中', class: 'badge-warning' },
            completed: { text: '已完成', class: 'badge-success' },
            error: { text: '錯誤', class: 'badge-danger' },
        };
        const info = statusMap[status] || { text: status, class: 'badge-primary' };
        return <span className={`badge ${info.class}`}>{info.text}</span>;
    };

    const formatDate = (dateString) => {
        return new Date(dateString).toLocaleDateString('zh-TW', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        });
    };

    const formatFileSize = (bytes) => {
        if (!bytes) return '-';
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    };

    return (
        <div className="dashboard">
            <div className="page-header">
                <div>
                    <h1>儀表板</h1>
                    <p>管理您的文檔和問答</p>
                </div>
                <Link to="/upload" className="btn btn-primary">
                    📤 上傳文檔
                </Link>
            </div>

            {/* 統計卡片 */}
            <div className="stats-grid">
                <div className="stat-card">
                    <div className="stat-icon">📄</div>
                    <div className="stat-info">
                        <span className="stat-value">{documents.length}</span>
                        <span className="stat-label">文檔數</span>
                    </div>
                </div>
                <div className="stat-card">
                    <div className="stat-icon">🧩</div>
                    <div className="stat-info">
                        <span className="stat-value">
                            {documents.reduce((sum, d) => sum + (d.chunk_count || 0), 0)}
                        </span>
                        <span className="stat-label">切片數</span>
                    </div>
                </div>
                <div className="stat-card">
                    <div className="stat-icon">❓</div>
                    <div className="stat-info">
                        <span className="stat-value">
                            {documents.reduce((sum, d) => sum + (d.question_count || 0), 0)}
                        </span>
                        <span className="stat-label">問題數</span>
                    </div>
                </div>
                <div className="stat-card">
                    <div className="stat-icon">✅</div>
                    <div className="stat-info">
                        <span className="stat-value">
                            {documents.filter(d => d.status === 'completed').length}
                        </span>
                        <span className="stat-label">已完成</span>
                    </div>
                </div>
            </div>

            {/* 文檔列表 */}
            <div className="card">
                <div className="card-header">
                    <h2>最近的文檔</h2>
                </div>
                <div className="card-body">
                    {loading ? (
                        <div className="loading-state">
                            <div className="spinner"></div>
                            <p>載入中...</p>
                        </div>
                    ) : error ? (
                        <div className="alert alert-danger">{error}</div>
                    ) : documents.length === 0 ? (
                        <div className="empty-state">
                            <div className="empty-state-icon">📁</div>
                            <h3>尚無文檔</h3>
                            <p>上傳您的第一個 PDF 文檔開始使用</p>
                            <Link to="/upload" className="btn btn-primary">
                                上傳文檔
                            </Link>
                        </div>
                    ) : (
                        <table className="table">
                            <thead>
                                <tr>
                                    <th>文檔名稱</th>
                                    <th>狀態</th>
                                    <th>大小</th>
                                    <th>切片</th>
                                    <th>問題</th>
                                    <th>建立時間</th>
                                    <th>操作</th>
                                </tr>
                            </thead>
                            <tbody>
                                {documents.map((doc) => (
                                    <tr key={doc.id}>
                                        <td>
                                            <Link to={`/documents/${doc.id}`} className="doc-name">
                                                📄 {doc.filename}
                                            </Link>
                                        </td>
                                        <td>{getStatusBadge(doc.status)}</td>
                                        <td>{formatFileSize(doc.file_size)}</td>
                                        <td>{doc.chunk_count || 0}</td>
                                        <td>{doc.question_count || 0}</td>
                                        <td>{formatDate(doc.created_at)}</td>
                                        <td>
                                            <Link to={`/documents/${doc.id}`} className="btn btn-secondary btn-sm">
                                                查看
                                            </Link>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    )}
                </div>
            </div>
        </div>
    );
}

export default Dashboard;
