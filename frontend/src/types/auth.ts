export type UserRole = 'patient' | 'counter' | 'doctor' | 'admin';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginUser {
  user_id: number;
  name: string;
}

export interface LoginResponse {
  token: string;
  role: UserRole;
  user: LoginUser;
}

export interface DoctorDepartment {
  dept_id: number;
  name: string;
}

export interface DoctorInfo {
  doctor_id: number;
  title: string | null;
  department: DoctorDepartment;
}

export interface CurrentUser {
  user_id: number;
  name: string;
  email: string | null;
  role: UserRole;
  phone: string | null;
  patient_id?: number | null;
  doctor?: DoctorInfo;
}
