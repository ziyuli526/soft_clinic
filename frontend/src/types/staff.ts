import type { ApptStatus, Gender, SessionPeriod } from './clinic';

// 病患資料
export interface StaffPatient {
    patient_id: number;
    user_id: number | null;
    name: string;
    phone: string | null;
    id_number: string;
    birthday: string;
    gender: Gender | null;
    has_account: boolean;
}

export interface SearchPatientsParams {
    id_number?: string;
    phone?: string;
    name?: string;
}

export interface CreatePatientRequest {
    name: string;
    id_number: string;
    birthday: string;
    phone?: string;
    gender?: Gender;
}

export interface CreatePatientResponse {
    patient_id: number;
    user_id: number | null;
    name: string;
    phone: string | null;
    id_number: string;
}

// 櫃檯掛號
export interface StaffAppointment {
    appt_id: number;
    queue_no: number;
    status: ApptStatus;
    source: 'online' | 'counter';
    created_at: string;
    checked_in_at: string | null;
    called_at: string | null;
    completed_at: string | null;
    patient: {
        patient_id: number;
        name: string;
        phone: string | null;
    };
    schedule: {
        schedule_id: number;
        schedule_date: string;
        session_period: SessionPeriod;
        doctor: {
            name: string;
        };
        department: {
            name: string;
        };
    };
}

export interface StaffAppointmentsParams {
    page?: number;
    per_page?: number;
    schedule_id?: number;
    date?: string;
    status?: ApptStatus;
}

export interface CreateStaffAppointmentRequest {
    schedule_id: number;
    patient_id: number;
}

export interface CreateStaffAppointmentResponse {
    appt_id: number;
    schedule_id: number;
    queue_no: number;
    status: ApptStatus;
    created_at: string;
}

// 櫃檯門診資訊
export interface StaffSchedule {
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

export interface StaffSchedulesParams {
    page?: number;
    per_page?: number;
    date?: string;
    from?: string;
    to?: string;
    doctor_id?: number;
    dept_id?: number;
}

// 櫃檯收費
export type PaymentStatus = 'unpaid' | 'paid';
export type PaymentMethod = 'cash' | 'card' | 'mobile';

export interface StaffPayment {
    payment_id: number;
    appt_id: number;
    queue_no: number;
    patient: {
        name: string;
    };
    schedule: {
        schedule_date: string;
        session_period: SessionPeriod;
        department: {
            name: string;
        };
    };
    registration_fee: string;
    drug_fee: string;
    amount: string;
    status: PaymentStatus;
    method: PaymentMethod | null;
    paid_at: string | null;
}

export interface StaffPaymentsParams {
    page?: number;
    per_page?: number;
    status?: PaymentStatus;
    date?: string;
}

export interface CollectPaymentRequest {
    method: PaymentMethod;
}

export interface CollectPaymentResponse {
    payment_id: number;
    status: PaymentStatus;
    method: PaymentMethod;
    paid_at: string;
}