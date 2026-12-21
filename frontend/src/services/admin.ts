import { api } from './api';
import type { ListResponse } from '../types/api';
import type {
  AdminDashboardParams,
  AdminDashboardResponse,
  AdminDepartment,
  AdminDoctor,
  AdminDoctorsParams,
  AdminMedicine,
  AdminMedicinesParams,
  AdminSchedule,
  AdminSchedulesParams,
  AdminUser,
  AdminUsersParams,
  CreateAdminDepartmentRequest,
  CreateAdminDoctorRequest,
  CreateAdminMedicineRequest,
  CreateAdminScheduleRequest,
  CreateAdminUserRequest,
  DeleteAdminDepartmentResponse,
  DeleteAdminScheduleResponse,
  UpdateAdminDepartmentRequest,
  UpdateAdminDoctorRequest,
  UpdateAdminMedicineRequest,
  UpdateAdminScheduleRequest,
  UpdateAdminUserRequest,
} from '../types/admin';

export async function getAdminDepartments(): Promise<ListResponse<AdminDepartment>> {
  const { data } = await api.get<ListResponse<AdminDepartment>>('/departments');
  return data;
}

export async function createAdminDepartment(
  payload: CreateAdminDepartmentRequest
): Promise<AdminDepartment> {
  const { data } = await api.post<AdminDepartment>('/staff/departments', payload);
  return data;
}

export async function updateAdminDepartment(
  deptId: number,
  payload: UpdateAdminDepartmentRequest
): Promise<AdminDepartment> {
  const { data } = await api.put<AdminDepartment>(`/staff/departments/${deptId}`, payload);
  return data;
}

export async function deleteAdminDepartment(
  deptId: number
): Promise<DeleteAdminDepartmentResponse> {
  const { data } = await api.delete<DeleteAdminDepartmentResponse>(`/staff/departments/${deptId}`);
  return data;
}

export async function getAdminDoctors(
  params?: AdminDoctorsParams
): Promise<ListResponse<AdminDoctor>> {
  const { data } = await api.get<ListResponse<AdminDoctor>>('/staff/doctors', { params });
  return data;
}

export async function createAdminDoctor(
  payload: CreateAdminDoctorRequest
): Promise<AdminDoctor> {
  const { data } = await api.post<AdminDoctor>('/staff/doctors', payload);
  return data;
}

export async function updateAdminDoctor(
  doctorId: number,
  payload: UpdateAdminDoctorRequest
): Promise<AdminDoctor> {
  const { data } = await api.put<AdminDoctor>(`/staff/doctors/${doctorId}`, payload);
  return data;
}

export async function getAdminSchedules(
  params?: AdminSchedulesParams
): Promise<ListResponse<AdminSchedule>> {
  const { data } = await api.get<ListResponse<AdminSchedule>>('/staff/schedules', { params });
  return data;
}

export async function createAdminSchedule(
  payload: CreateAdminScheduleRequest
): Promise<AdminSchedule> {
  const { data } = await api.post<AdminSchedule>('/staff/schedules', payload);
  return data;
}

export async function updateAdminSchedule(
  scheduleId: number,
  payload: UpdateAdminScheduleRequest
): Promise<AdminSchedule> {
  const { data } = await api.put<AdminSchedule>(`/staff/schedules/${scheduleId}`, payload);
  return data;
}

export async function deleteAdminSchedule(
  scheduleId: number
): Promise<DeleteAdminScheduleResponse> {
  const { data } = await api.delete<DeleteAdminScheduleResponse>(`/staff/schedules/${scheduleId}`);
  return data;
}

export async function getAdminUsers(
  params?: AdminUsersParams
): Promise<ListResponse<AdminUser>> {
  const { data } = await api.get<ListResponse<AdminUser>>('/staff/users', { params });
  return data;
}

export async function createAdminUser(payload: CreateAdminUserRequest): Promise<AdminUser> {
  const { data } = await api.post<AdminUser>('/staff/users', payload);
  return data;
}

export async function updateAdminUser(
  userId: number,
  payload: UpdateAdminUserRequest
): Promise<AdminUser> {
  const { data } = await api.put<AdminUser>(`/staff/users/${userId}`, payload);
  return data;
}

export async function getAdminMedicines(
  params?: AdminMedicinesParams
): Promise<ListResponse<AdminMedicine>> {
  const { data } = await api.get<ListResponse<AdminMedicine>>('/staff/medicines', { params });
  return data;
}

export async function createAdminMedicine(
  payload: CreateAdminMedicineRequest
): Promise<AdminMedicine> {
  const { data } = await api.post<AdminMedicine>('/staff/medicines', payload);
  return data;
}

export async function updateAdminMedicine(
  medicineId: number,
  payload: UpdateAdminMedicineRequest
): Promise<AdminMedicine> {
  const { data } = await api.put<AdminMedicine>(`/staff/medicines/${medicineId}`, payload);
  return data;
}

export async function getAdminDashboard(
  params?: AdminDashboardParams
): Promise<AdminDashboardResponse> {
  const { data } = await api.get<AdminDashboardResponse>('/staff/dashboard', { params });
  return data;
}
