"""請求參數檢查。格式不對一律丟 VALIDATION_ERROR（400）。

    data = json_body()
    name = req_str(data, "name", "姓名", max_len=100)
    phone = opt_str(data, "phone", "電話", max_len=20)
    d = opt_date(request.args, "date", "日期")
    limit, offset = page_params()
"""
import re
from datetime import date

from flask import request

from errors import bad

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ID_NUMBER_RE = re.compile(r"^[A-Z][0-9]{9}$")


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise bad("請求內容必須是 JSON 物件")
    return data


def req_str(d, key, label, max_len=255):
    v = d.get(key)
    if not isinstance(v, str) or not v.strip():
        raise bad(f"{label}為必填")
    v = v.strip()
    if len(v) > max_len:
        raise bad(f"{label}最多 {max_len} 字")
    return v


def opt_str(d, key, label, max_len=255):
    v = d.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return req_str(d, key, label, max_len)


def req_int(d, key, label, min_value=None):
    v = d.get(key)
    try:
        v = int(v)
    except (TypeError, ValueError):
        raise bad(f"{label}必須是整數")
    if min_value is not None and v < min_value:
        raise bad(f"{label}不能小於 {min_value}")
    return v


def opt_int(d, key, label, min_value=None):
    if d.get(key) in (None, ""):
        return None
    return req_int(d, key, label, min_value)


def opt_date(d, key, label):
    v = d.get(key)
    if v in (None, ""):
        return None
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise bad(f"{label}格式須為 YYYY-MM-DD")


def req_date(d, key, label):
    v = opt_date(d, key, label)
    if v is None:
        raise bad(f"{label}為必填")
    return v


def one_of(value, allowed, label):
    if value is not None and value not in allowed:
        raise bad(f"{label}只能是 {' / '.join(allowed)}")
    return value


def email(d, key="email"):
    v = req_str(d, key, "email", max_len=191).lower()
    if not EMAIL_RE.match(v):
        raise bad("email 格式錯誤")
    return v


def id_number(d, key="id_number", required=True):
    """身分證號：轉大寫，格式為 1 個英文字母加 9 個數字。required=False 時沒填回 None。"""
    if required:
        v = req_str(d, key, "身分證號", 20)
    else:
        v = opt_str(d, key, "身分證號", 20)
        if v is None:
            return None
    v = v.upper()
    if not ID_NUMBER_RE.match(v):
        raise bad("身分證號格式錯誤（1 個英文字母加 9 個數字）")
    return v


def page_params(default_per_page=20):
    """後台列表分頁：回傳 (limit, offset)。"""
    page = opt_int(request.args, "page", "page", 1) or 1
    per_page = min(opt_int(request.args, "per_page", "per_page", 1) or default_per_page, 100)
    return per_page, (page - 1) * per_page
