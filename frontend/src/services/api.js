/**
 * DocuMind Quiz - API Service
 */
import axios from 'axios';
import { getToken, removeToken } from './auth';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

export const api = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// 請求攔截器 - 添加 Token
api.interceptors.request.use(
    (config) => {
        const token = getToken();
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
    },
    (error) => Promise.reject(error)
);

// 回應攔截器 - 處理錯誤
api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            // Token 過期或無效
            removeToken();
            window.location.href = '/login';
        }
        return Promise.reject(error);
    }
);

// Auth API
export const authAPI = {
    register: (data) => api.post('/auth/register', data),
    login: (data) => api.post('/auth/login', data),
    verify: (token) => api.get(`/auth/verify/${token}`),
    resendVerification: (email) => api.post('/auth/resend-verification', { email }),
    getMe: () => api.get('/auth/me'),
};

// Documents API
export const documentsAPI = {
    list: (params) => api.get('/documents', { params }),
    upload: (file, onProgress) => {
        const formData = new FormData();
        formData.append('file', file);
        return api.post('/documents/upload', formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
            onUploadProgress: onProgress,
        });
    },
    get: (id) => api.get(`/documents/${id}`),
    parse: (id) => api.post(`/documents/${id}/parse`),
    updateMarkdown: (id, content) => api.put(`/documents/${id}/markdown`, { markdown_content: content }),
    chunk: (id, data) => api.post(`/documents/${id}/chunk`, data),
    delete: (id) => api.delete(`/documents/${id}`),
};

// Chunks API
export const chunksAPI = {
    list: (documentId) => api.get(`/chunks/document/${documentId}`),
    get: (id) => api.get(`/chunks/${id}`),
    update: (id, content) => api.put(`/chunks/${id}`, { content }),
    delete: (id) => api.delete(`/chunks/${id}`),
};

// Questions API
export const questionsAPI = {
    list: (documentId, chunkId) => {
        const params = chunkId ? { chunk_id: chunkId } : {};
        return api.get(`/questions/document/${documentId}`, { params });
    },
    generate: (documentId, data) => api.post(`/questions/document/${documentId}/generate`, data),
    get: (id) => api.get(`/questions/${id}`),
    create: (data) => api.post('/questions', data),
    update: (id, data) => api.put(`/questions/${id}`, data),
    delete: (id) => api.delete(`/questions/${id}`),
};

// Exams API
export const examsAPI = {
    list: () => api.get('/exams'),
    create: (data) => api.post('/exams', data),
    get: (id) => api.get(`/exams/${id}`),
    start: (id) => api.post(`/exams/${id}/start`),
    submit: (id, answers) => api.post(`/exams/${id}/submit`, { answers }),
    results: (id) => api.get(`/exams/${id}/results`),
    download: (id) => api.get(`/exams/${id}/download`, { responseType: 'blob' }),
    delete: (id) => api.delete(`/exams/${id}`),
};

// SSE Helper
export const createSSEConnection = (url, onMessage, onError) => {
    const token = getToken();
    const fullUrl = `${API_BASE_URL}${url}`;

    const eventSource = new EventSource(fullUrl);

    eventSource.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            onMessage(data);
        } catch (e) {
            console.error('SSE parse error:', e);
        }
    };

    eventSource.onerror = (error) => {
        eventSource.close();
        if (onError) onError(error);
    };

    return eventSource;
};
