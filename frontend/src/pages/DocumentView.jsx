/**
 * DocuMind Quiz - Document View Page
 */
import { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { documentsAPI, chunksAPI, questionsAPI } from '../services/api';
import MDEditor from '@uiw/react-md-editor';
import './DocumentView.css';

function DocumentView() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [document, setDocument] = useState(null);
    const [chunks, setChunks] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [activeTab, setActiveTab] = useState('content'); // content, chunks, questions
    const [isSaving, setIsSaving] = useState(false);
    const [markdownContent, setMarkdownContent] = useState('');

    // Chunk settings
    const [chunkMethod, setChunkMethod] = useState('semantic');
    const [chunkSize, setChunkSize] = useState(500);
    const [isChunking, setIsChunking] = useState(false);

    useEffect(() => {
        loadDocument();
    }, [id]);

    const loadDocument = async () => {
        try {
            const response = await documentsAPI.get(id);
            setDocument(response.data);
            setMarkdownContent(response.data.markdown_content || '');

            if (response.data.status === 'chunked' || response.data.status === 'completed') {
                loadChunks();
            }
        } catch (err) {
            setError('載入文檔失敗');
        } finally {
            setLoading(false);
        }
    };

    const loadChunks = async () => {
        try {
            const response = await chunksAPI.list(id);
            setChunks(response.data.chunks);
        } catch (err) {
            console.error('載入切片失敗', err);
        }
    };

    const handleParse = async () => {
        try {
            await documentsAPI.parse(id);
            // 開始輪詢狀態
            pollStatus();
        } catch (err) {
            setError('解析失敗');
        }
    };

    const pollStatus = () => {
        const interval = setInterval(async () => {
            try {
                const response = await documentsAPI.get(id);
                setDocument(response.data);

                if (response.data.status === 'parsed' || response.data.status === 'error') {
                    clearInterval(interval);
                    if (response.data.status === 'parsed') {
                        setMarkdownContent(response.data.markdown_content || '');
                    }
                }
            } catch (err) {
                clearInterval(interval);
            }
        }, 2000);
    };

    const handleSaveMarkdown = async () => {
        setIsSaving(true);
        try {
            await documentsAPI.updateMarkdown(id, markdownContent);
            setDocument({ ...document, markdown_content: markdownContent });
        } catch (err) {
            setError('儲存失敗');
        } finally {
            setIsSaving(false);
        }
    };

    const handleChunk = async () => {
        setIsChunking(true);
        try {
            const data = {
                method: chunkMethod,
            };

            if (chunkMethod === 'fixed_size') {
                data.chunk_size = chunkSize;
                data.overlap = 50;
            }

            await documentsAPI.chunk(id, data);

            // 輪詢狀態
            const interval = setInterval(async () => {
                const response = await documentsAPI.get(id);
                setDocument(response.data);

                if (response.data.status === 'chunked' || response.data.status === 'error') {
                    clearInterval(interval);
                    setIsChunking(false);
                    if (response.data.status === 'chunked') {
                        loadChunks();
                        setActiveTab('chunks');
                    }
                }
            }, 2000);
        } catch (err) {
            setError('切片失敗');
            setIsChunking(false);
        }
    };

    const handleDelete = async () => {
        if (!confirm('確定要刪除此文檔嗎？此操作無法復原。')) return;

        try {
            await documentsAPI.delete(id);
            navigate('/dashboard');
        } catch (err) {
            setError('刪除失敗');
        }
    };

    const getStatusInfo = (status) => {
        const statusMap = {
            uploaded: { text: '已上傳', class: 'badge-primary', hint: '點擊「解析 PDF」開始' },
            parsing: { text: '解析中...', class: 'badge-warning', hint: '請稍候' },
            parsed: { text: '已解析', class: 'badge-success', hint: '可以編輯內容並進行切片' },
            chunking: { text: '切片中...', class: 'badge-warning', hint: '請稍候' },
            chunked: { text: '已切片', class: 'badge-success', hint: '可以生成問答' },
            generating: { text: '生成中...', class: 'badge-warning', hint: '正在生成問答' },
            completed: { text: '已完成', class: 'badge-success', hint: '所有處理已完成' },
            error: { text: '錯誤', class: 'badge-danger', hint: document?.error_message },
        };
        return statusMap[status] || { text: status, class: 'badge-primary', hint: '' };
    };

    if (loading) {
        return (
            <div className="loading-state">
                <div className="spinner"></div>
                <p>載入中...</p>
            </div>
        );
    }

    if (error && !document) {
        return <div className="alert alert-danger">{error}</div>;
    }

    const statusInfo = getStatusInfo(document?.status);

    return (
        <div className="document-view">
            {/* Header */}
            <div className="document-header">
                <div className="document-title">
                    <h1>📄 {document?.filename}</h1>
                    <span className={`badge ${statusInfo.class}`}>{statusInfo.text}</span>
                </div>
                <div className="document-actions">
                    {document?.status === 'uploaded' && (
                        <button className="btn btn-primary" onClick={handleParse}>
                            🔍 解析 PDF
                        </button>
                    )}
                    {(document?.status === 'chunked' || document?.status === 'completed') && (
                        <Link to={`/documents/${id}/questions`} className="btn btn-primary">
                            ❓ 管理問答
                        </Link>
                    )}
                    <button className="btn btn-danger" onClick={handleDelete}>
                        刪除
                    </button>
                </div>
            </div>

            {error && <div className="alert alert-danger">{error}</div>}

            {/* Status Hint */}
            {statusInfo.hint && (
                <div className="status-hint">
                    💡 {statusInfo.hint}
                </div>
            )}

            {/* Tabs */}
            <div className="tabs">
                <button
                    className={`tab ${activeTab === 'content' ? 'active' : ''}`}
                    onClick={() => setActiveTab('content')}
                >
                    📝 內容
                </button>
                <button
                    className={`tab ${activeTab === 'chunks' ? 'active' : ''}`}
                    onClick={() => setActiveTab('chunks')}
                    disabled={!document?.chunk_count}
                >
                    🧩 切片 ({document?.chunk_count || 0})
                </button>
            </div>

            {/* Content Tab */}
            {activeTab === 'content' && (
                <div className="tab-content">
                    {document?.status === 'parsed' || document?.status === 'chunked' || document?.status === 'completed' ? (
                        <>
                            <div className="editor-container" data-color-mode="light">
                                <MDEditor
                                    value={markdownContent}
                                    onChange={setMarkdownContent}
                                    height={500}
                                />
                            </div>

                            <div className="content-actions">
                                <button
                                    className="btn btn-secondary"
                                    onClick={handleSaveMarkdown}
                                    disabled={isSaving}
                                >
                                    {isSaving ? '儲存中...' : '💾 儲存修改'}
                                </button>

                                {document?.status === 'parsed' && (
                                    <div className="chunk-options">
                                        <select
                                            value={chunkMethod}
                                            onChange={(e) => setChunkMethod(e.target.value)}
                                            className="form-input"
                                        >
                                            <option value="semantic">語義切片 (推薦)</option>
                                            <option value="spacy">spaCy 分句</option>
                                            <option value="fixed_size">固定大小</option>
                                        </select>

                                        {chunkMethod === 'fixed_size' && (
                                            <input
                                                type="number"
                                                value={chunkSize}
                                                onChange={(e) => setChunkSize(Number(e.target.value))}
                                                className="form-input"
                                                min={100}
                                                max={2000}
                                                style={{ width: '100px' }}
                                            />
                                        )}

                                        <button
                                            className="btn btn-primary"
                                            onClick={handleChunk}
                                            disabled={isChunking}
                                        >
                                            {isChunking ? '切片中...' : '🔪 執行切片'}
                                        </button>
                                    </div>
                                )}
                            </div>
                        </>
                    ) : (
                        <div className="empty-state">
                            <div className="empty-state-icon">📄</div>
                            <h3>尚未解析</h3>
                            <p>請先解析 PDF 文檔</p>
                        </div>
                    )}
                </div>
            )}

            {/* Chunks Tab */}
            {activeTab === 'chunks' && (
                <div className="tab-content">
                    {chunks.length > 0 ? (
                        <div className="chunks-list">
                            {chunks.map((chunk, index) => (
                                <div key={chunk.id} className="chunk-card">
                                    <div className="chunk-header">
                                        <span className="chunk-index">
                                            切片 #{index + 1}
                                        </span>
                                        <div className="chunk-stats">
                                            <span>{chunk.char_count} 字</span>
                                            <span>{chunk.question_count} 題</span>
                                            {chunk.is_processed && (
                                                <span className="badge badge-success">已處理</span>
                                            )}
                                        </div>
                                    </div>
                                    <div className="chunk-content">
                                        {chunk.content.length > 300
                                            ? chunk.content.slice(0, 300) + '...'
                                            : chunk.content
                                        }
                                    </div>
                                </div>
                            ))}
                        </div>
                    ) : (
                        <div className="empty-state">
                            <div className="empty-state-icon">🧩</div>
                            <h3>尚無切片</h3>
                            <p>請先在「內容」頁籤中執行切片</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}

export default DocumentView;
