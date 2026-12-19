# -*- coding: utf-8 -*-
# ==============================================================================
# 診所線上掛號與候診系統 — 後端 REST API
# ------------------------------------------------------------------------------
# 依《專案計劃書 v1.0》（CRS-PP-001）實作：
#   第 3.2 章 後端模組   → 本檔依「資料存取 → 認證授權 → 業務邏輯 → 路由」分區
#   第 4 章   資料庫      → 對應 clinic_schema.sql（資料庫 clinic，12 張表）
#   第 6 章   API 規格書  → 6.2 錯誤代碼、6.3 端點、6.4 資料範圍、6.5 狀態轉換、6.6 關鍵流程、6.7 欄位
#
# 技術：Python 3.9+、Flask、PyMySQL、bcrypt；資料庫 MariaDB（InnoDB、utf8mb4）
#
# 執行：
#   pip install -r requirements.txt
#   python api.py                       # 開發用，http://0.0.0.0:5000/api
#   gunicorn -w 2 -b 127.0.0.1:8000 api:app   # 正式環境（計劃書 7.1：Nginx → Gunicorn → Flask）
#
# 測試或演示時要固定「現在時間」，可設定環境變數 CLINIC_NOW="2026-12-22 10:30:00"
# ==============================================================================

import base64
import configparser
import hashlib
import hmac
import json
import os
import re
import time
from contextlib import contextmanager
from datetime import date, datetime, time as dtime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

import bcrypt
import pymysql
import pymysql.cursors
from flask import Flask, Response, g, request
from werkzeug.exceptions import HTTPException

HERE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=None)


# ==============================================================================
# 一、常數（計劃書 4.2 欄位值定義）
# ==============================================================================
ROLES = ('patient', 'counter', 'doctor', 'admin')
GENDERS = ('male', 'female', 'other', 'unspecified')
SESSIONS = ('morning', 'afternoon', 'evening')
SESSION_HOURS = {                       # 過了結束時間即為門診已結束
    'morning':   (dtime(9, 0),  dtime(12, 0)),
    'afternoon': (dtime(14, 0), dtime(17, 0)),
    'evening':   (dtime(18, 0), dtime(21, 0)),
}
APPT_STATUSES = ('booked', 'checked_in', 'in_consultation', 'completed', 'cancelled', 'no_show')
STATUS_LABELS = {'booked': '已預約', 'checked_in': '已報到', 'in_consultation': '看診中',
                 'completed': '看診完成', 'cancelled': '已取消', 'no_show': '未到診'}
SOURCES = ('online', 'counter')
PAYMENT_METHODS = ('cash', 'card', 'mobile')
PAYMENT_STATUSES = ('unpaid', 'paid')

TOKEN_TTL = 7 * 24 * 3600               # 權杖有效 7 天
TW = timezone(timedelta(hours=8))       # 台灣時間


# ==============================================================================
# 二、資料存取層（計劃書 3.2 db.py：load_config、get_conn、transaction）
# ==============================================================================
def load_config():
    """讀 db.ini（環境變數 DB_INI 可指定路徑）；所有區段攤平成一個 dict"""
    for path in [os.environ.get('DB_INI'), os.path.join(HERE, 'db.ini')]:
        if path and os.path.isfile(path):
            cp = configparser.ConfigParser(interpolation=None)
            cp.read(path, encoding='utf-8')
            conf = {}
            for sec in cp.sections():
                for k, v in cp.items(sec):
                    v = v.strip()
                    if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
                        v = v[1:-1]
                    conf[k] = v
            return conf
    return {}


CONFIG = load_config()
DB_HOST = CONFIG.get('host', '127.0.0.1')
DB_PORT = int(CONFIG.get('port') or 3306)
DB_USER = CONFIG.get('user', 'root')
DB_PASS = CONFIG.get('password', '')
DB_NAME = CONFIG.get('dbname', 'clinic')
TOKEN_SECRET = (CONFIG.get('token_secret') or hashlib.sha256(
    ('%s|%s|%s' % (DB_NAME, DB_USER, DB_PASS)).encode('utf-8')).hexdigest()).encode('utf-8')
REGISTRATION_FEE = Decimal(CONFIG.get('registration_fee') or '150').quantize(Decimal('0.01'))


def get_conn():
    """每個請求一條連線；連線建立後設定 utf8mb4 與台灣時區（計劃書 4.7）"""
    if 'db' not in g:
        g.db = pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS,
                               database=DB_NAME, charset='utf8mb4', autocommit=True,
                               init_command="SET time_zone = '+08:00'",
                               cursorclass=pymysql.cursors.DictCursor)
    return g.db


