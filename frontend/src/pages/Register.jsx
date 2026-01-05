/**
 * DocuMind Quiz - Register Page
 */
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { authAPI } from '../services/api';
import './Auth.css';

function Register() {
    const navigate = useNavigate();
    const [formData, setFormData] = useState({
        email: '',
        password: '',
        confirmPassword: '',
    });
    const [error, setError] = useState('');
    const [success, setSuccess] = useState(false);
    const [loading, setLoading] = useState(false);

    const handleChange = (e) => {
        setFormData({
            ...formData,
            [e.target.name]: e.target.value,
        });
        setError('');
    };

    const handleSubmit = async (e) => {
        e.preventDefault();

        if (formData.password !== formData.confirmPassword) {
            setError('兩次輸入的密碼不一致');
            return;
        }

        if (formData.password.length < 8) {
            setError('密碼至少需要 8 個字元');
            return;
        }

        setLoading(true);
        setError('');

        try {
            await authAPI.register({
                email: formData.email,
                password: formData.password,
            });
            setSuccess(true);
        } catch (err) {
            setError(err.response?.data?.detail || '註冊失敗，請稍後再試');
        } finally {
            setLoading(false);
        }
    };

    if (success) {
        return (
            <div className="auth-container">
                <div className="auth-card">
                    <div className="auth-header">
                        <h1>✉️ 請驗證電子郵件</h1>
                    </div>
                    <div className="auth-success">
                        <p>我們已發送驗證信到 <strong>{formData.email}</strong></p>
                        <p>請點擊郵件中的連結完成驗證。</p>
                        <p className="note">
                            📌 如果使用模擬模式，請查看後端 console 輸出。
                        </p>
                    </div>
                    <div className="auth-footer">
                        <Link to="/login" className="btn btn-primary btn-block">
                            前往登入
                        </Link>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="auth-container">
            <div className="auth-card">
                <div className="auth-header">
                    <h1>📚 DocuMind Quiz</h1>
                    <p>建立新帳號</p>
                </div>

                <form onSubmit={handleSubmit} className="auth-form">
                    {error && <div className="alert alert-danger">{error}</div>}

                    <div className="form-group">
                        <label className="form-label">電子郵件</label>
                        <input
                            type="email"
                            name="email"
                            className="form-input"
                            placeholder="your@email.com"
                            value={formData.email}
                            onChange={handleChange}
                            required
                        />
                    </div>

                    <div className="form-group">
                        <label className="form-label">密碼</label>
                        <input
                            type="password"
                            name="password"
                            className="form-input"
                            placeholder="至少 8 個字元"
                            value={formData.password}
                            onChange={handleChange}
                            required
                            minLength={8}
                        />
                    </div>

                    <div className="form-group">
                        <label className="form-label">確認密碼</label>
                        <input
                            type="password"
                            name="confirmPassword"
                            className="form-input"
                            placeholder="再次輸入密碼"
                            value={formData.confirmPassword}
                            onChange={handleChange}
                            required
                        />
                    </div>

                    <button type="submit" className="btn btn-primary btn-block" disabled={loading}>
                        {loading ? '註冊中...' : '建立帳號'}
                    </button>
                </form>

                <div className="auth-footer">
                    <p>
                        已有帳號？ <Link to="/login">立即登入</Link>
                    </p>
                </div>
            </div>
        </div>
    );
}

export default Register;
