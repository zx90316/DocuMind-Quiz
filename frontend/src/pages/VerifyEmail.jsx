/**
 * DocuMind Quiz - Verify Email Page
 */
import { useState, useEffect } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { authAPI } from '../services/api';
import './Auth.css';

function VerifyEmail() {
    const [searchParams] = useSearchParams();
    const token = searchParams.get('token');
    const [status, setStatus] = useState('verifying'); // verifying, success, error
    const [message, setMessage] = useState('');

    useEffect(() => {
        if (token) {
            verifyEmail();
        } else {
            setStatus('error');
            setMessage('驗證連結無效');
        }
    }, [token]);

    const verifyEmail = async () => {
        try {
            const response = await authAPI.verify(token);
            setStatus('success');
            setMessage(response.data.message);
        } catch (err) {
            setStatus('error');
            setMessage(err.response?.data?.detail || '驗證失敗');
        }
    };

    return (
        <div className="auth-container">
            <div className="auth-card">
                <div className="auth-header">
                    <h1>
                        {status === 'verifying' && '⏳ 驗證中...'}
                        {status === 'success' && '✅ 驗證成功'}
                        {status === 'error' && '❌ 驗證失敗'}
                    </h1>
                </div>

                <div className="auth-success">
                    {status === 'verifying' && (
                        <div className="spinner" style={{ margin: '0 auto' }}></div>
                    )}

                    {status === 'success' && (
                        <>
                            <p>{message}</p>
                            <p>您現在可以登入並開始使用 DocuMind Quiz！</p>
                        </>
                    )}

                    {status === 'error' && (
                        <p style={{ color: 'var(--danger)' }}>{message}</p>
                    )}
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

export default VerifyEmail;
