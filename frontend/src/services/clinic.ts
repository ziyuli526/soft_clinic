import { api } from './api';
import type { ListResponse } from '../types/api';
import type {
  ApptStatus,
  CancelAppointmentResponse,
  CreateAppointmentResponse,
  Department,
  Doctor,
  MedicalRecord,
  NotificationsResponse,
  PatientAppointment,
  PatientAppointmentDetail,
  PatientProfile,
  QueueBoardItem,
  QueueProgress,
  Schedule,
  ScheduleQueryParams,
  UpdateProfileRequest,
} from '../types/clinic';

export async function getDepartments(): Promise<ListResponse<Department>> {
  const { data } = await api.get<ListResponse<Department>>('/departments');
  return data;
}

export async function getDoctors(deptId?: number): Promise<ListResponse<Doctor>> {
  const params = deptId ? { dept_id: deptId } : undefined;
  const { data } = await api.get<ListResponse<Doctor>>('/doctors', { params });
  return data;
}

export async function getSchedules(
  params?: ScheduleQueryParams
): Promise<ListResponse<Schedule>> {
  const { data } = await api.get<ListResponse<Schedule>>('/schedules', { params });
  return data;
}

export async function getMyAppointments(
  status?: ApptStatus
): Promise<ListResponse<PatientAppointment>> {
  const params = status ? { status } : undefined;
  const { data } = await api.get<ListResponse<PatientAppointment>>('/appointments', { params });
  return data;
}

export async function getAppointmentDetail(
  apptId: number
): Promise<PatientAppointmentDetail> {
  const { data } = await api.get<PatientAppointmentDetail>(`/appointments/${apptId}`);
  return data;
}

export async function getQueueProgress(scheduleId: number): Promise<QueueProgress> {
  const { data } = await api.get<QueueProgress>(`/queue/${scheduleId}`);
  return data;
}

export async function createAppointment(
  scheduleId: number
): Promise<CreateAppointmentResponse> {
  const { data } = await api.post<CreateAppointmentResponse>('/appointments', {
    schedule_id: scheduleId,
  });
  return data;
}

export async function cancelAppointment(
  apptId: number
): Promise<CancelAppointmentResponse> {
  const { data } = await api.put<CancelAppointmentResponse>(`/appointments/${apptId}/cancel`);
  return data;
}

export async function getMyRecords(): Promise<ListResponse<MedicalRecord>> {
  const { data } = await api.get<ListResponse<MedicalRecord>>('/records');
  return data;
}

export async function getMyNotifications(): Promise<NotificationsResponse> {
  const { data } = await api.get<NotificationsResponse>('/notifications');
  return data;
}

export async function markNotificationRead(
  notifId: number
): Promise<{ notif_id: number; is_read: number }> {
  const { data } = await api.put<{ notif_id: number; is_read: number }>(
    `/notifications/${notifId}/read`
  );
  return data;
}

export async function getProfile(): Promise<PatientProfile> {
  const { data } = await api.get<PatientProfile>('/profile');
  return data;
}

export async function updateProfile(payload: UpdateProfileRequest): Promise<PatientProfile> {
  const { data } = await api.put<PatientProfile>('/profile', payload);
  return data;
}

/** 後端現在時間（含 db.ini 的 fake_now），格式 YYYY-MM-DD HH:mm:ss。判斷「今天」一律用它，不用瀏覽器時間。 */
export async function getServerNow(): Promise<string> {
  const { data } = await api.get<{ status: string; now: string }>('/health');
  return data.now;
}

export async function getQueueBoard(): Promise<ListResponse<QueueBoardItem>> {
  const { data } = await api.get<ListResponse<QueueBoardItem>>('/queue/today');
  return data;
}
