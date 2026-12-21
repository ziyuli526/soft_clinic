import { api } from './api';
import { clearToken, setToken } from './token';
import type { CurrentUser, LoginRequest, LoginResponse, RegisterRequest, RegisterResponse } from '../types/auth';

export async function register(payload: RegisterRequest): Promise<RegisterResponse> {
  const { data } = await api.post<RegisterResponse>('/auth/register', payload);
  return data;
}

export async function login(payload: LoginRequest): Promise<LoginResponse> {
  const { data } = await api.post<LoginResponse>('/auth/login', payload);
  setToken(data.token);
  return data;
}

export function logout(): void {
  clearToken();
}

export async function getCurrentUser(): Promise<CurrentUser> {
  const { data } = await api.get<CurrentUser>('/auth/me');
  return data;
}
