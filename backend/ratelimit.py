"""失敗次數節流（計劃書 6.9）：防止暴力猜密碼、猜現場建檔病患的生日。

只記「失敗」：同一個鍵在時間窗內失敗達上限，之後的請求一律 TOO_MANY_ATTEMPTS（429），
即使這次的密碼或生日是對的，避免攻擊者在鎖定期間仍能分辨猜中與否。成功登入會清除該 email 的紀錄。

    from ratelimit import LOGIN_EMAIL, guard, record_failure, clear
    guard(LOGIN_EMAIL, mail)            # 已達上限 → raise ApiError("TOO_MANY_ATTEMPTS")
    record_failure(LOGIN_EMAIL, mail)   # 這次失敗
    clear(LOGIN_EMAIL, mail)            # 成功

計數存在各個 worker 的記憶體（gunicorn -w 2 時上限實際最多為兩倍），重啟即歸零。
時間窗用 time.monotonic()：節流看的是真實經過的時間，與 fake_now 無關。
"""
import ipaddress
import threading
import time
from collections import deque

from flask import current_app, request

from errors import ApiError

# (名稱, 上限次數, 時間窗秒數)
LOGIN_EMAIL = ("login-email", 10, 15 * 60)       # 同一 email 15 分鐘內登入失敗 10 次
LOGIN_IP = ("login-ip", 30, 15 * 60)             # 同一 IP 15 分鐘內登入失敗 30 次（擋撞庫：一組密碼試很多 email）
BIND_ID = ("bind-id", 5, 24 * 3600)              # 同一身分證號 24 小時內綁定失敗 5 次（擋猜生日）
BIND_IP = ("bind-ip", 20, 24 * 3600)             # 同一 IP 24 小時內綁定失敗 20 次
PASSWORD_USER = ("password-user", 5, 15 * 60)    # 同一帳號 15 分鐘內舊密碼輸入錯誤 5 次


class Limiter:
    def __init__(self):
        self._lock = threading.Lock()
        self._fails = {}  # (名稱, 鍵) → deque[失敗時間]

    def _recent(self, k, window, now):
        q = self._fails.get(k)
        if q is None:
            return None
        while q and q[0] <= now - window:
            q.popleft()
        if not q:
            del self._fails[k]
            return None
        return q

    def blocked(self, rule, key):
        name, limit, window = rule
        with self._lock:
            q = self._recent((name, key), window, time.monotonic())
            return q is not None and len(q) >= limit

    def fail(self, rule, key):
        name, limit, window = rule
        now = time.monotonic()
        with self._lock:
            q = self._recent((name, key), window, now)
            if q is None:
                q = self._fails[(name, key)] = deque()
            q.append(now)
            while len(q) > limit:
                q.popleft()

    def clear(self, rule, key):
        with self._lock:
            self._fails.pop((rule[0], key), None)


def _limiter():
    return current_app.extensions.setdefault("clinic_limiter", Limiter())


def client_ip():
    """使用者的 IP；無法判斷（例如反向代理層數沒設定，看到的都是 127.0.0.1）時回 None，不做 IP 節流。

    正式環境在 db.ini 設 proxy_hops = 2（CloudFront → nginx → gunicorn），由 ProxyFix 還原真實 IP。
    """
    addr = request.remote_addr
    try:
        if addr is None or ipaddress.ip_address(addr).is_loopback:
            return None
    except ValueError:
        return None
    return addr


def guard(rule, key):
    if key is not None and _limiter().blocked(rule, key):
        raise ApiError("TOO_MANY_ATTEMPTS")


def record_failure(rule, key):
    if key is not None:
        _limiter().fail(rule, key)


def clear(rule, key):
    if key is not None:
        _limiter().clear(rule, key)
