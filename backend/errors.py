"""錯誤代碼（計劃書 6.2）。

用法：raise ApiError("SCHEDULE_FULL")            使用預設訊息
      raise ApiError("VALIDATION_ERROR", "生日格式錯誤")   自訂訊息
新增代碼時要同步更新 docs/spec.md 6.2 與 frontend/src/api/errors.ts。
"""

ERRORS = {
    "VALIDATION_ERROR": (400, "欄位格式錯誤"),
    "UNAUTHORIZED": (401, "請先登入"),
    "INVALID_CREDENTIALS": (401, "帳號或密碼錯誤"),
    "FORBIDDEN": (403, "沒有權限執行此操作"),
    "ACCOUNT_DISABLED": (403, "帳號已停用"),
    "NOT_FOUND": (404, "資料不存在"),
    "METHOD_NOT_ALLOWED": (405, "不支援此操作"),
    "EMAIL_EXISTS": (409, "此 email 已被使用"),
    "ID_NUMBER_EXISTS": (409, "此身分證號已綁定其他帳號，或生日不符"),
    "SCHEDULE_FULL": (409, "此門診名額已滿"),
    "SCHEDULE_CLOSED": (409, "門診已停診或已結束"),
    "SCHEDULE_NOT_ENDED": (409, "門診尚未結束，不能標記未到診"),
    "NOT_TODAY": (409, "不是今天的門診"),
    "CANCEL_DEADLINE_PASSED": (409, "已超過取消期限（門診前一天 23:59）"),
    "DUPLICATE_BOOKING": (409, "您已掛過此門診"),
    "INVALID_STATUS": (409, "目前狀態不允許此操作"),
    "CONSULTATION_IN_PROGRESS": (409, "尚有看診中的病患"),
    "QUEUE_EMPTY": (409, "目前沒有已報到的候診病患"),
    "SCHEDULE_CONFLICT": (409, "此醫師該時段已有排班"),
    "QUOTA_BELOW_BOOKED": (409, "名額不能小於已掛號人數"),
    "SCHEDULE_LOCKED": (409, "門診已有掛號，不能修改醫師、日期或時段"),
    "IN_USE": (409, "仍有關聯資料，不能刪除"),
    "RECORD_EXISTS": (409, "此掛號已有看診紀錄"),
    "ALREADY_PAID": (409, "已繳費"),
    "TOO_MANY_ATTEMPTS": (429, "嘗試次數過多，請稍後再試"),
    "SERVER_ERROR": (500, "伺服器發生錯誤"),
}

# 唯一約束名稱 → 錯誤代碼（資料庫擋下的重複資料轉成 409）
UNIQUE_KEYS = {
    "uq_users_email": "EMAIL_EXISTS",
    "uq_patient_profiles_id_number": "ID_NUMBER_EXISTS",
    "uq_schedules_doctor_date_session": "SCHEDULE_CONFLICT",
    "uq_medical_records_appt": "RECORD_EXISTS",
    "uq_payments_appt": "ALREADY_PAID",
    "uq_appointments_schedule_queue": "SCHEDULE_FULL",
}


class ApiError(Exception):
    def __init__(self, code, message=None):
        status, default = ERRORS[code]
        super().__init__(message or default)
        self.code = code
        self.status = status
        self.message = message or default


def bad(message):
    return ApiError("VALIDATION_ERROR", message)
