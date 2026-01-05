/**
 * DocuMind Quiz - Auth Service
 */

const TOKEN_KEY = 'documind_token';
const REFRESH_TOKEN_KEY = 'documind_refresh_token';
const USER_KEY = 'documind_user';

export const setToken = (token) => {
    localStorage.setItem(TOKEN_KEY, token);
};

export const getToken = () => {
    return localStorage.getItem(TOKEN_KEY);
};

export const removeToken = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
};

export const setRefreshToken = (token) => {
    localStorage.setItem(REFRESH_TOKEN_KEY, token);
};

export const getRefreshToken = () => {
    return localStorage.getItem(REFRESH_TOKEN_KEY);
};

export const setUser = (user) => {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
};

export const getUser = () => {
    const user = localStorage.getItem(USER_KEY);
    return user ? JSON.parse(user) : null;
};

export const saveAuthData = (data) => {
    setToken(data.access_token);
    setRefreshToken(data.refresh_token);
    setUser(data.user);
};

export const isAuthenticated = () => {
    return !!getToken();
};
