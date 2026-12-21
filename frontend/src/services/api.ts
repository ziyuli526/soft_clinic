import axios, { AxiosError } from 'axios';
import { ApiError, type ApiErrorResponse } from '../types/api';
import { clearToken, getToken } from './token';

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api';

export const api = axios.create({
  baseURL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

function isApiErrorResponse(data: unknown): data is ApiErrorResponse {
  return (
    typeof data === 'object' &&
    data !== null &&
    'code' in data &&
    'message' in data &&
    typeof (data as ApiErrorResponse).code === 'string' &&
    typeof (data as ApiErrorResponse).message === 'string'
  );
}

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<unknown>) => {
    if (!error.response) {
      return Promise.reject(
        new ApiError('無法連線至伺服器，請確認網路或後端服務狀態', 'NETWORK_ERROR', null)
      );
    }

    const { status, data } = error.response;
    const code = isApiErrorResponse(data) ? data.code : `HTTP_${status}`;
    const message = isApiErrorResponse(data) ? data.message : error.message || '請求失敗';

    if (status === 401 && code === 'UNAUTHORIZED') {
      clearToken();
    }

    return Promise.reject(new ApiError(message, code, status));
  }
);
