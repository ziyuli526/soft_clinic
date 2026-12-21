export type SessionPeriod = 'morning' | 'afternoon' | 'evening';

export type ApptStatus =
  | 'booked'
  | 'checked_in'
  | 'in_consultation'
  | 'completed'
  | 'cancelled'
  | 'no_show';

export const SESSION_LABELS: Record<SessionPeriod, string> = {
  morning: '早診',
  afternoon: '午診',
  evening: '晚診',
};

export const SESSION_HOURS_LABELS: Record<SessionPeriod, string> = {
  morning: '09:00–12:00',
  afternoon: '14:00–17:00',
  evening: '18:00–21:00',
};

export const APPT_STATUS_LABELS: Record<ApptStatus, string> = {
  booked: '已預約',
  checked_in: '已報到',
  in_consultation: '看診中',
  completed: '看診完成',
  cancelled: '已取消',
  no_show: '未到診',
};

export const APPT_STATUS_COLORS: Record<ApptStatus, string> = {
  booked: 'blue',
  checked_in: 'cyan',
  in_consultation: 'processing',
  completed: 'success',
  cancelled: 'default',
  no_show: 'warning',
};

export interface Department {
  dept_id: number;
  name: string;
  description: string | null;
}

export interface Doctor {
  doctor_id: number;
  name: string;
  title: string | null;
  department: {
    dept_id: number;
    name: string;
  };
}

export interface Schedule {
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
}

export interface ScheduleQueryParams {
  date?: string;
  dept_id?: number;
  doctor_id?: number;
}

export interface AppointmentScheduleSummary {
  schedule_id: number;
  schedule_date: string;
  session_period: SessionPeriod;
  doctor: {
    name: string;
  };
  department: {
    name: string;
  };
}

export interface PatientAppointment {
  appt_id: number;
  queue_no: number;
  status: ApptStatus;
  source: 'online' | 'counter';
  created_at: string;
  current_no: number | null;
  schedule: AppointmentScheduleSummary;
}

export interface PatientAppointmentDetail extends PatientAppointment {
  ahead: number;
  /** 預估還要等幾分鐘；不是今天、已結束、樣本不足或已叫號時為 null（spec 6.7 第 29 項） */
  estimated_wait_minutes: number | null;
  estimated_call_at: string | null;
}

/** GET /queue/today：叫號看板的一診 */
export interface QueueBoardItem {
  schedule_id: number;
  session_period: SessionPeriod;
  department: { name: string };
  doctor: { name: string };
  current_no: number | null;
  called_at: string | null;
  waiting: number;
}

export interface QueueProgress {
  schedule_id: number;
  current_no: number | null;
  waiting: number;
}

export interface CreateAppointmentRequest {
  schedule_id: number;
}

export interface CreateAppointmentResponse {
  appt_id: number;
  schedule_id: number;
  queue_no: number;
  status: ApptStatus;
  created_at: string;
}

export interface CancelAppointmentResponse {
  appt_id: number;
  status: ApptStatus;
  cancelled_at: string;
}

export type Gender = 'male' | 'female' | 'other' | 'unspecified';

export const GENDER_LABELS: Record<Gender, string> = {
  male: '男',
  female: '女',
  other: '其他',
  unspecified: '不指定',
};

export interface PrescriptionItem {
  medicine_id: number;
  name: string;
  unit: string;
  dosage: string;
  days: number;
  unit_price: string;
}

export interface MedicalRecord {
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
  prescriptions: PrescriptionItem[];
}

export interface NotificationItem {
  notif_id: number;
  message: string;
  is_read: number;
  created_at: string;
}

export interface NotificationsResponse {
  data: NotificationItem[];
  total: number;
  unread: number;
}

export interface PatientProfile {
  user_id: number;
  patient_id: number;
  name: string;
  email: string | null;
  phone: string | null;
  id_number: string | null;
  birthday: string | null;
  gender: Gender | null;
  emergency_contact: string | null;
  emergency_phone: string | null;
}

export interface UpdateProfileRequest {
  name?: string;
  phone?: string | null;
  birthday?: string | null;
  gender?: Gender | null;
  emergency_contact?: string | null;
  emergency_phone?: string | null;
}
