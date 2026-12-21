import type { UserRole } from './auth';
import type { SessionPeriod } from './clinic';

export interface AdminDepartment {
  dept_id: number;
  name: string;
  description: string | null;
}

export interface CreateAdminDepartmentRequest {
  name: string;
  description?: string | null;
}

export interface UpdateAdminDepartmentRequest {
  name?: string;
  description?: string | null;
}

export interface DeleteAdminDepartmentResponse {
  dept_id: number;
  deleted: boolean;
}

export interface AdminDoctor {
  doctor_id: number;
  user_id: number;
  name: string;
  email: string;
  phone: string | null;
  title: string | null;
  is_active: number;
  department: {
    dept_id: number;
    name: string;
  };
}

export interface AdminDoctorsParams {
  page?: number;
  per_page?: number;
  dept_id?: number;
}

export interface CreateAdminDoctorRequest {
  name: string;
  email: string;
  password: string;
  phone?: string | null;
  dept_id: number;
  title?: string | null;
}

export interface UpdateAdminDoctorRequest {
  name?: string;
  phone?: string | null;
  dept_id?: number;
  title?: string | null;
}

export interface AdminSchedule {
  schedule_id: number;
  schedule_date: string;
  session_period: SessionPeriod;
  quota: number;
  remaining: number;
  doctor: {
    doctor_id: number;
    name: string;
    title: string | null;
  };
  department: {
    dept_id: number;
    name: string;
  };
  is_active: number;
  is_ended: boolean;
  booked_count: number;
  checked_in_count: number;
  waiting: number;
  current_no: number | null;
  cancelled_count?: number;
}

export interface AdminSchedulesParams {
  page?: number;
  per_page?: number;
  date?: string;
  from?: string;
  to?: string;
  doctor_id?: number;
  dept_id?: number;
}

export interface CreateAdminScheduleRequest {
  doctor_id: number;
  schedule_date: string;
  session_period: SessionPeriod;
  quota: number;
}

export interface UpdateAdminScheduleRequest {
  doctor_id?: number;
  schedule_date?: string;
  session_period?: SessionPeriod;
  quota?: number;
  is_active?: 0 | 1;
}

export interface DeleteAdminScheduleResponse {
  schedule_id: number;
  deleted: boolean;
}

export type AdminManagedRole = 'counter' | 'admin';

export interface AdminUser {
  user_id: number;
  name: string;
  email: string;
  role: UserRole;
  phone: string | null;
  is_active: number;
  created_at: string;
}

export interface AdminUsersParams {
  page?: number;
  per_page?: number;
  role?: UserRole;
  is_active?: 0 | 1;
  keyword?: string;
}

export interface CreateAdminUserRequest {
  role: AdminManagedRole;
  name: string;
  email: string;
  password: string;
  phone?: string | null;
}

export interface UpdateAdminUserRequest {
  name?: string;
  phone?: string | null;
  role?: AdminManagedRole;
  is_active?: 0 | 1;
}

export interface AdminMedicine {
  medicine_id: number;
  name: string;
  unit: string;
  price: string;
  is_active: number;
}

export interface AdminMedicinesParams {
  page?: number;
  per_page?: number;
  keyword?: string;
  is_active?: 0 | 1;
}

export interface CreateAdminMedicineRequest {
  name: string;
  unit: string;
  price?: number | string;
}

export interface UpdateAdminMedicineRequest {
  name?: string;
  unit?: string;
  price?: number | string;
  is_active?: 0 | 1;
}

export interface AdminDashboardParams {
  from?: string;
  to?: string;
}

export interface AdminDashboardResponse {
  from: string;
  to: string;
  total: number;
  cancel_rate: number;
  online_ratio: number;
  avg_wait_minutes: number | null;
  by_department: Array<{
    dept_id: number;
    name: string;
    count: number;
  }>;
  daily: Array<{
    date: string;
    count: number;
  }>;
}
