import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { useState, useEffect } from 'react';
import Layout from './components/Layout';
import Login from './pages/Login';
import Register from './pages/Register';
import VerifyEmail from './pages/VerifyEmail';
import Dashboard from './pages/Dashboard';
import DocumentUpload from './pages/DocumentUpload';
import DocumentView from './pages/DocumentView';
import QuestionManager from './pages/QuestionManager';
import ExamGenerator from './pages/ExamGenerator';
import ExamOnline from './pages/ExamOnline';
import { getToken, removeToken } from './services/auth';
import './App.css';

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (token) {
      // 驗證 Token
      import('./services/api').then(({ api }) => {
        api.get('/auth/me')
          .then(res => {
            setUser(res.data);
            setIsAuthenticated(true);
          })
          .catch(() => {
            removeToken();
            setIsAuthenticated(false);
          })
          .finally(() => setLoading(false));
      });
    } else {
      setLoading(false);
    }
  }, []);

  const handleLogin = (userData) => {
    setUser(userData);
    setIsAuthenticated(true);
  };

  const handleLogout = () => {
    removeToken();
    setUser(null);
    setIsAuthenticated(false);
  };

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="spinner"></div>
        <p>載入中...</p>
      </div>
    );
  }

  return (
    <Router>
      <Routes>
        {/* 公開路由 */}
        <Route path="/login" element={
          isAuthenticated ? <Navigate to="/dashboard" /> : <Login onLogin={handleLogin} />
        } />
        <Route path="/register" element={
          isAuthenticated ? <Navigate to="/dashboard" /> : <Register />
        } />
        <Route path="/verify-email" element={<VerifyEmail />} />

        {/* 受保護路由 */}
        <Route path="/" element={
          isAuthenticated ? <Layout user={user} onLogout={handleLogout} /> : <Navigate to="/login" />
        }>
          <Route index element={<Navigate to="/dashboard" />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="upload" element={<DocumentUpload />} />
          <Route path="documents/:id" element={<DocumentView />} />
          <Route path="documents/:id/questions" element={<QuestionManager />} />
          <Route path="exams/new" element={<ExamGenerator />} />
          <Route path="exams/:id" element={<ExamOnline />} />
        </Route>

        {/* 404 */}
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </Router>
  );
}

export default App;
