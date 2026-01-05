/**
 * DocuMind Quiz - Question Manager Page
 */
import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { questionsAPI, documentsAPI, chunksAPI } from '../services/api';
import './QuestionManager.css';

function QuestionManager() {
    const { id } = useParams();
    const [document, setDocument] = useState(null);
    const [chunks, setChunks] = useState([]);
    const [questions, setQuestions] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    // Generation settings
    const [isGenerating, setIsGenerating] = useState(false);
    const [progress, setProgress] = useState({ current: 0, total: 0, message: '' });
    const [questionsPerChunk, setQuestionsPerChunk] = useState(3);
    const [maxQuestions, setMaxQuestions] = useState(50);
    const [overwrite, setOverwrite] = useState(false);

    // UI state
    const [selectedChunk, setSelectedChunk] = useState(null);
    const [editingQuestion, setEditingQuestion] = useState(null);

    useEffect(() => {
        loadData();
    }, [id]);

    const loadData = async () => {
        try {
            const [docRes, chunksRes, questionsRes] = await Promise.all([
                documentsAPI.get(id),
                chunksAPI.list(id),
                questionsAPI.list(id),
            ]);
            setDocument(docRes.data);
            setChunks(chunksRes.data.chunks);
            setQuestions(questionsRes.data.questions);
        } catch (err) {
            setError('載入失敗');
        } finally {
            setLoading(false);
        }
    };

    const handleGenerate = async () => {
        setIsGenerating(true);
        setProgress({ current: 0, total: chunks.length, message: '開始生成...' });

        try {
            const data = {
                questions_per_chunk: questionsPerChunk,
                max_questions: maxQuestions,
                overwrite: overwrite,
            };

            if (selectedChunk) {
                data.chunk_range = [selectedChunk, selectedChunk];
            }

            await questionsAPI.generate(id, data);

            // 輪詢進度
            const interval = setInterval(async () => {
                try {
                    const [docRes, questionsRes] = await Promise.all([
                        documentsAPI.get(id),
                        questionsAPI.list(id),
                    ]);
                    setDocument(docRes.data);
                    setQuestions(questionsRes.data.questions);

                    const processedChunks = chunks.filter(c => c.is_processed).length;
                    setProgress({
                        current: processedChunks,
                        total: chunks.length,
                        message: `已處理 ${processedChunks}/${chunks.length} 個切片`,
                    });

                    if (docRes.data.status === 'completed' || docRes.data.status === 'error') {
                        clearInterval(interval);
                        setIsGenerating(false);
                        loadData(); // 重新載入最新資料
                    }
                } catch (err) {
                    clearInterval(interval);
                    setIsGenerating(false);
                }
            }, 3000);
        } catch (err) {
            setError('生成失敗');
            setIsGenerating(false);
        }
    };

    const handleDeleteQuestion = async (questionId) => {
        if (!confirm('確定要刪除這個問題嗎？')) return;

        try {
            await questionsAPI.delete(questionId);
            setQuestions(questions.filter(q => q.id !== questionId));
        } catch (err) {
            setError('刪除失敗');
        }
    };

    const handleUpdateQuestion = async (questionId, data) => {
        try {
            await questionsAPI.update(questionId, data);
            setQuestions(questions.map(q => q.id === questionId ? { ...q, ...data } : q));
            setEditingQuestion(null);
        } catch (err) {
            setError('更新失敗');
        }
    };

    const filteredQuestions = selectedChunk
        ? questions.filter(q => q.chunk_id === selectedChunk)
        : questions;

    if (loading) {
        return (
            <div className="loading-state">
                <div className="spinner"></div>
                <p>載入中...</p>
            </div>
        );
    }

    return (
        <div className="question-manager">
            {/* Header */}
            <div className="page-header">
                <div>
                    <h1>❓ 問答管理</h1>
                    <p>
                        <Link to={`/documents/${id}`}>{document?.filename}</Link>
                        {' — '}共 {questions.length} 題
                    </p>
                </div>
                <div className="header-actions">
                    <Link to="/exams/new" className="btn btn-primary">
                        📝 建立試卷
                    </Link>
                </div>
            </div>

            {error && <div className="alert alert-danger">{error}</div>}

            {/* Generation Panel */}
            <div className="card generation-panel">
                <div className="card-header">
                    <h3>🤖 AI 問題生成</h3>
                </div>
                <div className="card-body">
                    <div className="generation-options">
                        <div className="option-group">
                            <label>每切片問題數</label>
                            <input
                                type="number"
                                value={questionsPerChunk}
                                onChange={(e) => setQuestionsPerChunk(Number(e.target.value))}
                                min={1}
                                max={10}
                                className="form-input"
                            />
                        </div>
                        <div className="option-group">
                            <label>最大問題數</label>
                            <input
                                type="number"
                                value={maxQuestions}
                                onChange={(e) => setMaxQuestions(Number(e.target.value))}
                                min={1}
                                max={200}
                                className="form-input"
                            />
                        </div>
                        <div className="option-group">
                            <label>選擇切片</label>
                            <select
                                value={selectedChunk || ''}
                                onChange={(e) => setSelectedChunk(e.target.value ? Number(e.target.value) : null)}
                                className="form-input"
                            >
                                <option value="">全部切片</option>
                                {chunks.map((chunk, index) => (
                                    <option key={chunk.id} value={chunk.id}>
                                        切片 #{index + 1} {chunk.is_processed ? '(已處理)' : ''}
                                    </option>
                                ))}
                            </select>
                        </div>
                        <div className="option-group checkbox">
                            <label>
                                <input
                                    type="checkbox"
                                    checked={overwrite}
                                    onChange={(e) => setOverwrite(e.target.checked)}
                                />
                                覆蓋現有問題
                            </label>
                        </div>
                    </div>

                    {isGenerating && (
                        <div className="generation-progress">
                            <div className="progress">
                                <div
                                    className="progress-bar"
                                    style={{ width: `${(progress.current / progress.total) * 100}%` }}
                                ></div>
                            </div>
                            <span>{progress.message}</span>
                        </div>
                    )}

                    <button
                        className="btn btn-primary"
                        onClick={handleGenerate}
                        disabled={isGenerating || chunks.length === 0}
                    >
                        {isGenerating ? '生成中...' : '🚀 開始生成'}
                    </button>
                </div>
            </div>

            {/* Questions List */}
            <div className="card">
                <div className="card-header">
                    <h3>📋 問題列表</h3>
                    <span className="question-count">{filteredQuestions.length} 題</span>
                </div>
                <div className="card-body">
                    {filteredQuestions.length === 0 ? (
                        <div className="empty-state">
                            <div className="empty-state-icon">❓</div>
                            <h3>尚無問題</h3>
                            <p>使用 AI 生成或手動新增問題</p>
                        </div>
                    ) : (
                        <div className="questions-list">
                            {filteredQuestions.map((question, index) => (
                                <div key={question.id} className="question-card">
                                    <div className="question-header">
                                        <span className="question-number">Q{index + 1}</span>
                                        <div className="question-actions">
                                            <button
                                                className="btn btn-secondary btn-sm"
                                                onClick={() => setEditingQuestion(question)}
                                            >
                                                編輯
                                            </button>
                                            <button
                                                className="btn btn-danger btn-sm"
                                                onClick={() => handleDeleteQuestion(question.id)}
                                            >
                                                刪除
                                            </button>
                                        </div>
                                    </div>

                                    <div className="question-text">{question.question_text}</div>

                                    <div className="question-options">
                                        {['A', 'B', 'C', 'D'].map((letter) => (
                                            <div
                                                key={letter}
                                                className={`option ${question.correct_answer === letter ? 'correct' : ''}`}
                                            >
                                                <span className="option-letter">{letter}</span>
                                                <span>{question[`option_${letter.toLowerCase()}`]}</span>
                                            </div>
                                        ))}
                                    </div>

                                    {question.explanation && (
                                        <div className="question-explanation">
                                            <strong>解析：</strong> {question.explanation}
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>

            {/* Edit Modal */}
            {editingQuestion && (
                <QuestionEditModal
                    question={editingQuestion}
                    onSave={(data) => handleUpdateQuestion(editingQuestion.id, data)}
                    onClose={() => setEditingQuestion(null)}
                />
            )}
        </div>
    );
}

// Question Edit Modal Component
function QuestionEditModal({ question, onSave, onClose }) {
    const [formData, setFormData] = useState({
        question_text: question.question_text,
        option_a: question.option_a,
        option_b: question.option_b,
        option_c: question.option_c,
        option_d: question.option_d,
        correct_answer: question.correct_answer,
        explanation: question.explanation || '',
    });

    const handleChange = (e) => {
        setFormData({
            ...formData,
            [e.target.name]: e.target.value,
        });
    };

    const handleSubmit = (e) => {
        e.preventDefault();
        onSave(formData);
    };

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                    <h3>編輯問題</h3>
                    <button className="modal-close" onClick={onClose}>✕</button>
                </div>
                <form onSubmit={handleSubmit}>
                    <div className="modal-body">
                        <div className="form-group">
                            <label className="form-label">問題</label>
                            <textarea
                                name="question_text"
                                className="form-input"
                                rows={3}
                                value={formData.question_text}
                                onChange={handleChange}
                                required
                            />
                        </div>

                        {['A', 'B', 'C', 'D'].map((letter) => (
                            <div key={letter} className="form-group">
                                <label className="form-label">選項 {letter}</label>
                                <input
                                    type="text"
                                    name={`option_${letter.toLowerCase()}`}
                                    className="form-input"
                                    value={formData[`option_${letter.toLowerCase()}`]}
                                    onChange={handleChange}
                                    required
                                />
                            </div>
                        ))}

                        <div className="form-group">
                            <label className="form-label">正確答案</label>
                            <select
                                name="correct_answer"
                                className="form-input"
                                value={formData.correct_answer}
                                onChange={handleChange}
                            >
                                <option value="A">A</option>
                                <option value="B">B</option>
                                <option value="C">C</option>
                                <option value="D">D</option>
                            </select>
                        </div>

                        <div className="form-group">
                            <label className="form-label">解析</label>
                            <textarea
                                name="explanation"
                                className="form-input"
                                rows={2}
                                value={formData.explanation}
                                onChange={handleChange}
                            />
                        </div>
                    </div>
                    <div className="modal-footer">
                        <button type="button" className="btn btn-secondary" onClick={onClose}>
                            取消
                        </button>
                        <button type="submit" className="btn btn-primary">
                            儲存
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}

export default QuestionManager;
