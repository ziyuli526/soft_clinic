import type { UserRole } from '../types/auth';

export const ROLE_HOME_PATHS: Record<UserRole, string> = {
  patient: '/patient',
  counter: '/counter',
  doctor: '/doctor',
  admin: '/admin',
};

export const ROLE_LABELS: Record<UserRole, string> = {
  patient: '病患',
  counter: '櫃檯',
  doctor: '醫師',
  admin: '管理員',
};

export function getRoleHomePath(role: UserRole): string {
  return ROLE_HOME_PATHS[role];
}
