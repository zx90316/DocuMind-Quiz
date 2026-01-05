/**
 * DocuMind Quiz - Exam Online Page
 */
import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { examsAPI } from '../services/api';
import './ExamOnline.css';

function ExamOnline() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [exam, setExam] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [mode, setMode] = useState('preview'); // preview, taking, result
    const [answers, setAnswers] = useState({});
    const [currentIndex, setCurrentIndex] = useState(0);
    const [result, setResult] = useState(null);
    const [timeLeft, setTimeLeft] = useState(null);
    const [isSubmitting, setIsSubmitting] = useState(false);

    useEffect(() => {
        loadExam();
    }, [id]);

    // Timer
    useEffect(() => {
        if (mode !== 'taking' || !timeLeft) return;

        const timer = setInterval(() => {
            setTimeLeft((prev) => {
                if (prev <= 1) {
                    handleSubmit();
                    return 0;
                }
                return prev - 1;
            });
        }, 1000);

        return () => clearInterval(timer);
    }, [mode, timeLeft]);

    const loadExam = async () => {
        try {
            const response = await examsAPI.get(id);
            setExam(response.data);
        } catch (err) {
            setError('載入試卷失敗');
        } finally {
            setLoading(false);
        }
    };

    const handleStart = async () => {
        try {
            await examsAPI.start(id);
            setMode('taking');
            if (exam.time_limit_minutes) {
                setTimeLeft(exam.time_limit_minutes * 60);
            }
            setAnswers({});
            setCurrentIndex(0);
        } catch (err) {
            setError('開始測驗失敗');
        }
    };

    const handleAnswer = (questionId, answer) => {
        setAnswers((prev) => ({
            ...prev,
            [questionId]: answer,
        }));
    };

    const handleSubmit = async () => {
        if (isSubmitting) return;

        const unanswered = exam.questions.filter((q) => !answers[q.id]);
        if (unanswered.length > 0 && !confirm(`還有 ${unanswered.length} 題未作答，確定要提交嗎？`)) {
            return;
        }

        setIsSubmitting(true);

        try {
            const response = await examsAPI.submit(id, answers);
            setResult(response.data);
            setMode('result');
        } catch (err) {
            setError('提交失敗');
        } finally {
            setIsSubmitting(false);
        }
    };

    const handleDownload = async () => {
        try {
            const response = await examsAPI.download(id);
            const blob = new Blob([response.data], { type: 'text/html' });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${exam.title}.html`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            a.remove();
        } catch (err) {
            setError('下載失敗');
        }
    };

    const formatTime = (seconds) => {
        const m = Math.floor(seconds / 60);
        const s = seconds % 60;
        return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
    };

    if (loading) {
        return (
            <div className="loading-state">
                <div className="spinner"></div>
                <p>載入中...</p>
            </div>
        );
    }

    if (error && !exam) {
        return <div className="alert alert-danger">{error}</div>;
    }

    // Preview Mode
    if (mode === 'preview') {
        return (
            <div className="exam-preview">
                <div className="exam-info-card">
                    <h1>📝 {exam?.title}</h1>
                    {exam?.description && <p className="exam-description">{exam.description}</p>}

                    <div className="exam-meta">
                        <div className="meta-item">
                            <span className="meta-label">題數</span>
                            <span className="meta-value">{exam?.questions?.length || 0} 題</span>
                        </div>
                        {exam?.time_limit_minutes && (
                            <div className="meta-item">
                                <span className="meta-label">時間限制</span>
                                <span className="meta-value">{exam.time_limit_minutes} 分鐘</span>
                            </div>
                        )}
                        <div className="meta-item">
                            <span className="meta-label">建立時間</span>
                            <span className="meta-value">
                                {new Date(exam?.created_at).toLocaleDateString('zh-TW')}
                            </span>
                        </div>
                    </div>

                    <div className="exam-actions">
                        <button className="btn btn-primary btn-lg" onClick={handleStart}>
                            🚀 開始測驗
                        </button>
                        <button className="btn btn-secondary" onClick={handleDownload}>
                            📥 下載離線版
                        </button>
                    </div>
                </div>
            </div>
        );
    }

    // Taking Mode
    if (mode === 'taking') {
        const currentQuestion = exam.questions[currentIndex];
        const progress = ((currentIndex + 1) / exam.questions.length) * 100;

        return (
            <div className="exam-taking">
                {/* Header */}
                <div className="exam-header">
                    <div className="exam-title-bar">
                        <h2>{exam.title}</h2>
                        {timeLeft !== null && (
                            <div className={`timer ${timeLeft < 60 ? 'warning' : ''}`}>
                                ⏱️ {formatTime(timeLeft)}
                            </div>
                        )}
                    </div>
                    <div className="progress">
                        <div className="progress-bar" style={{ width: `${progress}%` }}></div>
                    </div>
                    <div className="progress-text">
                        第 {currentIndex + 1} 題，共 {exam.questions.length} 題
                    </div>
                </div>

                {/* Question */}
                <div className="question-container">
                    <div className="question-text">{currentQuestion.question_text}</div>

                    <div className="options-list">
                        {['A', 'B', 'C', 'D'].map((letter) => (
                            <div
                                key={letter}
                                className={`option-item ${answers[currentQuestion.id] === letter ? 'selected' : ''}`}
                                onClick={() => handleAnswer(currentQuestion.id, letter)}
                            >
                                <span className="option-letter">{letter}</span>
                                <span className="option-text">
                                    {currentQuestion[`option_${letter.toLowerCase()}`]}
                                </span>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Navigation */}
                <div className="exam-navigation">
                    <button
                        className="btn btn-secondary"
                        disabled={currentIndex === 0}
                        onClick={() => setCurrentIndex(currentIndex - 1)}
                    >
                        ← 上一題
                    </button>

                    <div className="question-dots">
                        {exam.questions.map((q, i) => (
                            <button
                                key={q.id}
                                className={`dot ${i === currentIndex ? 'current' : ''} ${answers[q.id] ? 'answered' : ''}`}
                                onClick={() => setCurrentIndex(i)}
                            >
                                {i + 1}
                            </button>
                        ))}
                    </div>

                    {currentIndex < exam.questions.length - 1 ? (
                        <button
                            className="btn btn-primary"
                            onClick={() => setCurrentIndex(currentIndex + 1)}
                        >
                            下一題 →
                        </button>
                    ) : (
                        <button
                            className="btn btn-success"
                            onClick={handleSubmit}
                            disabled={isSubmitting}
                        >
                            {isSubmitting ? '提交中...' : '✓ 提交'}
                        </button>
                    )}
                </div>
            </div>
        );
    }

    // Result Mode
    if (mode === 'result') {
        return (
            <div className="exam-result">
                <div className="result-summary">
                    <div className="score-circle">
                        <span className="score-value">{result?.score}</span>
                        <span className="score-label">分</span>
                    </div>
                    <h2>測驗完成！</h2>
                    <p>
                        答對 <strong>{result?.correct_count}</strong> 題，
                        共 <strong>{result?.total_questions}</strong> 題
                    </p>
                </div>

                {exam.show_answer_after_submit && result?.wrong_questions?.length > 0 && (
                    <div className="wrong-answers card">
                        <div className="card-header">
                            <h3>❌ 錯誤題目</h3>
                        </div>
                        <div className="card-body">
                            {result.wrong_questions.map((wq, index) => {
                                const question = exam.questions.find((q) => q.id === wq.question_id);
                                return (
                                    <div key={wq.question_id} className="wrong-item">
                                        <div className="wrong-question">
                                            <span className="question-num">Q{index + 1}</span>
                                            {question?.question_text}
                                        </div>
                                        <div className="wrong-details">
                                            <span className="your-answer wrong">
                                                您的答案：{wq.user_answer || '未作答'}
                                            </span>
                                            <span className="correct-answer">
                                                正確答案：{wq.correct_answer}
                                            </span>
                                        </div>
                                        {question?.explanation && (
                                            <div className="explanation">
                                                💡 {question.explanation}
                                            </div>
                                        )}
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                )}

                <div className="result-actions">
                    <button className="btn btn-primary" onClick={() => setMode('preview')}>
                        🔄 重新測驗
                    </button>
                    <Link to="/dashboard" className="btn btn-secondary">
                        返回儀表板
                    </Link>
                </div>
            </div>
        );
    }

    return null;
}

export default ExamOnline;
