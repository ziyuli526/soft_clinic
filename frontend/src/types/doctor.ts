import type { ApptStatus, SessionPeriod } from './clinic';

export interface DoctorSchedulesParams {
  date?: string;
  from?: string;
  to?: string;
}

export interface DoctorSchedule {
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
  is_active: boolean;
  is_ended: boolean;
  booked_count: number;
  checked_in_count: number;
  waiting: number;
  current_no: number | null;
}

export interface DoctorAppointmentsParams {
  page?: number;
  per_page?: number;
  schedule_id?: number;
  date?: string;
  status?: ApptStatus;
}

export interface CallNextResponse {
  appt_id: number;
  queue_no: number;
  current_no: number;
  patient: {
    name: string;
  };
}

export interface CompleteAppointmentResponse {
  appt_id: number;
  status: 'completed';
  completed_at: string;
}

export interface MarkDoctorNoShowResponse {
  appt_id: number;
  status: 'no_show';
}

export interface DoctorPrescriptionItem {
  medicine_id: number;
  name: string;
  unit: string;
  dosage: string;
  days: number;
  unit_price: string;
}

export interface DoctorMedicalRecord {
  record_id: number;
  appt_id: number;
  patient_id: number;
  diagnosis: string;
  notes: string | null;
  created_at: string;
  updated_at: string | null;
  schedule: {
    schedule_date: string;
    session_period: SessionPeriod;
    doctor: { name: string };
    department: { name: string };
  };
  prescriptions: DoctorPrescriptionItem[];
}

export interface DoctorPrescriptionRequestItem {
  medicine_id: number;
  dosage: string;
  days: number;
}

export interface CreateDoctorRecordRequest {
  appt_id: number;
  diagnosis: string;
  notes?: string | null;
  prescriptions?: DoctorPrescriptionRequestItem[];
}

export interface UpdateDoctorRecordRequest {
  diagnosis?: string;
  notes?: string | null;
  prescriptions?: DoctorPrescriptionRequestItem[];
}

export interface DoctorMedicine {
  medicine_id: number;
  name: string;
  unit: string;
  price: string;
  is_active: number;
}

export interface DoctorMedicinesParams {
  page?: number;
  per_page?: number;
  keyword?: string;
}
