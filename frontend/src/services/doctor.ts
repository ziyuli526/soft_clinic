import { api } from './api';
import type { ListResponse } from '../types/api';
import type { StaffAppointment } from '../types/staff';
import type {
  CallNextResponse,
  CompleteAppointmentResponse,
  CreateDoctorRecordRequest,
  DoctorAppointmentsParams,
  DoctorMedicalRecord,
  DoctorMedicine,
  DoctorMedicinesParams,
  DoctorSchedule,
  DoctorSchedulesParams,
  MarkDoctorNoShowResponse,
  UpdateDoctorRecordRequest,
} from '../types/doctor';

export async function getMySchedules(
  params?: DoctorSchedulesParams
): Promise<ListResponse<DoctorSchedule>> {
  const { data } = await api.get<ListResponse<DoctorSchedule>>(
    '/staff/my-schedules',
    { params }
  );
  return data;
}

export async function getDoctorAppointments(
  params?: DoctorAppointmentsParams
): Promise<ListResponse<StaffAppointment>> {
  const { data } = await api.get<ListResponse<StaffAppointment>>(
    '/staff/appointments',
    { params }
  );
  return data;
}

export async function callNextPatient(scheduleId: number): Promise<CallNextResponse> {
  const { data } = await api.post<CallNextResponse>(`/staff/queue/${scheduleId}/next`);
  return data;
}

export async function completeDoctorAppointment(
  apptId: number
): Promise<CompleteAppointmentResponse> {
  const { data } = await api.put<CompleteAppointmentResponse>(
    `/staff/appointments/${apptId}/complete`
  );
  return data;
}

export async function markDoctorAppointmentNoShow(
  apptId: number
): Promise<MarkDoctorNoShowResponse> {
  const { data } = await api.put<MarkDoctorNoShowResponse>(
    `/staff/appointments/${apptId}/no-show`
  );
  return data;
}

export async function getPatientMedicalRecords(
  patientId: number
): Promise<ListResponse<DoctorMedicalRecord>> {
  const { data } = await api.get<ListResponse<DoctorMedicalRecord>>(
    '/staff/records',
    { params: { patient_id: patientId } }
  );
  return data;
}

export async function createDoctorRecord(
  payload: CreateDoctorRecordRequest
): Promise<DoctorMedicalRecord> {
  const { data } = await api.post<DoctorMedicalRecord>('/staff/records', payload);
  return data;
}

export async function updateDoctorRecord(
  recordId: number,
  payload: UpdateDoctorRecordRequest
): Promise<DoctorMedicalRecord> {
  const { data } = await api.put<DoctorMedicalRecord>(
    `/staff/records/${recordId}`,
    payload
  );
  return data;
}

export async function getDoctorMedicines(
  params?: DoctorMedicinesParams
): Promise<ListResponse<DoctorMedicine>> {
  const { data } = await api.get<ListResponse<DoctorMedicine>>(
    '/staff/medicines',
    { params }
  );
  return data;
}