@app.teardown_appcontext
def close_conn(_exc):
    db = g.pop('db', None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass


def q(sql, params=()):
    """執行 SQL（一律用參數，防 SQL 注入），回傳 cursor"""
    cur = get_conn().cursor()
    cur.execute(sql, params)
    return cur


def fetch(sql, params=()):
    return q(sql, params).fetchone()


def fetch_all(sql, params=()):
    return list(q(sql, params).fetchall())


def fetch_value(sql, params=()):
    row = q(sql, params).fetchone()
    return None if row is None else next(iter(row.values()))


@contextmanager
def transaction():
    """交易：區塊內全部成功才 commit，任何例外（含業務錯誤）都 rollback"""
    db = get_conn()
    db.begin()
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


# ---------- 時間 ----------
CLOCK = None            # 測試時可直接指定 datetime，固定「現在時間」
if os.environ.get('CLINIC_NOW'):
    CLOCK = datetime.strptime(os.environ['CLINIC_NOW'], '%Y-%m-%d %H:%M:%S')


def now_tw():
    """台灣時間（不帶時區資訊，與資料庫 DATETIME 一致）"""
    if CLOCK is not None:
        return CLOCK
    return datetime.now(TW).replace(tzinfo=None, microsecond=0)


def today_tw():
    return now_tw().date()


def session_end(schedule_date, period):
    return datetime.combine(schedule_date, SESSION_HOURS[period][1])


def is_ended(s):
    """門診已結束：現在時間超過該時段結束時間"""
    return now_tw() > session_end(s['schedule_date'], s['session_period'])


# ==============================================================================
# 三、回應與錯誤（計劃書 6.1、6.2：錯誤一律 {code, message}）
# ==============================================================================
class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def fail(status, code, message):
    raise ApiError(status, code, message)


def bad(message):
    fail(400, 'VALIDATION_ERROR', message)


def forbidden(message='沒有權限存取此資料'):
    fail(403, 'FORBIDDEN', message)


def not_found(message='資料不存在'):
    fail(404, 'NOT_FOUND', message)


def conflict(code, message):
    fail(409, code, message)


def money(v):
    """金額以字串回傳兩位小數，例如 "150.00"（計劃書 6.1）"""
    return str(Decimal(v or 0).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def _json_default(v):
    if isinstance(v, datetime):
        return v.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return money(v)
    raise TypeError(type(v).__name__)


def ok(data, status=200):
    return Response(json.dumps(data, ensure_ascii=False, default=_json_default),
                    status=status, mimetype='application/json')


def listing(rows, total=None, page=None, per_page=None):
    """列表回應 {"data": [...], "total": n}；有分頁時另附 page、per_page"""
    data = {'data': rows, 'total': len(rows) if total is None else int(total)}
    if page is not None:
        data['page'], data['per_page'] = page, per_page
    return ok(data)


@app.after_request
def cors_headers(resp):
    # 本機開發時前端（Vite）與後端不同 port，需要 CORS；正式環境同一個 CloudFront 網域
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    return resp


@app.errorhandler(ApiError)
def handle_api_error(e):
    return ok({'code': e.code, 'message': e.message}, e.status)


# 資料庫唯一約束衝突 → 對應的 409（計劃書 6.2 最後一段）
UNIQUE_CODES = {
    'uq_users_email': ('EMAIL_EXISTS', '此 email 已被使用'),
    'uq_schedules_doctor_date_session': ('SCHEDULE_CONFLICT', '此醫師在同一天同一時段已有門診'),
    'uq_patient_profiles_id_number': ('ID_NUMBER_EXISTS', '此身分證號已建檔'),
    'uq_medical_records_appt': ('RECORD_EXISTS', '此掛號已有看診紀錄，請改用 PUT 修改'),
}


@app.errorhandler(pymysql.err.IntegrityError)
def handle_integrity(e):
    msg = str(e.args[1]) if len(e.args) > 1 else str(e)
    for key, (code, text) in UNIQUE_CODES.items():
        if key in msg:
            return ok({'code': code, 'message': text}, 409)
    if e.args and e.args[0] == 1451:
        return ok({'code': 'IN_USE', 'message': '仍有關聯資料，不能刪除'}, 409)
    return ok({'code': 'VALIDATION_ERROR', 'message': '資料不符合資料庫限制：%s' % msg}, 400)


@app.errorhandler(Exception)
def handle_any(e):
    if isinstance(e, HTTPException):
        if e.code == 404:
            return ok({'code': 'NOT_FOUND', 'message': '找不到此端點'}, 404)
        if e.code == 405:
            return ok({'code': 'METHOD_NOT_ALLOWED', 'message': '此端點不支援這個 HTTP 方法'}, 405)
        return ok({'code': 'VALIDATION_ERROR', 'message': e.description}, e.code)
    app.logger.exception(e)
    return ok({'code': 'SERVER_ERROR', 'message': '伺服器內部錯誤：%s' % e}, 500)


# ==============================================================================
# 四、輸入檢查
# ==============================================================================
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
PHONE_RE = re.compile(r'^\+?[0-9]{8,15}$')
ID_NUMBER_RE = re.compile(r'^[A-Z][A-Z0-9][0-9]{8}$')


def body():
    data = request.get_json(silent=True, force=True)
    return data if isinstance(data, dict) else {}


def text(v):
    return '' if v is None else str(v).strip()


def v_text(d, key, label, max_len, required=True):
    v = text(d.get(key))
    if not v:
        if required:
            bad('請輸入%s' % label)
        return None
    if len(v) > max_len:
        bad('%s最多 %d 字' % (label, max_len))
    return v


def v_email(v, required=True):
    v = text(v).lower()
    if not v:
        if required:
            bad('請輸入 email')
        return None
    if len(v) > 191 or not EMAIL_RE.match(v):
        bad('email 格式不正確')
    return v


def v_password(v, label='密碼'):
    v = '' if v is None else str(v)
    if len(v) < 6 or len(v.encode('utf-8')) > 72:
        bad('%s長度需為 6～72 字元' % label)
    return v


def v_phone(v):
    v = text(v).replace('-', '').replace(' ', '')
    if not v:
        return None
    if not PHONE_RE.match(v):
        bad('電話需為 8～15 位數字')
    return v


def v_id_number(v, required=False):
    v = text(v).upper()
    if not v:
        if required:
            bad('請輸入身分證號')
        return None
    if not ID_NUMBER_RE.match(v):
        bad('身分證號格式不正確（1 個英文字母加 9 碼）')
    return v


def v_date(v, label='日期', required=True):
    s = text(v)
    if not s:
        if required:
            bad('請輸入%s' % label)
        return None
    try:
        return datetime.strptime(s, '%Y-%m-%d').date()
    except ValueError:
        bad('%s格式需為 YYYY-MM-DD' % label)


def v_int(v, label, lo=1, hi=2 ** 31 - 1, required=True):
    if v is None or text(v) == '':
        if required:
            bad('請提供%s' % label)
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        bad('%s需為整數' % label)
    if isinstance(v, bool) or n < lo or n > hi:
        bad('%s需介於 %d～%d' % (label, lo, hi))
    return n


def v_choice(v, label, choices, required=True):
    s = text(v)
    if not s:
        if required:
            bad('請提供%s' % label)
        return None
    if s not in choices:
        bad('%s需為 %s 其中之一' % (label, ' / '.join(choices)))
    return s


def v_flag(v, label):
    if v in (0, 1, '0', '1', True, False):
        return 1 if v in (1, '1', True) else 0
    bad('%s需為 0 或 1' % label)


def v_price(v, label='價格'):
    try:
        p = Decimal(str(v)).quantize(Decimal('0.01'))
    except Exception:
        bad('%s格式不正確' % label)
    if p < 0 or p > Decimal('99999999.99'):
        bad('%s需大於或等於 0' % label)
    return p


def page_params():
    """後台列表分頁：預設每頁 20 筆（計劃書 3.2 page_params）"""
    page = v_int(request.args.get('page'), 'page', 1, 100000, required=False) or 1
    per_page = v_int(request.args.get('per_page'), 'per_page', 1, 100, required=False) or 20
    return page, per_page, (page - 1) * per_page


def password_hash(pw):
    return bcrypt.hashpw(pw.encode('utf-8'), bcrypt.gensalt(10)).decode('ascii')


def password_verify(pw, hashed):
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(pw.encode('utf-8'), hashed.replace('$2y$', '$2b$', 1).encode('ascii'))
    except (ValueError, TypeError):
        return False


# ==============================================================================
# 五、認證授權層（計劃書 3.2 auth.py、6.4、6.9）
# ------------------------------------------------------------------------------
# 權杖為 HS256 JWT，payload 只有 user_id 與 exp；角色與 is_active 每次從資料庫重讀，
# 所以帳號停用或角色調整會立即生效。
# ==============================================================================
def _b64e(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _b64d(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))


_JWT_HEADER = _b64e(json.dumps({'alg': 'HS256', 'typ': 'JWT'}, separators=(',', ':')).encode())


def _sign(signing_input):
    return _b64e(hmac.new(TOKEN_SECRET, signing_input.encode('ascii'), hashlib.sha256).digest())


def issue_token(user_id):
    payload = _b64e(json.dumps({'user_id': int(user_id), 'exp': int(time.time()) + TOKEN_TTL},
                               separators=(',', ':')).encode())
    signing_input = _JWT_HEADER + '.' + payload
    return signing_input + '.' + _sign(signing_input)


def decode_token(token):
    parts = (token or '').split('.')
    if len(parts) != 3:
        return None
    try:
        header = json.loads(_b64d(parts[0]))
        if header.get('alg') != 'HS256':
            return None
        if not hmac.compare_digest(_sign(parts[0] + '.' + parts[1]), parts[2]):
            return None
        payload = json.loads(_b64d(parts[1]))
    except Exception:
        return None
    if not isinstance(payload, dict) or not payload.get('user_id'):
        return None
    if int(payload.get('exp', 0)) < int(time.time()):
        return None
    return payload


def require_auth():
    """驗證權杖，回傳目前使用者 {user_id, name, email, role, phone}"""
    auth = request.headers.get('Authorization', '')
    m = re.match(r'^Bearer\s+(.+)$', auth.strip(), re.I)
    payload = decode_token(m.group(1).strip() if m else '')
    if not payload:
        fail(401, 'UNAUTHORIZED', '尚未登入或登入已過期，請重新登入')
    user = fetch('SELECT user_id, name, email, role, phone, is_active FROM users WHERE user_id = %s',
                 (int(payload['user_id']),))
    if not user:
        fail(401, 'UNAUTHORIZED', '帳號不存在，請重新登入')
    if not user['is_active']:
        fail(403, 'ACCOUNT_DISABLED', '此帳號已被停用，請聯繫診所')
    user.pop('is_active')
    return user


def require_role(*roles):
    user = require_auth()
    if user['role'] not in roles:
        forbidden('此功能限 %s 使用' % ' / '.join(roles))
    return user


def my_patient_id(me):
    pid = fetch_value('SELECT patient_id FROM patient_profiles WHERE user_id = %s', (me['user_id'],))
    if pid is None:
        forbidden('此帳號沒有病患資料')
    return pid


def my_doctor_id(me):
    did = fetch_value('SELECT doctor_id FROM doctors WHERE user_id = %s', (me['user_id'],))
    if did is None:
        forbidden('此帳號沒有醫師資料')
    return did


# ==============================================================================
# 六、業務邏輯層（計劃書 3.2 services/、6.5、6.6）
# ==============================================================================
# ---------- 6.5 掛號狀態轉換表：(目前狀態, 新狀態, 執行角色) ----------
APPT_TRANSITIONS = [
    ('booked',          'cancelled',       'patient'),   # 病患取消（門診日前一天 23:59 前）
    ('booked',          'cancelled',       'counter'),   # 櫃檯代為取消（門診結束前）
    ('booked',          'cancelled',       'admin'),     # 停診批次取消
    ('checked_in',      'cancelled',       'admin'),     # 停診批次取消
    ('booked',          'checked_in',      'counter'),   # 報到（限當日門診）
    ('booked',          'no_show',         'counter'),   # 門診結束後仍未報到
    ('checked_in',      'in_consultation', 'doctor'),    # 叫號
    ('checked_in',      'no_show',         'counter'),   # 報到後離開
    ('checked_in',      'no_show',         'doctor'),
    ('in_consultation', 'no_show',         'doctor'),    # 叫號後未進診間
    ('in_consultation', 'completed',       'doctor'),    # 看診完成
    ('no_show',         'checked_in',      'counter'),   # 過號補報到
]
TS_COLUMN = {'checked_in': 'checked_in_at', 'in_consultation': 'called_at',
             'completed': 'completed_at', 'cancelled': 'cancelled_at'}


def allowed_from(role, new_status):
    return [f for f, t, r in APPT_TRANSITIONS if t == new_status and r == role]


def transition(appt, role, new_status):
    """
    執行一次狀態轉換：UPDATE ... WHERE appt_id = ? AND status IN (允許的舊狀態)，
    影響 0 筆就回 INVALID_STATUS。必須在 transaction() 內呼叫。回傳寫入的時間。
    """
    froms = allowed_from(role, new_status)
    if appt['status'] not in froms:
        conflict('INVALID_STATUS', '此掛號目前為「%s」，不能改為「%s」'
                 % (STATUS_LABELS[appt['status']], STATUS_LABELS[new_status]))
    now = now_tw()
    col = TS_COLUMN.get(new_status)
    sets, params = 'status = %s', [new_status]
    if col:
        sets += ', %s = %%s' % col
        params.append(now)
    params += [appt['appt_id'], tuple(froms)]
    if q('UPDATE appointments SET ' + sets + ' WHERE appt_id = %s AND status IN %s',
         tuple(params)).rowcount == 0:
        conflict('INVALID_STATUS', '掛號狀態已變更，請重新整理')
    appt['status'] = new_status
    return now


def load_appt(appt_id, lock=True):
    """讀一筆掛號與其門診（交易內加 FOR UPDATE 鎖住）"""
    return fetch(
        'SELECT a.appt_id, a.patient_id, a.schedule_id, a.queue_no, a.status, a.source, '
        '       a.created_at, a.checked_in_at, a.called_at, a.completed_at, a.cancelled_at, '
        '       s.schedule_date, s.session_period, s.doctor_id, s.is_active, p.user_id AS patient_user_id '
        'FROM appointments a '
        'JOIN schedules s ON s.schedule_id = a.schedule_id '
        'JOIN patient_profiles p ON p.patient_id = a.patient_id '
        'WHERE a.appt_id = %s' + (' FOR UPDATE' if lock else ''), (appt_id,))


def notify(user_id, message):
    q('INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (%s, %s, 0, %s)',
      (user_id, message, now_tw()))


SESSION_LABELS = {'morning': '早診', 'afternoon': '午診', 'evening': '晚診'}


def book_appointment(schedule_id, patient_id, source):
    """
    6.6 掛號交易（線上與現場共用）：
      1. BEGIN；第一個查詢就鎖住門診（FOR UPDATE）
      2. 停診或已結束 → SCHEDULE_CLOSED
      3. 已有未取消的掛號 → DUPLICATE_BOOKING
      4. 未取消掛號數 ≥ quota → SCHEDULE_FULL
      5. queue_no = MAX + 1，INSERT，COMMIT
    兩人同時搶最後一個名額時，第二人會在步驟 1 等待，之後在步驟 4 被擋下。
    """
    with transaction():
        s = fetch('SELECT schedule_id, schedule_date, session_period, quota, is_active '
                  'FROM schedules WHERE schedule_id = %s FOR UPDATE', (schedule_id,))
        if not s:
            not_found('門診不存在')
        if not s['is_active'] or is_ended(s):
            conflict('SCHEDULE_CLOSED', '此門診已停診或已結束')
        if fetch("SELECT 1 FROM appointments WHERE schedule_id = %s AND patient_id = %s "
                 "AND status <> 'cancelled' LIMIT 1", (schedule_id, patient_id)):
            conflict('DUPLICATE_BOOKING', '您已經掛過這個門診')
        used = fetch_value("SELECT COUNT(*) FROM appointments WHERE schedule_id = %s "
                           "AND status <> 'cancelled'", (schedule_id,))
        if used >= s['quota']:
            conflict('SCHEDULE_FULL', '此門診名額已滿')
        queue_no = fetch_value('SELECT COALESCE(MAX(queue_no), 0) + 1 FROM appointments '
                               'WHERE schedule_id = %s', (schedule_id,))
        now = now_tw()
        appt_id = q("INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source, created_at) "
                    "VALUES (%s, %s, %s, 'booked', %s, %s)",
                    (patient_id, schedule_id, queue_no, source, now)).lastrowid
    return {'appt_id': appt_id, 'schedule_id': schedule_id, 'queue_no': int(queue_no),
            'status': 'booked', 'created_at': now}


def drug_fee(appt_id):
    v = fetch_value('SELECT COALESCE(SUM(pr.unit_price * pr.days), 0) FROM prescriptions pr '
                    'JOIN medical_records r ON r.record_id = pr.record_id WHERE r.appt_id = %s', (appt_id,))
    return Decimal(v or 0).quantize(Decimal('0.01'))


def calc_payment(appt_id):
    """應收金額 = 掛號費（db.ini registration_fee）+ Σ(unit_price × days)"""
    return REGISTRATION_FEE + drug_fee(appt_id)


def recalc_payment(appt_id):
    """處方變動時，若尚未繳費就重算金額"""
    q("UPDATE payments SET amount = %s WHERE appt_id = %s AND status = 'unpaid'",
      (calc_payment(appt_id), appt_id))


# ---------- 回應組裝 ----------
SCHEDULE_SELECT = (
    "SELECT s.schedule_id, s.schedule_date, s.session_period, s.quota, s.is_active, "
    "       d.doctor_id, du.name AS doctor_name, d.title, dp.dept_id, dp.name AS dept_name, "
    "       qs.current_no, "
    "       (SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
    "          AND a.status <> 'cancelled') AS booked_count, "
    "       (SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
    "          AND a.checked_in_at IS NOT NULL) AS checked_in_count, "
    "       (SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
    "          AND a.status = 'checked_in') AS waiting "
    "FROM schedules s "
    "JOIN doctors d      ON d.doctor_id = s.doctor_id "
    "JOIN users du       ON du.user_id = d.user_id "
    "JOIN departments dp ON dp.dept_id = d.dept_id "
    "LEFT JOIN queue_status qs ON qs.schedule_id = s.schedule_id ")
SCHEDULE_ORDER = (" ORDER BY s.schedule_date, FIELD(s.session_period, 'morning', 'afternoon', 'evening'), "
                  "dp.dept_id, du.name")


def shape_schedule(r, staff=False):
    out = {
        'schedule_id': r['schedule_id'], 'schedule_date': r['schedule_date'],
        'session_period': r['session_period'], 'quota': r['quota'],
        'remaining': max(0, int(r['quota']) - int(r['booked_count'])),
        'doctor': {'doctor_id': r['doctor_id'], 'name': r['doctor_name'], 'title': r['title']},
        'department': {'dept_id': r['dept_id'], 'name': r['dept_name']},
    }
    if staff:
        out.update({'is_active': r['is_active'], 'is_ended': is_ended(r),
                    'booked_count': int(r['booked_count']), 'checked_in_count': int(r['checked_in_count']),
                    'waiting': int(r['waiting']), 'current_no': r['current_no']})
    return out


APPT_SELECT = (
    "SELECT a.appt_id, a.queue_no, a.status, a.source, a.created_at, a.checked_in_at, a.called_at, "
    "       a.completed_at, a.cancelled_at, "
    "       p.patient_id, pu.name AS patient_name, pu.phone AS patient_phone, "
    "       s.schedule_id, s.schedule_date, s.session_period, s.doctor_id, "
    "       du.name AS doctor_name, dp.name AS dept_name, qs.current_no "
    "FROM appointments a "
    "JOIN patient_profiles p ON p.patient_id = a.patient_id "
    "JOIN users pu       ON pu.user_id = p.user_id "
    "JOIN schedules s    ON s.schedule_id = a.schedule_id "
    "JOIN doctors d      ON d.doctor_id = s.doctor_id "
    "JOIN users du       ON du.user_id = d.user_id "
    "JOIN departments dp ON dp.dept_id = d.dept_id "
    "LEFT JOIN queue_status qs ON qs.schedule_id = s.schedule_id ")


def shape_appt_schedule(r):
    return {'schedule_id': r['schedule_id'], 'schedule_date': r['schedule_date'],
            'session_period': r['session_period'], 'doctor': {'name': r['doctor_name']},
            'department': {'name': r['dept_name']}}


def record_detail(record_id):
    r = fetch("SELECT r.record_id, r.appt_id, r.diagnosis, r.notes, r.created_at, r.updated_at, "
              "       a.patient_id, s.schedule_date, s.session_period, s.doctor_id, "
              "       du.name AS doctor_name, dp.name AS dept_name "
              "FROM medical_records r "
              "JOIN appointments a ON a.appt_id = r.appt_id "
              "JOIN schedules s    ON s.schedule_id = a.schedule_id "
              "JOIN doctors d      ON d.doctor_id = s.doctor_id "
              "JOIN users du       ON du.user_id = d.user_id "
              "JOIN departments dp ON dp.dept_id = d.dept_id "
              "WHERE r.record_id = %s", (record_id,))
    if not r:
        return None
    items = fetch_all("SELECT pr.medicine_id, m.name, m.unit, pr.dosage, pr.days, pr.unit_price "
                      "FROM prescriptions pr JOIN medicines m ON m.medicine_id = pr.medicine_id "
                      "WHERE pr.record_id = %s ORDER BY m.name", (record_id,))
    return {
        'record_id': r['record_id'], 'appt_id': r['appt_id'], 'patient_id': r['patient_id'],
        'diagnosis': r['diagnosis'], 'notes': r['notes'],
        'created_at': r['created_at'], 'updated_at': r['updated_at'],
        'schedule': {'schedule_date': r['schedule_date'], 'session_period': r['session_period'],
                     'doctor': {'name': r['doctor_name']}, 'department': {'name': r['dept_name']}},
        'prescriptions': [{'medicine_id': i['medicine_id'], 'name': i['name'], 'unit': i['unit'],
                           'dosage': i['dosage'], 'days': i['days'], 'unit_price': i['unit_price']}
                          for i in items],
        '_doctor_id': r['doctor_id'],
    }


def public_record(rec):
    rec.pop('_doctor_id', None)
    return rec


def parse_prescriptions(items):
    """驗證處方明細並帶入藥品目前單價；停用藥品不能開立"""
    if items is None:
        return []
    if not isinstance(items, list):
        bad('prescriptions 需為陣列')
    parsed, seen = [], set()
    for i, it in enumerate(items, 1):
        if not isinstance(it, dict):
            bad('第 %d 筆處方格式錯誤' % i)
        mid = v_int(it.get('medicine_id'), '第 %d 筆處方的 medicine_id' % i)
        if mid in seen:
            bad('同一張處方同一種藥只能列一次')
        seen.add(mid)
        dosage = v_text(it, 'dosage', '第 %d 筆處方的用法用量' % i, 255)
        days = v_int(it.get('days'), '第 %d 筆處方的天數' % i, 1, 365)
        parsed.append({'medicine_id': mid, 'dosage': dosage, 'days': days})
    if parsed:
        meds = {m['medicine_id']: m for m in fetch_all(
            'SELECT medicine_id, price, is_active FROM medicines WHERE medicine_id IN %s',
            (tuple(seen),))}
        for p in parsed:
            m = meds.get(p['medicine_id'])
            if not m:
                bad('藥品 %d 不存在' % p['medicine_id'])
            if not m['is_active']:
                bad('藥品 %d 已停用，不能開立' % p['medicine_id'])
            p['unit_price'] = m['price']
    return parsed


def write_prescriptions(record_id, items):
    for p in items:
        q('INSERT INTO prescriptions (record_id, medicine_id, dosage, days, unit_price) '
          'VALUES (%s, %s, %s, %s, %s)', (record_id, p['medicine_id'], p['dosage'], p['days'], p['unit_price']))


# ==============================================================================
# 七、路由層：共通（/auth）
# ==============================================================================
@app.route('/api', methods=['GET'])
@app.route('/api/', methods=['GET'])
def api_root():
    return ok({'status': 'ok', 'service': '診所線上掛號與候診系統 API', 'time': now_tw()})


@app.route('/api/auth/register', methods=['POST'])
def auth_register():
    """
    病患註冊並建立 patient_profiles。
    身分證號已由櫃檯建檔、尚未綁定 email，且生日相符 → 綁定到既有帳號（計劃書 4.6）。
    """
    d = body()
    name = v_text(d, 'name', '姓名', 100)
    email = v_email(d.get('email'))
    pw = v_password(d.get('password'))
    phone = v_phone(d.get('phone'))
    id_number = v_id_number(d.get('id_number'))
    birthday = v_date(d.get('birthday'), '生日', required=bool(id_number))
    if birthday and birthday > today_tw():
        bad('生日不能是未來的日期')
    gender = v_choice(d.get('gender'), '性別', GENDERS, required=False)

    with transaction():
        if fetch('SELECT 1 FROM users WHERE email = %s', (email,)):
            conflict('EMAIL_EXISTS', '此 email 已被使用')
        if id_number:
            prof = fetch('SELECT p.patient_id, p.user_id, p.birthday, u.email FROM patient_profiles p '
                         'JOIN users u ON u.user_id = p.user_id WHERE p.id_number = %s FOR UPDATE',
                         (id_number,))
            if prof:
                if prof['email'] is not None or prof['birthday'] != birthday:
                    conflict('ID_NUMBER_EXISTS', '此身分證號已綁定其他帳號，或生日與建檔資料不符')
                # 綁定現場建檔的帳號：補上 email 與密碼，即可登入
                q('UPDATE users SET name = %s, email = %s, password_hash = %s, phone = COALESCE(%s, phone) '
                  'WHERE user_id = %s', (name, email, password_hash(pw), phone, prof['user_id']))
                if gender:
                    q('UPDATE patient_profiles SET gender = %s WHERE patient_id = %s', (gender, prof['patient_id']))
                return ok({'user_id': prof['user_id'], 'patient_id': prof['patient_id'], 'bound': True}, 201)
        uid = q("INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) "
                "VALUES (%s, %s, %s, 'patient', %s, 1, %s)",
                (name, email, password_hash(pw), phone, now_tw())).lastrowid
        pid = q('INSERT INTO patient_profiles (user_id, id_number, birthday, gender) VALUES (%s, %s, %s, %s)',
                (uid, id_number, birthday, gender)).lastrowid
    return ok({'user_id': uid, 'patient_id': pid}, 201)


@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    d = body()
    email = text(d.get('email')).lower()
    pw = '' if d.get('password') is None else str(d.get('password'))
    if not email or not pw:
        bad('請輸入 email 與密碼')
    user = fetch('SELECT user_id, name, role, is_active, password_hash FROM users WHERE email = %s', (email,))
    if not user or not password_verify(pw, user['password_hash']):
        fail(401, 'INVALID_CREDENTIALS', '帳號或密碼錯誤')
    if not user['is_active']:
        fail(403, 'ACCOUNT_DISABLED', '此帳號已被停用，請聯繫診所')
    return ok({'token': issue_token(user['user_id']), 'role': user['role'],
               'user': {'user_id': user['user_id'], 'name': user['name']}})


@app.route('/api/auth/me', methods=['GET'])
def auth_me():
    me = require_auth()
    if me['role'] == 'patient':
        me['patient_id'] = fetch_value('SELECT patient_id FROM patient_profiles WHERE user_id = %s',
                                       (me['user_id'],))
    elif me['role'] == 'doctor':
        doc = fetch('SELECT d.doctor_id, d.title, dp.dept_id, dp.name FROM doctors d '
                    'JOIN departments dp ON dp.dept_id = d.dept_id WHERE d.user_id = %s', (me['user_id'],))
        if doc:
            me['doctor'] = {'doctor_id': doc['doctor_id'], 'title': doc['title'],
                            'department': {'dept_id': doc['dept_id'], 'name': doc['name']}}
    return ok(me)


@app.route('/api/auth/password', methods=['PUT'])
def auth_password():
    me = require_auth()
    d = body()
    old = '' if d.get('old_password') is None else str(d.get('old_password'))
    new = v_password(d.get('new_password'), '新密碼')
    hashed = fetch_value('SELECT password_hash FROM users WHERE user_id = %s', (me['user_id'],))
    if not password_verify(old, hashed):
        fail(401, 'INVALID_CREDENTIALS', '舊密碼不正確')
    q('UPDATE users SET password_hash = %s WHERE user_id = %s', (password_hash(new), me['user_id']))
    return ok({'message': '密碼已更新'})


# ==============================================================================
# 八、路由層：公開查詢
# ==============================================================================
@app.route('/api/departments', methods=['GET'])
def list_departments():
    return listing(fetch_all('SELECT dept_id, name, description FROM departments ORDER BY dept_id'))


@app.route('/api/doctors', methods=['GET'])
def list_public_doctors():
    where, params = ['u.is_active = 1'], []
    if request.args.get('dept_id'):
        where.append('d.dept_id = %s')
        params.append(v_int(request.args['dept_id'], 'dept_id'))
    rows = fetch_all('SELECT d.doctor_id, u.name, d.title, dp.dept_id, dp.name AS dept_name '
                     'FROM doctors d JOIN users u ON u.user_id = d.user_id '
                     'JOIN departments dp ON dp.dept_id = d.dept_id WHERE ' + ' AND '.join(where) +
                     ' ORDER BY dp.dept_id, u.name', tuple(params))
    return listing([{'doctor_id': r['doctor_id'], 'name': r['name'], 'title': r['title'],
                     'department': {'dept_id': r['dept_id'], 'name': r['dept_name']}} for r in rows])


@app.route('/api/schedules', methods=['GET'])
def list_public_schedules():
    """開放中、未結束的門診與剩餘名額；未指定 date 時為今天起 7 天"""
    where, params = ['s.is_active = 1'], []
    if request.args.get('date'):
        where.append('s.schedule_date = %s')
        params.append(v_date(request.args['date']))
    else:
        where.append('s.schedule_date BETWEEN %s AND %s')
        params += [today_tw(), today_tw() + timedelta(days=6)]
    if request.args.get('dept_id'):
        where.append('dp.dept_id = %s')
        params.append(v_int(request.args['dept_id'], 'dept_id'))
    if request.args.get('doctor_id'):
        where.append('d.doctor_id = %s')
        params.append(v_int(request.args['doctor_id'], 'doctor_id'))
    rows = fetch_all(SCHEDULE_SELECT + 'WHERE ' + ' AND '.join(where) + SCHEDULE_ORDER, tuple(params))
    return listing([shape_schedule(r) for r in rows if not is_ended(r)])


@app.route('/api/queue/<int:schedule_id>', methods=['GET'])
def queue_progress(schedule_id):
    s = fetch('SELECT s.schedule_id, qs.current_no, '
              "(SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
              " AND a.status = 'checked_in') AS waiting "
              'FROM schedules s LEFT JOIN queue_status qs ON qs.schedule_id = s.schedule_id '
              'WHERE s.schedule_id = %s', (schedule_id,))
    if not s:
        not_found('門診不存在')
    return ok({'schedule_id': s['schedule_id'], 'current_no': s['current_no'], 'waiting': int(s['waiting'])})


# ==============================================================================
# 九、路由層：病患
# ==============================================================================
@app.route('/api/appointments', methods=['POST'])
def create_appointment():
    me = require_role('patient')
    sid = v_int(body().get('schedule_id'), 'schedule_id')
    pid = my_patient_id(me)
    return ok(book_appointment(sid, pid, 'online'), 201)


@app.route('/api/appointments', methods=['GET'])
def my_appointments():
    me = require_role('patient')
    pid = my_patient_id(me)
    where, params = ['a.patient_id = %s'], [pid]
    if request.args.get('status'):
        where.append('a.status = %s')
        params.append(v_choice(request.args['status'], 'status', APPT_STATUSES))
    rows = fetch_all(APPT_SELECT + 'WHERE ' + ' AND '.join(where) +
                     " ORDER BY s.schedule_date DESC, FIELD(s.session_period, 'morning', 'afternoon', 'evening') DESC, "
                     "a.appt_id DESC", tuple(params))
    return listing([{'appt_id': r['appt_id'], 'queue_no': r['queue_no'], 'status': r['status'],
                     'source': r['source'], 'created_at': r['created_at'], 'current_no': r['current_no'],
                     'schedule': shape_appt_schedule(r)} for r in rows])


@app.route('/api/appointments/<int:appt_id>', methods=['GET'])
def appointment_detail(appt_id):
    """候診進度：目前叫號與前方人數（號碼比本人小、狀態為已預約或已報到）"""
    me = require_role('patient')
    pid = my_patient_id(me)
    r = fetch(APPT_SELECT + 'WHERE a.appt_id = %s', (appt_id,))
    if not r:
        not_found('掛號不存在')
    if r['patient_id'] != pid:
        forbidden('這不是您的掛號')
    ahead = fetch_value("SELECT COUNT(*) FROM appointments WHERE schedule_id = %s AND queue_no < %s "
                        "AND status IN ('booked', 'checked_in')", (r['schedule_id'], r['queue_no']))
    return ok({'appt_id': r['appt_id'], 'queue_no': r['queue_no'], 'status': r['status'],
               'source': r['source'], 'created_at': r['created_at'], 'current_no': r['current_no'],
               'ahead': int(ahead), 'schedule': shape_appt_schedule(r)})


@app.route('/api/appointments/<int:appt_id>/cancel', methods=['PUT'])
def cancel_appointment(appt_id):
    me = require_role('patient')
    pid = my_patient_id(me)
    with transaction():
        a = load_appt(appt_id)
        if not a:
            not_found('掛號不存在')
        if a['patient_id'] != pid:
            forbidden('這不是您的掛號')
        if a['status'] == 'booked' and now_tw() >= datetime.combine(a['schedule_date'], dtime(0, 0)):
            conflict('CANCEL_DEADLINE_PASSED', '已超過自行取消期限（門診日前一天 23:59），請洽櫃檯')
        ts = transition(a, 'patient', 'cancelled')
    return ok({'appt_id': appt_id, 'status': 'cancelled', 'cancelled_at': ts})


@app.route('/api/profile', methods=['GET'])
def get_profile():
    me = require_role('patient')
    p = fetch('SELECT u.user_id, p.patient_id, u.name, u.email, u.phone, p.id_number, p.birthday, '
              '       p.gender, p.emergency_contact, p.emergency_phone '
              'FROM users u JOIN patient_profiles p ON p.user_id = u.user_id WHERE u.user_id = %s',
              (me['user_id'],))
    if not p:
        forbidden('此帳號沒有病患資料')
    return ok(p)


@app.route('/api/profile', methods=['PUT'])
def update_profile():
    """可改姓名、電話、生日、性別、緊急聯絡人；email 與身分證號不能自行修改（送了也會忽略）"""
    me = require_role('patient')
    pid = my_patient_id(me)
    d = body()
    with transaction():
        if 'name' in d:
            q('UPDATE users SET name = %s WHERE user_id = %s', (v_text(d, 'name', '姓名', 100), me['user_id']))
        if 'phone' in d:
            q('UPDATE users SET phone = %s WHERE user_id = %s', (v_phone(d['phone']), me['user_id']))
        if 'birthday' in d:
            b = v_date(d['birthday'], '生日', required=False)
            if b and b > today_tw():
                bad('生日不能是未來的日期')
            q('UPDATE patient_profiles SET birthday = %s WHERE patient_id = %s', (b, pid))
        if 'gender' in d:
            q('UPDATE patient_profiles SET gender = %s WHERE patient_id = %s',
              (v_choice(d['gender'], '性別', GENDERS, required=False), pid))
        if 'emergency_contact' in d:
            q('UPDATE patient_profiles SET emergency_contact = %s WHERE patient_id = %s',
              (v_text(d, 'emergency_contact', '緊急聯絡人', 100, required=False), pid))
        if 'emergency_phone' in d:
            q('UPDATE patient_profiles SET emergency_phone = %s WHERE patient_id = %s',
              (v_phone(d['emergency_phone']), pid))
    return get_profile()


@app.route('/api/records', methods=['GET'])
def my_records():
    me = require_role('patient')
    pid = my_patient_id(me)
    ids = fetch_all('SELECT r.record_id FROM medical_records r JOIN appointments a ON a.appt_id = r.appt_id '
                    'WHERE a.patient_id = %s ORDER BY r.created_at DESC', (pid,))
    return listing([public_record(record_detail(i['record_id'])) for i in ids])


@app.route('/api/records/<int:record_id>', methods=['GET'])
def my_record(record_id):
    me = require_role('patient')
    pid = my_patient_id(me)
    rec = record_detail(record_id)
    if not rec:
        not_found('看診紀錄不存在')
    if rec['patient_id'] != pid:
        forbidden('這不是您的看診紀錄')
    return ok(public_record(rec))


@app.route('/api/notifications', methods=['GET'])
def my_notifications():
    me = require_auth()
    rows = fetch_all('SELECT notif_id, message, is_read, created_at FROM notifications WHERE user_id = %s '
                     'ORDER BY created_at DESC, notif_id DESC LIMIT 100', (me['user_id'],))
    data = {'data': rows, 'total': len(rows), 'unread': sum(1 for r in rows if not r['is_read'])}
    return ok(data)


@app.route('/api/notifications/<int:notif_id>/read', methods=['PUT'])
def read_notification(notif_id):
    me = require_auth()
    n = fetch('SELECT user_id FROM notifications WHERE notif_id = %s', (notif_id,))
    if not n:
        not_found('通知不存在')
    if n['user_id'] != me['user_id']:
        forbidden('這不是您的通知')
    q('UPDATE notifications SET is_read = 1 WHERE notif_id = %s', (notif_id,))
    return ok({'notif_id': notif_id, 'is_read': 1})


# ==============================================================================
# 十、路由層：櫃檯
# ==============================================================================
@app.route('/api/staff/patients', methods=['GET'])
def search_patients():
    require_role('counter')
    id_number = text(request.args.get('id_number')).upper()
    phone = re.sub(r'[\s-]', '', text(request.args.get('phone')))
    name = text(request.args.get('name'))
    if not (id_number or phone or name):
        bad('請至少提供身分證號、電話或姓名其中一項')
    where, params = [], []
    if id_number:
        where.append('p.id_number = %s')
        params.append(id_number)
    if phone:
        # 資料庫裡的電話可能帶橫線或空白（例如 0922-111-222），比對前兩邊都去掉
        where.append("REPLACE(REPLACE(u.phone, '-', ''), ' ', '') = %s")
        params.append(phone)
    if name:
        where.append('u.name LIKE %s')
        params.append('%' + name.replace('%', r'\%').replace('_', r'\_') + '%')
    rows = fetch_all('SELECT p.patient_id, u.user_id, u.name, u.phone, p.id_number, p.birthday, p.gender, '
                     '       (u.email IS NOT NULL) AS has_account '
                     'FROM patient_profiles p JOIN users u ON u.user_id = p.user_id '
                     'WHERE ' + ' AND '.join(where) + ' ORDER BY u.name LIMIT 50', tuple(params))
    for r in rows:
        r['has_account'] = bool(r['has_account'])
    return listing(rows)


@app.route('/api/staff/patients', methods=['POST'])
def create_walk_in_patient():
    """現場建檔：email 與密碼為 NULL（不能登入），身分證號與生日必填"""
    require_role('counter')
    d = body()
    name = v_text(d, 'name', '姓名', 100)
    id_number = v_id_number(d.get('id_number'), required=True)
    birthday = v_date(d.get('birthday'), '生日')
    if birthday > today_tw():
        bad('生日不能是未來的日期')
    phone = v_phone(d.get('phone'))
    gender = v_choice(d.get('gender'), '性別', GENDERS, required=False)
    with transaction():
        if fetch('SELECT 1 FROM patient_profiles WHERE id_number = %s', (id_number,)):
            conflict('ID_NUMBER_EXISTS', '此身分證號已建檔，請直接查詢')
        uid = q("INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) "
                "VALUES (%s, NULL, NULL, 'patient', %s, 1, %s)", (name, phone, now_tw())).lastrowid
        pid = q('INSERT INTO patient_profiles (user_id, id_number, birthday, gender) VALUES (%s, %s, %s, %s)',
                (uid, id_number, birthday, gender)).lastrowid
    return ok({'patient_id': pid, 'user_id': uid, 'name': name, 'phone': phone, 'id_number': id_number}, 201)


@app.route('/api/staff/appointments', methods=['GET'])
def staff_appointments():
    """掛號名單：櫃檯看全部；醫師只看自己的門診。未指定門診與日期時為今天。"""
    me = require_role('counter', 'doctor')
    page, per_page, offset = page_params()
    where, params = [], []
    if request.args.get('schedule_id'):
        where.append('a.schedule_id = %s')
        params.append(v_int(request.args['schedule_id'], 'schedule_id'))
    if request.args.get('date') or not request.args.get('schedule_id'):
        where.append('s.schedule_date = %s')
        params.append(v_date(request.args.get('date')) if request.args.get('date') else today_tw())
    if request.args.get('status'):
        where.append('a.status = %s')
        params.append(v_choice(request.args['status'], 'status', APPT_STATUSES))
    if me['role'] == 'doctor':
        where.append('s.doctor_id = %s')
        params.append(my_doctor_id(me))
    cond = ' WHERE ' + ' AND '.join(where)
    total = fetch_value('SELECT COUNT(*) FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id'
                        + cond, tuple(params))
    rows = fetch_all(APPT_SELECT + cond +
                     " ORDER BY s.schedule_date, FIELD(s.session_period, 'morning', 'afternoon', 'evening'), "
                     "s.schedule_id, a.queue_no LIMIT %s OFFSET %s", tuple(params) + (per_page, offset))
    data = [{'appt_id': r['appt_id'], 'queue_no': r['queue_no'], 'status': r['status'], 'source': r['source'],
             'created_at': r['created_at'], 'checked_in_at': r['checked_in_at'], 'called_at': r['called_at'],
             'completed_at': r['completed_at'],
             'patient': {'patient_id': r['patient_id'], 'name': r['patient_name'], 'phone': r['patient_phone']},
             'schedule': shape_appt_schedule(r)} for r in rows]
    return listing(data, total, page, per_page)


@app.route('/api/staff/appointments', methods=['POST'])
def walk_in_appointment():
    """現場掛號（source = counter），流程與線上掛號相同"""
    require_role('counter')
    d = body()
    sid = v_int(d.get('schedule_id'), 'schedule_id')
    pid = v_int(d.get('patient_id'), 'patient_id')
    if not fetch('SELECT 1 FROM patient_profiles WHERE patient_id = %s', (pid,)):
        not_found('病患不存在，請先建檔')
    return ok(book_appointment(sid, pid, 'counter'), 201)


@app.route('/api/staff/appointments/<int:appt_id>/check-in', methods=['PUT'])
def check_in(appt_id):
    """報到；未到診者可補報到（限當日、門診未結束），保留原號"""
    require_role('counter')
    with transaction():
        a = load_appt(appt_id)
        if not a:
            not_found('掛號不存在')
        if a['schedule_date'] != today_tw():
            conflict('NOT_TODAY', '只能替今天的門診報到')
        if not a['is_active'] or is_ended(a):
            conflict('SCHEDULE_CLOSED', '此門診已停診或已結束')
        ts = transition(a, 'counter', 'checked_in')
    return ok({'appt_id': appt_id, 'status': 'checked_in', 'checked_in_at': ts})


@app.route('/api/staff/appointments/<int:appt_id>/cancel', methods=['PUT'])
def counter_cancel(appt_id):
    """櫃檯代為取消：不受病患取消期限限制，但門診結束後不能取消"""
    require_role('counter')
    with transaction():
        a = load_appt(appt_id)
        if not a:
            not_found('掛號不存在')
        if is_ended(a):
            conflict('SCHEDULE_CLOSED', '門診已結束，不能取消')
        ts = transition(a, 'counter', 'cancelled')
    return ok({'appt_id': appt_id, 'status': 'cancelled', 'cancelled_at': ts})


@app.route('/api/staff/appointments/<int:appt_id>/no-show', methods=['PUT'])
def mark_no_show(appt_id):
    me = require_role('counter', 'doctor')
    with transaction():
        a = load_appt(appt_id)
        if not a:
            not_found('掛號不存在')
        if me['role'] == 'doctor' and a['doctor_id'] != my_doctor_id(me):
            forbidden('這不是您的門診病患')
        if me['role'] == 'counter' and a['status'] == 'booked' and not is_ended(a):
            conflict('SCHEDULE_NOT_ENDED', '門診尚未結束，不能把未報到的掛號標記為未到診')
        transition(a, me['role'], 'no_show')
    return ok({'appt_id': appt_id, 'status': 'no_show'})


@app.route('/api/staff/payments', methods=['GET'])
def list_payments():
    require_role('counter')
    page, per_page, offset = page_params()
    where, params = [], []
    if request.args.get('status'):
        where.append('pay.status = %s')
        params.append(v_choice(request.args['status'], 'status', PAYMENT_STATUSES))
    if request.args.get('date'):
        where.append('s.schedule_date = %s')
        params.append(v_date(request.args['date']))
    cond = (' WHERE ' + ' AND '.join(where)) if where else ''
    base = ('FROM payments pay '
            'JOIN appointments a ON a.appt_id = pay.appt_id '
            'JOIN patient_profiles p ON p.patient_id = a.patient_id '
            'JOIN users pu ON pu.user_id = p.user_id '
            'JOIN schedules s ON s.schedule_id = a.schedule_id '
            'JOIN doctors d ON d.doctor_id = s.doctor_id '
            'JOIN departments dp ON dp.dept_id = d.dept_id ')
    total = fetch_value('SELECT COUNT(*) ' + base + cond, tuple(params))
    rows = fetch_all('SELECT pay.payment_id, pay.appt_id, pay.amount, pay.status, pay.method, pay.paid_at, '
                     '       pu.name AS patient_name, a.queue_no, s.schedule_date, s.session_period, '
                     '       dp.name AS dept_name ' + base + cond +
                     " ORDER BY FIELD(pay.status, 'unpaid', 'paid'), s.schedule_date DESC, pay.payment_id "
                     'LIMIT %s OFFSET %s', tuple(params) + (per_page, offset))
    data = []
    for r in rows:
        df = drug_fee(r['appt_id'])
        data.append({'payment_id': r['payment_id'], 'appt_id': r['appt_id'], 'queue_no': r['queue_no'],
                     'patient': {'name': r['patient_name']},
                     'schedule': {'schedule_date': r['schedule_date'], 'session_period': r['session_period'],
                                  'department': {'name': r['dept_name']}},
                     'registration_fee': money(Decimal(r['amount']) - df), 'drug_fee': money(df),
                     'amount': money(r['amount']), 'status': r['status'], 'method': r['method'],
                     'paid_at': r['paid_at']})
    return listing(data, total, page, per_page)


@app.route('/api/staff/payments/<int:payment_id>', methods=['PUT'])
def collect_payment(payment_id):
    """收費：前端只送付款方式，金額由後端決定"""
    require_role('counter')
    method = v_choice(body().get('method'), '付款方式', PAYMENT_METHODS)
    with transaction():
        pay = fetch('SELECT payment_id, status FROM payments WHERE payment_id = %s FOR UPDATE', (payment_id,))
        if not pay:
            not_found('繳費紀錄不存在')
        now = now_tw()
        if q("UPDATE payments SET status = 'paid', method = %s, paid_at = %s "
             "WHERE payment_id = %s AND status = 'unpaid'", (method, now, payment_id)).rowcount == 0:
            conflict('ALREADY_PAID', '此筆已繳費')
    return ok({'payment_id': payment_id, 'status': 'paid', 'method': method, 'paid_at': now})


# ==============================================================================
# 十一、路由層：醫師
# ==============================================================================
@app.route('/api/staff/my-schedules', methods=['GET'])
def my_schedules():
    """醫師自己的門診；可用 date 或 from、to 篩選，預設今天起 7 天"""
    me = require_role('doctor')
    did = my_doctor_id(me)
    where, params = ['s.doctor_id = %s'], [did]
    if request.args.get('date'):
        where.append('s.schedule_date = %s')
        params.append(v_date(request.args['date']))
    else:
        start = v_date(request.args.get('from'), 'from', required=False) or today_tw()
        end = v_date(request.args.get('to'), 'to', required=False) or start + timedelta(days=6)
        where.append('s.schedule_date BETWEEN %s AND %s')
        params += [start, end]
    rows = fetch_all(SCHEDULE_SELECT + 'WHERE ' + ' AND '.join(where) + SCHEDULE_ORDER, tuple(params))
    return listing([shape_schedule(r, staff=True) for r in rows])


@app.route('/api/staff/queue/<int:schedule_id>/next', methods=['POST'])
def call_next(schedule_id):
    """
    6.6 叫號：鎖門診 → 檢查本人與今天 → 不能有人看診中 → 取已報到中號碼最小者
            → 改為看診中、寫 called_at、更新 queue_status → 通知候診順序第 3 位
    """
    me = require_role('doctor')
    did = my_doctor_id(me)
    with transaction():
        s = fetch('SELECT schedule_id, doctor_id, schedule_date, session_period FROM schedules '
                  'WHERE schedule_id = %s FOR UPDATE', (schedule_id,))
        if not s:
            not_found('門診不存在')
        if s['doctor_id'] != did:
            forbidden('這不是您的門診')
        if s['schedule_date'] != today_tw():
            conflict('NOT_TODAY', '只能替今天的門診叫號')
        if fetch("SELECT 1 FROM appointments WHERE schedule_id = %s AND status = 'in_consultation' LIMIT 1",
                 (schedule_id,)):
            conflict('CONSULTATION_IN_PROGRESS', '還有病患在看診中，請先標記完成或未到診')
        nxt = fetch("SELECT a.appt_id, a.queue_no, a.status, pu.name AS patient_name "
                    "FROM appointments a JOIN patient_profiles p ON p.patient_id = a.patient_id "
                    "JOIN users pu ON pu.user_id = p.user_id "
                    "WHERE a.schedule_id = %s AND a.status = 'checked_in' "
                    "ORDER BY a.queue_no LIMIT 1 FOR UPDATE", (schedule_id,))
        if not nxt:
            conflict('QUEUE_EMPTY', '目前沒有已報到的病患')
        transition(nxt, 'doctor', 'in_consultation')
        q('INSERT INTO queue_status (schedule_id, current_no, updated_at) VALUES (%s, %s, %s) '
          'ON DUPLICATE KEY UPDATE current_no = VALUES(current_no), updated_at = VALUES(updated_at)',
          (schedule_id, nxt['queue_no'], now_tw()))
        third = fetch("SELECT a.queue_no, p.user_id FROM appointments a "
                      "JOIN patient_profiles p ON p.patient_id = a.patient_id "
                      "WHERE a.schedule_id = %s AND a.queue_no > %s AND a.status IN ('booked', 'checked_in') "
                      "ORDER BY a.queue_no LIMIT 1 OFFSET 2", (schedule_id, nxt['queue_no']))
        if third:
            notify(third['user_id'], '目前叫到 %d 號，您的 %d 號前面還有 2 位，請準備至診間外候診。'
                   % (nxt['queue_no'], third['queue_no']))
    return ok({'appt_id': nxt['appt_id'], 'queue_no': nxt['queue_no'], 'current_no': nxt['queue_no'],
               'patient': {'name': nxt['patient_name']}})


@app.route('/api/staff/appointments/<int:appt_id>/complete', methods=['PUT'])
def complete(appt_id):
    """看診完成：寫 completed_at，並建立 unpaid 繳費紀錄（金額 = 掛號費 + 藥費）"""
    me = require_role('doctor')
    did = my_doctor_id(me)
    with transaction():
        a = load_appt(appt_id)
        if not a:
            not_found('掛號不存在')
        if a['doctor_id'] != did:
            forbidden('這不是您的門診病患')
        ts = transition(a, 'doctor', 'completed')
        q("INSERT INTO payments (appt_id, amount, status) VALUES (%s, %s, 'unpaid') "
          "ON DUPLICATE KEY UPDATE amount = IF(status = 'unpaid', VALUES(amount), amount)",
          (appt_id, calc_payment(appt_id)))
    return ok({'appt_id': appt_id, 'status': 'completed', 'completed_at': ts})


@app.route('/api/staff/records', methods=['GET'])
def patient_history():
    """病患過往病歷：限曾在自己門診掛號的病患"""
    me = require_role('doctor')
    did = my_doctor_id(me)
    pid = v_int(request.args.get('patient_id'), 'patient_id')
    if not fetch('SELECT 1 FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id '
                 'WHERE a.patient_id = %s AND s.doctor_id = %s LIMIT 1', (pid, did)):
        forbidden('此病患未曾在您的門診掛號')
    ids = fetch_all('SELECT r.record_id FROM medical_records r JOIN appointments a ON a.appt_id = r.appt_id '
                    'WHERE a.patient_id = %s ORDER BY r.created_at DESC', (pid,))
    return listing([public_record(record_detail(i['record_id'])) for i in ids])


@app.route('/api/staff/records', methods=['POST'])
def create_record():
    me = require_role('doctor')
    did = my_doctor_id(me)
    d = body()
    appt_id = v_int(d.get('appt_id'), 'appt_id')
    diagnosis = v_text(d, 'diagnosis', '診斷', 65535)
    notes = v_text(d, 'notes', '醫囑', 65535, required=False)
    items = parse_prescriptions(d.get('prescriptions'))
    with transaction():
        a = load_appt(appt_id)
        if not a:
            not_found('掛號不存在')
        if a['doctor_id'] != did:
            forbidden('這不是您的門診病患')
        if a['status'] not in ('in_consultation', 'completed'):
            conflict('INVALID_STATUS', '只有看診中或看診完成的掛號可以建立看診紀錄')
        if fetch('SELECT 1 FROM medical_records WHERE appt_id = %s', (appt_id,)):
            conflict('RECORD_EXISTS', '此掛號已有看診紀錄，請改用 PUT 修改')
        if items and fetch("SELECT 1 FROM payments WHERE appt_id = %s AND status = 'paid' FOR UPDATE", (appt_id,)):
            conflict('ALREADY_PAID', '已繳費，不能再開立處方')
        now = now_tw()
        rid = q('INSERT INTO medical_records (appt_id, diagnosis, notes, created_at, updated_at) '
                'VALUES (%s, %s, %s, %s, %s)', (appt_id, diagnosis, notes, now, now)).lastrowid
        write_prescriptions(rid, items)
        recalc_payment(appt_id)
    return ok(public_record(record_detail(rid)), 201)


@app.route('/api/staff/records/<int:record_id>', methods=['PUT'])
def update_record(record_id):
    """修改看診紀錄；prescriptions 為整份取代，已繳費後不能修改處方"""
    me = require_role('doctor')
    did = my_doctor_id(me)
    d = body()
    with transaction():
        r = fetch('SELECT r.record_id, r.appt_id, s.doctor_id FROM medical_records r '
                  'JOIN appointments a ON a.appt_id = r.appt_id JOIN schedules s ON s.schedule_id = a.schedule_id '
                  'WHERE r.record_id = %s FOR UPDATE', (record_id,))
        if not r:
            not_found('看診紀錄不存在')
        if r['doctor_id'] != did:
            forbidden('這不是您的看診紀錄')
        if 'diagnosis' in d:
            q('UPDATE medical_records SET diagnosis = %s WHERE record_id = %s',
              (v_text(d, 'diagnosis', '診斷', 65535), record_id))
        if 'notes' in d:
            q('UPDATE medical_records SET notes = %s WHERE record_id = %s',
              (v_text(d, 'notes', '醫囑', 65535, required=False), record_id))
        if 'prescriptions' in d:
            items = parse_prescriptions(d.get('prescriptions'))
            if fetch("SELECT 1 FROM payments WHERE appt_id = %s AND status = 'paid' FOR UPDATE", (r['appt_id'],)):
                conflict('ALREADY_PAID', '已繳費，不能再修改處方')
            q('DELETE FROM prescriptions WHERE record_id = %s', (record_id,))
            write_prescriptions(record_id, items)
            recalc_payment(r['appt_id'])
        q('UPDATE medical_records SET updated_at = %s WHERE record_id = %s', (now_tw(), record_id))
    return ok(public_record(record_detail(record_id)))


# ==============================================================================
# 十二、路由層：管理員
# ==============================================================================
# ---------- 科別 ----------
@app.route('/api/staff/departments', methods=['POST'])
def create_department():
    require_role('admin')
    d = body()
    name = v_text(d, 'name', '科別名稱', 100)
    if fetch('SELECT 1 FROM departments WHERE name = %s', (name,)):
        bad('科別名稱「%s」已存在' % name)
    dept_id = q('INSERT INTO departments (name, description) VALUES (%s, %s)',
                (name, v_text(d, 'description', '科別介紹', 65535, required=False))).lastrowid
    return ok({'dept_id': dept_id, 'name': name, 'description': d.get('description')}, 201)


@app.route('/api/staff/departments/<int:dept_id>', methods=['PUT'])
def update_department(dept_id):
    require_role('admin')
    d = body()
    if not fetch('SELECT 1 FROM departments WHERE dept_id = %s', (dept_id,)):
        not_found('科別不存在')
    if 'name' in d:
        name = v_text(d, 'name', '科別名稱', 100)
        if fetch('SELECT 1 FROM departments WHERE name = %s AND dept_id <> %s', (name, dept_id)):
            bad('科別名稱「%s」已存在' % name)
        q('UPDATE departments SET name = %s WHERE dept_id = %s', (name, dept_id))
    if 'description' in d:
        q('UPDATE departments SET description = %s WHERE dept_id = %s',
          (v_text(d, 'description', '科別介紹', 65535, required=False), dept_id))
    return ok(fetch('SELECT dept_id, name, description FROM departments WHERE dept_id = %s', (dept_id,)))


@app.route('/api/staff/departments/<int:dept_id>', methods=['DELETE'])
def delete_department(dept_id):
    require_role('admin')
    if not fetch('SELECT 1 FROM departments WHERE dept_id = %s', (dept_id,)):
        not_found('科別不存在')
    if fetch('SELECT 1 FROM doctors WHERE dept_id = %s LIMIT 1', (dept_id,)):
        conflict('IN_USE', '此科別仍有醫師，不能刪除')
    q('DELETE FROM departments WHERE dept_id = %s', (dept_id,))
    return ok({'dept_id': dept_id, 'deleted': True})


# ---------- 醫師 ----------
DOCTOR_SELECT = ('SELECT d.doctor_id, d.title, u.user_id, u.name, u.email, u.phone, u.is_active, '
                 '       dp.dept_id, dp.name AS dept_name '
                 'FROM doctors d JOIN users u ON u.user_id = d.user_id '
                 'JOIN departments dp ON dp.dept_id = d.dept_id ')


def shape_doctor(r):
    return {'doctor_id': r['doctor_id'], 'user_id': r['user_id'], 'name': r['name'], 'email': r['email'],
            'phone': r['phone'], 'title': r['title'], 'is_active': r['is_active'],
            'department': {'dept_id': r['dept_id'], 'name': r['dept_name']}}


@app.route('/api/staff/doctors', methods=['GET'])
def admin_list_doctors():
    require_role('admin')
    page, per_page, offset = page_params()
    where, params = '', ()
    if request.args.get('dept_id'):
        where, params = 'WHERE d.dept_id = %s ', (v_int(request.args['dept_id'], 'dept_id'),)
    total = fetch_value('SELECT COUNT(*) FROM doctors d ' + where, params)
    rows = fetch_all(DOCTOR_SELECT + where + 'ORDER BY dp.dept_id, u.name LIMIT %s OFFSET %s',
                     params + (per_page, offset))
    return listing([shape_doctor(r) for r in rows], total, page, per_page)


@app.route('/api/staff/doctors', methods=['POST'])
def admin_create_doctor():
    """新增醫師時一併建立 doctor 帳號"""
    require_role('admin')
    d = body()
    name = v_text(d, 'name', '姓名', 100)
    email = v_email(d.get('email'))
    pw = v_password(d.get('password'))
    phone = v_phone(d.get('phone'))
    dept_id = v_int(d.get('dept_id'), 'dept_id')
    title = v_text(d, 'title', '職稱', 100, required=False)
    with transaction():
        if not fetch('SELECT 1 FROM departments WHERE dept_id = %s', (dept_id,)):
            bad('科別不存在')
        if fetch('SELECT 1 FROM users WHERE email = %s', (email,)):
            conflict('EMAIL_EXISTS', '此 email 已被使用')
        uid = q("INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) "
                "VALUES (%s, %s, %s, 'doctor', %s, 1, %s)", (name, email, password_hash(pw), phone, now_tw())).lastrowid
        did = q('INSERT INTO doctors (user_id, dept_id, title) VALUES (%s, %s, %s)', (uid, dept_id, title)).lastrowid
    return ok(shape_doctor(fetch(DOCTOR_SELECT + 'WHERE d.doctor_id = %s', (did,))), 201)


@app.route('/api/staff/doctors/<int:doctor_id>', methods=['PUT'])
def admin_update_doctor(doctor_id):
    """只更新有送出的欄位：name、phone、dept_id、title"""
    require_role('admin')
    d = body()
    doc = fetch('SELECT doctor_id, user_id FROM doctors WHERE doctor_id = %s', (doctor_id,))
    if not doc:
        not_found('醫師不存在')
    with transaction():
        if 'name' in d:
            q('UPDATE users SET name = %s WHERE user_id = %s', (v_text(d, 'name', '姓名', 100), doc['user_id']))
        if 'phone' in d:
            q('UPDATE users SET phone = %s WHERE user_id = %s', (v_phone(d['phone']), doc['user_id']))
        if 'dept_id' in d:
            dept_id = v_int(d['dept_id'], 'dept_id')
            if not fetch('SELECT 1 FROM departments WHERE dept_id = %s', (dept_id,)):
                bad('科別不存在')
            q('UPDATE doctors SET dept_id = %s WHERE doctor_id = %s', (dept_id, doctor_id))
        if 'title' in d:
            q('UPDATE doctors SET title = %s WHERE doctor_id = %s',
              (v_text(d, 'title', '職稱', 100, required=False), doctor_id))
    return ok(shape_doctor(fetch(DOCTOR_SELECT + 'WHERE d.doctor_id = %s', (doctor_id,))))


# ---------- 門診排班 ----------
@app.route('/api/staff/schedules', methods=['GET'])
def staff_list_schedules():
    """排班列表（櫃檯、管理員）：含已結束與停診，附掛號與報到人數"""
    require_role('counter', 'admin')
    page, per_page, offset = page_params()
    where, params = [], []
    if request.args.get('date'):
        where.append('s.schedule_date = %s')
        params.append(v_date(request.args['date']))
    if request.args.get('from'):
        where.append('s.schedule_date >= %s')
        params.append(v_date(request.args['from'], 'from'))
    if request.args.get('to'):
        where.append('s.schedule_date <= %s')
        params.append(v_date(request.args['to'], 'to'))
    if request.args.get('doctor_id'):
        where.append('s.doctor_id = %s')
        params.append(v_int(request.args['doctor_id'], 'doctor_id'))
    if request.args.get('dept_id'):
        where.append('dp.dept_id = %s')
        params.append(v_int(request.args['dept_id'], 'dept_id'))
    cond = (' WHERE ' + ' AND '.join(where)) if where else ''
    total = fetch_value('SELECT COUNT(*) FROM schedules s JOIN doctors d ON d.doctor_id = s.doctor_id '
                        'JOIN departments dp ON dp.dept_id = d.dept_id' + cond, tuple(params))
    rows = fetch_all(SCHEDULE_SELECT + cond + SCHEDULE_ORDER + ' LIMIT %s OFFSET %s',
                     tuple(params) + (per_page, offset))
    return listing([shape_schedule(r, staff=True) for r in rows], total, page, per_page)


def schedule_out(schedule_id):
    return shape_schedule(fetch(SCHEDULE_SELECT + 'WHERE s.schedule_id = %s', (schedule_id,)), staff=True)


@app.route('/api/staff/schedules', methods=['POST'])
def create_schedule():
    require_role('admin')
    d = body()
    doctor_id = v_int(d.get('doctor_id'), 'doctor_id')
    sched_date = v_date(d.get('schedule_date'), '門診日期')
    session = v_choice(d.get('session_period'), 'session_period', SESSIONS)
    quota = v_int(d.get('quota'), '名額', 1, 500)
    if sched_date < today_tw() or now_tw() > session_end(sched_date, session):
        bad('不能排已經結束的時段')
    if not fetch('SELECT 1 FROM doctors WHERE doctor_id = %s', (doctor_id,)):
        bad('醫師不存在')
    if fetch('SELECT 1 FROM schedules WHERE doctor_id = %s AND schedule_date = %s AND session_period = %s',
             (doctor_id, sched_date, session)):
        conflict('SCHEDULE_CONFLICT', '此醫師在同一天同一時段已有門診')
    sid = q('INSERT INTO schedules (doctor_id, schedule_date, session_period, quota, is_active) '
            'VALUES (%s, %s, %s, %s, 1)', (doctor_id, sched_date, session, quota)).lastrowid
    return ok(schedule_out(sid), 201)


@app.route('/api/staff/schedules/<int:schedule_id>', methods=['PUT'])
def update_schedule(schedule_id):
    """
    修改排班（6.6 update_schedule）：
      quota 不能小於未取消掛號數 → QUOTA_BELOW_BOOKED
      已有未取消掛號，不能改醫師、日期、時段 → SCHEDULE_LOCKED
      is_active = 0 即停診：有人看診中不能停診；同一交易把已預約、已報到的掛號改為取消並通知病患
    """
    require_role('admin')
    d = body()
    cancelled = 0
    with transaction():
        s = fetch('SELECT * FROM schedules WHERE schedule_id = %s FOR UPDATE', (schedule_id,))
        if not s:
            not_found('門診不存在')
        booked = fetch_value("SELECT COUNT(*) FROM appointments WHERE schedule_id = %s AND status <> 'cancelled'",
                             (schedule_id,))

        if any(k in d for k in ('doctor_id', 'schedule_date', 'session_period')):
            doctor_id = v_int(d['doctor_id'], 'doctor_id') if 'doctor_id' in d else s['doctor_id']
            sched_date = v_date(d['schedule_date'], '門診日期') if 'schedule_date' in d else s['schedule_date']
            session = v_choice(d['session_period'], 'session_period', SESSIONS) \
                if 'session_period' in d else s['session_period']
            changed = (doctor_id, sched_date, session) != (s['doctor_id'], s['schedule_date'], s['session_period'])
            if changed:
                if booked:
                    conflict('SCHEDULE_LOCKED', '此門診已有 %d 筆掛號，不能修改醫師、日期或時段' % booked)
                if not fetch('SELECT 1 FROM doctors WHERE doctor_id = %s', (doctor_id,)):
                    bad('醫師不存在')
                if sched_date < today_tw() or now_tw() > session_end(sched_date, session):
                    bad('不能改到已經結束的時段')
                if fetch('SELECT 1 FROM schedules WHERE doctor_id = %s AND schedule_date = %s '
                         'AND session_period = %s AND schedule_id <> %s',
                         (doctor_id, sched_date, session, schedule_id)):
                    conflict('SCHEDULE_CONFLICT', '此醫師在同一天同一時段已有門診')
                q('UPDATE schedules SET doctor_id = %s, schedule_date = %s, session_period = %s '
                  'WHERE schedule_id = %s', (doctor_id, sched_date, session, schedule_id))

        if 'quota' in d:
            quota = v_int(d['quota'], '名額', 1, 500)
            if quota < booked:
                conflict('QUOTA_BELOW_BOOKED', '名額不能少於目前未取消的掛號數（%d）' % booked)
            q('UPDATE schedules SET quota = %s WHERE schedule_id = %s', (quota, schedule_id))

        if 'is_active' in d:
            active = v_flag(d['is_active'], 'is_active')
            if active == 0 and s['is_active'] == 1:
                if fetch("SELECT 1 FROM appointments WHERE schedule_id = %s AND status = 'in_consultation' LIMIT 1",
                         (schedule_id,)):
                    conflict('INVALID_STATUS', '此門診有病患正在看診，不能停診')
                victims = fetch_all("SELECT a.appt_id, a.status, a.queue_no, p.user_id FROM appointments a "
                                    "JOIN patient_profiles p ON p.patient_id = a.patient_id "
                                    "WHERE a.schedule_id = %s AND a.status IN ('booked', 'checked_in') FOR UPDATE",
                                    (schedule_id,))
                doc_name = fetch_value('SELECT u.name FROM doctors d JOIN users u ON u.user_id = d.user_id '
                                       'WHERE d.doctor_id = %s', (s['doctor_id'],))
                for v in victims:
                    transition(v, 'admin', 'cancelled')
                    notify(v['user_id'], '您 %s %s %s 醫師的門診（%d 號）因停診已取消，造成不便敬請見諒。'
                           % (s['schedule_date'].isoformat(), SESSION_LABELS[s['session_period']],
                              doc_name, v['queue_no']))
                cancelled = len(victims)
            q('UPDATE schedules SET is_active = %s WHERE schedule_id = %s', (active, schedule_id))
    out = schedule_out(schedule_id)
    out['cancelled_count'] = cancelled
    return ok(out)


@app.route('/api/staff/schedules/<int:schedule_id>', methods=['DELETE'])
def delete_schedule(schedule_id):
    """門診只要有過任何掛號就不能刪除，只能停診"""
    require_role('admin')
    with transaction():
        if not fetch('SELECT 1 FROM schedules WHERE schedule_id = %s FOR UPDATE', (schedule_id,)):
            not_found('門診不存在')
        if fetch('SELECT 1 FROM appointments WHERE schedule_id = %s LIMIT 1', (schedule_id,)):
            conflict('IN_USE', '此門診已有掛號紀錄，不能刪除，請改為停診')
        q('DELETE FROM queue_status WHERE schedule_id = %s', (schedule_id,))
        q('DELETE FROM schedules WHERE schedule_id = %s', (schedule_id,))
    return ok({'schedule_id': schedule_id, 'deleted': True})


# ---------- 帳號 ----------
USER_FIELDS = 'user_id, name, email, role, phone, is_active, created_at'


@app.route('/api/staff/users', methods=['GET'])
def admin_list_users():
    require_role('admin')
    page, per_page, offset = page_params()
    where, params = [], []
    if request.args.get('role'):
        where.append('role = %s')
        params.append(v_choice(request.args['role'], 'role', ROLES))
    if request.args.get('is_active') not in (None, ''):
        where.append('is_active = %s')
        params.append(v_flag(request.args['is_active'], 'is_active'))
    if request.args.get('keyword'):
        kw = '%' + text(request.args['keyword']).replace('%', r'\%').replace('_', r'\_') + '%'
        where.append('(name LIKE %s OR email LIKE %s)')
        params += [kw, kw]
    cond = (' WHERE ' + ' AND '.join(where)) if where else ''
    total = fetch_value('SELECT COUNT(*) FROM users' + cond, tuple(params))
    rows = fetch_all('SELECT ' + USER_FIELDS + ' FROM users' + cond + ' ORDER BY user_id LIMIT %s OFFSET %s',
                     tuple(params) + (per_page, offset))
    return listing(rows, total, page, per_page)


@app.route('/api/staff/users', methods=['POST'])
def admin_create_user():
    """建立櫃檯或管理員帳號（醫師請用 /staff/doctors，病患自行註冊或由櫃檯建檔）"""
    require_role('admin')
    d = body()
    role = v_choice(d.get('role'), 'role', ('counter', 'admin'))
    name = v_text(d, 'name', '姓名', 100)
    email = v_email(d.get('email'))
    pw = v_password(d.get('password'))
    phone = v_phone(d.get('phone'))
    if fetch('SELECT 1 FROM users WHERE email = %s', (email,)):
        conflict('EMAIL_EXISTS', '此 email 已被使用')
    uid = q('INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) '
            'VALUES (%s, %s, %s, %s, %s, 1, %s)', (name, email, password_hash(pw), role, phone, now_tw())).lastrowid
    return ok(fetch('SELECT ' + USER_FIELDS + ' FROM users WHERE user_id = %s', (uid,)), 201)


@app.route('/api/staff/users/<int:user_id>', methods=['PUT'])
def admin_update_user(user_id):
    """
    調整帳號：name、phone、role（只能在 counter 與 admin 之間調整）、is_active（停用或啟用）。
    管理員不能修改自己的角色與停用狀態。
    """
    me = require_role('admin')
    d = body()
    u = fetch('SELECT user_id, role FROM users WHERE user_id = %s', (user_id,))
    if not u:
        not_found('帳號不存在')
    if user_id == me['user_id'] and ('role' in d or 'is_active' in d):
        forbidden('不能修改自己的角色或停用自己')
    with transaction():
        if 'role' in d:
            role = v_choice(d['role'], 'role', ('counter', 'admin'))
            if u['role'] not in ('counter', 'admin'):
                bad('只能調整櫃檯與管理員帳號的角色')
            q('UPDATE users SET role = %s WHERE user_id = %s', (role, user_id))
        if 'is_active' in d:
            q('UPDATE users SET is_active = %s WHERE user_id = %s', (v_flag(d['is_active'], 'is_active'), user_id))
        if 'name' in d:
            q('UPDATE users SET name = %s WHERE user_id = %s', (v_text(d, 'name', '姓名', 100), user_id))
        if 'phone' in d:
            q('UPDATE users SET phone = %s WHERE user_id = %s', (v_phone(d['phone']), user_id))
    return ok(fetch('SELECT ' + USER_FIELDS + ' FROM users WHERE user_id = %s', (user_id,)))


# ---------- 藥品 ----------
@app.route('/api/staff/medicines', methods=['GET'])
def list_medicines():
    """藥品主檔：管理員看全部；醫師只看使用中（開處方用）"""
    me = require_role('admin', 'doctor')
    page, per_page, offset = page_params()
    where, params = [], []
    if me['role'] == 'doctor':
        where.append('is_active = 1')
    elif request.args.get('is_active') not in (None, ''):
        where.append('is_active = %s')
        params.append(v_flag(request.args['is_active'], 'is_active'))
    if request.args.get('keyword'):
        where.append('name LIKE %s')
        params.append('%' + text(request.args['keyword']).replace('%', r'\%').replace('_', r'\_') + '%')
    cond = (' WHERE ' + ' AND '.join(where)) if where else ''
    total = fetch_value('SELECT COUNT(*) FROM medicines' + cond, tuple(params))
    rows = fetch_all('SELECT medicine_id, name, unit, price, is_active FROM medicines' + cond +
                     ' ORDER BY name LIMIT %s OFFSET %s', tuple(params) + (per_page, offset))
    return listing(rows, total, page, per_page)


@app.route('/api/staff/medicines', methods=['POST'])
def create_medicine():
    require_role('admin')
    d = body()
    name = v_text(d, 'name', '藥品名稱', 150)
    unit = v_text(d, 'unit', '單位', 20)
    price = v_price(d.get('price', 0), '每日劑量單價')
    if fetch('SELECT 1 FROM medicines WHERE name = %s', (name,)):
        bad('藥品「%s」已存在' % name)
    mid = q('INSERT INTO medicines (name, unit, price, is_active) VALUES (%s, %s, %s, 1)',
            (name, unit, price)).lastrowid
    return ok(fetch('SELECT medicine_id, name, unit, price, is_active FROM medicines WHERE medicine_id = %s',
                    (mid,)), 201)


@app.route('/api/staff/medicines/<int:medicine_id>', methods=['PUT'])
def update_medicine(medicine_id):
    """修改藥品；is_active = 0 停用（停用後不能再開立）。已開立的處方保留當時單價，不受影響。"""
    require_role('admin')
    d = body()
    if not fetch('SELECT 1 FROM medicines WHERE medicine_id = %s', (medicine_id,)):
        not_found('藥品不存在')
    with transaction():
        if 'name' in d:
            name = v_text(d, 'name', '藥品名稱', 150)
            if fetch('SELECT 1 FROM medicines WHERE name = %s AND medicine_id <> %s', (name, medicine_id)):
                bad('藥品「%s」已存在' % name)
            q('UPDATE medicines SET name = %s WHERE medicine_id = %s', (name, medicine_id))
        if 'unit' in d:
            q('UPDATE medicines SET unit = %s WHERE medicine_id = %s', (v_text(d, 'unit', '單位', 20), medicine_id))
        if 'price' in d:
            q('UPDATE medicines SET price = %s WHERE medicine_id = %s', (v_price(d['price'], '每日劑量單價'), medicine_id))
        if 'is_active' in d:
            q('UPDATE medicines SET is_active = %s WHERE medicine_id = %s',
              (v_flag(d['is_active'], 'is_active'), medicine_id))
    return ok(fetch('SELECT medicine_id, name, unit, price, is_active FROM medicines WHERE medicine_id = %s',
                    (medicine_id,)))


# ---------- 統計報表 ----------
@app.route('/api/staff/dashboard', methods=['GET'])
def dashboard():
    """
    掛號量、取消率、線上與現場比例、平均候診時間（called_at − checked_in_at），
    以及各科掛號量與每日掛號量。from、to 未給時為今天。
    """
    require_role('admin')
    start = v_date(request.args.get('from'), 'from', required=False) or today_tw()
    end = v_date(request.args.get('to'), 'to', required=False) or start
    if end < start:
        bad('to 不能早於 from')
    if (end - start).days > 366:
        bad('查詢區間最多 366 天')
    rows = fetch_all('SELECT a.status, a.source, a.checked_in_at, a.called_at, s.schedule_date, d.dept_id '
                     'FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id '
                     'JOIN doctors d ON d.doctor_id = s.doctor_id '
                     'WHERE s.schedule_date BETWEEN %s AND %s', (start, end))
    total = len(rows)
    waits = [(r['called_at'] - r['checked_in_at']).total_seconds() / 60
             for r in rows if r['called_at'] and r['checked_in_at']]
    by_dept = {r['dept_id']: {'dept_id': r['dept_id'], 'name': r['name'], 'count': 0}
               for r in fetch_all('SELECT dept_id, name FROM departments ORDER BY dept_id')}
    daily = {start + timedelta(days=i): 0 for i in range((end - start).days + 1)}
    for r in rows:
        if r['dept_id'] in by_dept:
            by_dept[r['dept_id']]['count'] += 1
        daily[r['schedule_date']] += 1
    return ok({
        'from': start, 'to': end, 'total': total,
        'cancel_rate': round(sum(1 for r in rows if r['status'] == 'cancelled') / total, 4) if total else 0,
        'online_ratio': round(sum(1 for r in rows if r['source'] == 'online') / total, 4) if total else 0,
        'avg_wait_minutes': round(sum(waits) / len(waits), 1) if waits else None,
        'by_department': list(by_dept.values()),
        'daily': [{'date': k, 'count': v} for k, v in daily.items()],
    })


# ==============================================================================
# 啟動
# ==============================================================================
if __name__ == '__main__':
    if not CONFIG:
        print('⚠️  找不到 db.ini，使用預設連線 root@127.0.0.1/clinic（請參考 db.ini.example）')
    if not CONFIG.get('token_secret'):
        print('⚠️  db.ini 沒有設定 token_secret，正式環境務必設定')
    if CLOCK:
        print('🕒 已固定現在時間為 %s（CLINIC_NOW）' % CLOCK)
    host = os.environ.get('API_HOST', '0.0.0.0')
    port = int(os.environ.get('API_PORT', '5000'))
    print('Clinic API → http://%s:%d/api   資料庫 %s@%s:%d/%s' % (host, port, DB_USER, DB_HOST, DB_PORT, DB_NAME))
    app.run(host=host, port=port, debug=False, threaded=True)
