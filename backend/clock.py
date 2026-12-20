"""時間：所有「現在」「今天」「門診是否結束」都從這裡取得。

規則：
- 不要在 SQL 裡用 NOW()、CURDATE()；把 clock.now() 當參數傳進去。
- 後端寫入的時間欄位（created_at、checked_in_at…）也一律寫 clock.now()。
這樣 db.ini 設定 fake_now 時，整個系統的時間才會一致。
"""
from datetime import date, datetime, time, timedelta, timezone

from flask import current_app

TW = timezone(timedelta(hours=8))

# 4.2 欄位值定義：每個時段的開始、結束時間
SESSIONS = {
    "morning": (time(9, 0), time(12, 0)),
    "afternoon": (time(14, 0), time(17, 0)),
    "evening": (time(18, 0), time(21, 0)),
}


def session_order(col="s.session_period"):
    """ORDER BY 用：讓早、午、晚診照時間排序。"""
    return f"FIELD({col}, 'morning', 'afternoon', 'evening')"


def parse_fake_now(value):
    value = (value or "").strip()
    if not value:
        return None
    if len(value) <= 5:  # 只寫時間：今天的這個時間
        hh, mm = map(int, value.split(":"))
        return datetime.combine(datetime.now(TW).date(), time(hh, mm))
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S" if value.count(":") == 2 else "%Y-%m-%d %H:%M")


def now():
    """台灣時間（不帶時區資訊的 datetime），精確到秒。"""
    fake = current_app.config.get("FAKE_NOW")
    if fake:
        return fake
    return datetime.now(TW).replace(tzinfo=None, microsecond=0)


def today():
    return now().date()


def session_end(schedule_date, period):
    if isinstance(schedule_date, str):
        schedule_date = date.fromisoformat(schedule_date)
    return datetime.combine(schedule_date, SESSIONS[period][1])


def is_ended(schedule):
    """schedule 需含 schedule_date、session_period。過了結束時間即為門診已結束。"""
    return now() >= session_end(schedule["schedule_date"], schedule["session_period"])


def open_periods_today():
    """今天還沒結束的時段。"""
    n = now()
    return [p for p, (_s, e) in SESSIONS.items() if n < datetime.combine(n.date(), e)]
