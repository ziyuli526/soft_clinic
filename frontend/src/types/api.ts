export interface ApiErrorResponse {
  code: string;
  message: string;
}

export class ApiError extends Error {
  readonly status: number | null;
  readonly code: string;

  constructor(message: string, code: string, status: number | null) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
  }
}

export interface ListResponse<T> {
  data: T[];
  total: number;
  page?: number;
  per_page?: number;
}
