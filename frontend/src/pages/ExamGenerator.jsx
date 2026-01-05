/**
 * DocuMind Quiz - Exam Generator Page
 */
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { documentsAPI, questionsAPI, examsAPI } from '../services/api';
import './ExamGenerator.css';

function ExamGenerator() {
    const navigate = useNavigate();
    const [documents, setDocuments] = useState([]);
    const [selectedDocument, setSelectedDocument] = useState(null);
    const [questions, setQuestions] = useState([]);
    const [selectedQuestions, setSelectedQuestions] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    // Exam settings
    const [examTitle, setExamTitle] = useState('');
    const [examDescription, setExamDescription] = useState('');
    const [template, setTemplate] = useState('modern');
    const [shuffleQuestions, setShuffleQuestions] = useState(true);
    const [showAnswer, setShowAnswer] = useState(true);
    const [timeLimit, setTimeLimit] = useState(30);

    const [isCreating, setIsCreating] = useState(false);

    useEffect(() => {
        loadDocuments();
    }, []);

    const loadDocuments = async () => {
        try {
            const response = await documentsAPI.list({ status: 'completed' });
            setDocuments(response.data.documents);
        } catch (err) {
            setError('載入文檔失敗');
        } finally {
            setLoading(false);
        }
    };

    const loadQuestions = async (docId) => {
        try {
            const response = await questionsAPI.list(docId);
            setQuestions(response.data.questions);
            setSelectedQuestions([]);
        } catch (err) {
            setError('載入問題失敗');
        }
    };

    const handleDocumentChange = (docId) => {
        setSelectedDocument(docId);
        if (docId) {
            loadQuestions(docId);
        } else {
            setQuestions([]);
            setSelectedQuestions([]);
        }
    };

    const toggleQuestion = (questionId) => {
        setSelectedQuestions((prev) =>
            prev.includes(questionId)
                ? prev.filter((id) => id !== questionId)
                : [...prev, questionId]
        );
    };

    const selectAll = () => {
        setSelectedQuestions(questions.map((q) => q.id));
    };

    const deselectAll = () => {
        setSelectedQuestions([]);
    };

    const handleCreate = async () => {
        if (!examTitle.trim()) {
            setError('請輸入試卷標題');
            return;
        }

        if (selectedQuestions.length === 0) {
            setError('請至少選擇一個問題');
            return;
        }

        setIsCreating(true);
        setError('');

        try {
            const data = {
                title: examTitle,
                description: examDescription,
                template_style: template,
                shuffle_questions: shuffleQuestions,
                show_answer_after_submit: showAnswer,
                time_limit_minutes: timeLimit > 0 ? timeLimit : null,
                question_ids: selectedQuestions,
            };

            const response = await examsAPI.create(data);
            navigate(`/exams/${response.data.id}`);
        } catch (err) {
            setError(err.response?.data?.detail || '建立試卷失敗');
        } finally {
            setIsCreating(false);
        }
    };

    return (
        <div className="exam-generator">
            <div className="page-header">
                <h1>📝 建立試卷</h1>
                <p>選擇問題並建立互動式試卷</p>
            </div>

            {error && <div className="alert alert-danger">{error}</div>}

            <div className="generator-layout">
                {/* Settings Panel */}
                <div className="card settings-panel">
                    <div className="card-header">
                        <h3>⚙️ 試卷設定</h3>
                    </div>
                    <div className="card-body">
                        <div className="form-group">
                            <label className="form-label">試卷標題 *</label>
                            <input
                                type="text"
                                className="form-input"
                                placeholder="例：期中考試"
                                value={examTitle}
                                onChange={(e) => setExamTitle(e.target.value)}
                            />
                        </div>

                        <div className="form-group">
                            <label className="form-label">描述</label>
                            <textarea
                                className="form-input"
                                placeholder="試卷說明..."
                                rows={2}
                                value={examDescription}
                                onChange={(e) => setExamDescription(e.target.value)}
                            />
                        </div>

                        <div className="form-group">
                            <label className="form-label">選擇文檔</label>
                            <select
                                className="form-input"
                                value={selectedDocument || ''}
                                onChange={(e) => handleDocumentChange(e.target.value ? Number(e.target.value) : null)}
                            >
                                <option value="">請選擇文檔...</option>
                                {documents.map((doc) => (
                                    <option key={doc.id} value={doc.id}>
                                        {doc.filename} ({doc.question_count} 題)
                                    </option>
                                ))}
                            </select>
                        </div>

                        <div className="form-group">
                            <label className="form-label">試卷樣式</label>
                            <select
                                className="form-input"
                                value={template}
                                onChange={(e) => setTemplate(e.target.value)}
                            >
                                <option value="modern">現代風格</option>
                                <option value="classic">經典風格</option>
                                <option value="minimal">極簡風格</option>
                            </select>
                        </div>

                        <div className="form-group">
                            <label className="form-label">時間限制（分鐘）</label>
                            <input
                                type="number"
                                className="form-input"
                                value={timeLimit}
                                onChange={(e) => setTimeLimit(Number(e.target.value))}
                                min={0}
                                placeholder="0 = 無限制"
                            />
                        </div>

                        <div className="form-group checkbox">
                            <label>
                                <input
                                    type="checkbox"
                                    checked={shuffleQuestions}
                                    onChange={(e) => setShuffleQuestions(e.target.checked)}
                                />
                                隨機排列問題順序
                            </label>
                        </div>

                        <div className="form-group checkbox">
                            <label>
                                <input
                                    type="checkbox"
                                    checked={showAnswer}
                                    onChange={(e) => setShowAnswer(e.target.checked)}
                                />
                                提交後顯示答案
                            </label>
                        </div>

                        <div className="selected-count">
                            已選擇 <strong>{selectedQuestions.length}</strong> 題
                        </div>

                        <button
                            className="btn btn-primary btn-block"
                            onClick={handleCreate}
                            disabled={isCreating || selectedQuestions.length === 0}
                        >
                            {isCreating ? '建立中...' : '🚀 建立試卷'}
                        </button>
                    </div>
                </div>

                {/* Questions Panel */}
                <div className="card questions-panel">
                    <div className="card-header">
                        <h3>📋 選擇問題</h3>
                        {questions.length > 0 && (
                            <div className="selection-actions">
                                <button className="btn btn-secondary btn-sm" onClick={selectAll}>
                                    全選
                                </button>
                                <button className="btn btn-secondary btn-sm" onClick={deselectAll}>
                                    取消全選
                                </button>
                            </div>
                        )}
                    </div>
                    <div className="card-body">
                        {loading ? (
                            <div className="loading-state">
                                <div className="spinner"></div>
                                <p>載入中...</p>
                            </div>
                        ) : !selectedDocument ? (
                            <div className="empty-state">
                                <div className="empty-state-icon">📄</div>
                                <h3>請先選擇文檔</h3>
                                <p>在左側設定中選擇要出題的文檔</p>
                            </div>
                        ) : questions.length === 0 ? (
                            <div className="empty-state">
                                <div className="empty-state-icon">❓</div>
                                <h3>此文檔尚無問題</h3>
                                <p>請先生成問題</p>
                            </div>
                        ) : (
                            <div className="question-selection-list">
                                {questions.map((question, index) => (
                                    <div
                                        key={question.id}
                                        className={`question-select-card ${selectedQuestions.includes(question.id) ? 'selected' : ''}`}
                                        onClick={() => toggleQuestion(question.id)}
                                    >
                                        <div className="question-checkbox">
                                            <input
                                                type="checkbox"
                                                checked={selectedQuestions.includes(question.id)}
                                                onChange={() => { }}
                                            />
                                        </div>
                                        <div className="question-content">
                                            <span className="question-num">Q{index + 1}</span>
                                            <span className="question-preview">
                                                {question.question_text.length > 100
                                                    ? question.question_text.slice(0, 100) + '...'
                                                    : question.question_text}
                                            </span>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}

export default ExamGenerator;
