import { api } from './api';
import type { ListResponse } from '../types/api';
import type {
    StaffPatient,
    SearchPatientsParams,
    CreatePatientRequest,
    CreatePatientResponse,
    StaffAppointment,
    StaffAppointmentsParams,
    CreateStaffAppointmentRequest,
    CreateStaffAppointmentResponse,
    StaffSchedule,
    StaffSchedulesParams,
    StaffPayment,
    StaffPaymentsParams,
    CollectPaymentRequest,
    CollectPaymentResponse,
} from '../types/staff';

// 查詢病患
export async function searchPatients(
    params: SearchPatientsParams
): Promise<ListResponse<StaffPatient>> {
    const { data } = await api.get<ListResponse<StaffPatient>>(
        '/staff/patients',
        { params }
    );
    return data;
}

// 建立現場病患資料
export async function createPatient(
    payload: CreatePatientRequest
): Promise<CreatePatientResponse> {
    const { data } = await api.post<CreatePatientResponse>(
        '/staff/patients',
        payload
    );
    return data;
}

// 查詢櫃檯掛號
export async function getStaffAppointments(
    params?: StaffAppointmentsParams
): Promise<ListResponse<StaffAppointment>> {
    const { data } = await api.get<ListResponse<StaffAppointment>>(
        '/staff/appointments',
        { params }
    );
    return data;
}

// 建立現場掛號
export async function createStaffAppointment(
    payload: CreateStaffAppointmentRequest
): Promise<CreateStaffAppointmentResponse> {
    const { data } = await api.post<CreateStaffAppointmentResponse>(
        '/staff/appointments',
        payload
    );
    return data;
}

// 病患報到
export async function checkInAppointment(
    apptId: number
): Promise<unknown> {
    const { data } = await api.put(
        `/staff/appointments/${apptId}/check-in`
    );
    return data;
}

// 櫃檯取消掛號
export async function cancelStaffAppointment(
    apptId: number
): Promise<unknown> {
    const { data } = await api.put(
        `/staff/appointments/${apptId}/cancel`
    );
    return data;
}

// 標記未到診
export async function markAppointmentNoShow(
    apptId: number
): Promise<unknown> {
    const { data } = await api.put(
        `/staff/appointments/${apptId}/no-show`
    );
    return data;
}

// 查詢門診時段
export async function getStaffSchedules(
    params?: StaffSchedulesParams
): Promise<ListResponse<StaffSchedule>> {
    const { data } = await api.get<ListResponse<StaffSchedule>>(
        '/staff/schedules',
        { params }
    );
    return data;
}

// 查詢收費資料
export async function getStaffPayments(
    params?: StaffPaymentsParams
): Promise<ListResponse<StaffPayment>> {
    const { data } = await api.get<ListResponse<StaffPayment>>(
        '/staff/payments',
        { params }
    );
    return data;
}

// 收取掛號費用
export async function collectPayment(
    paymentId: number,
    payload: CollectPaymentRequest
): Promise<CollectPaymentResponse> {
    const { data } = await api.put<CollectPaymentResponse>(
        `/staff/payments/${paymentId}`,
        payload
    );
    return data;
}