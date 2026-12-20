"""通知（所有登入角色）。規格見 docs/spec.md 6.3、6.4；契約補充第 3 項。

  GET  /notifications             {data: [{notif_id, message, is_read, created_at}], total, unread}；新到舊，最多 50 筆
  PUT  /notifications/<id>/read   只能讀自己的通知，否則 FORBIDDEN
"""
from flask import Blueprint, g

from auth import require_auth
from db import execute, fetch_all, fetch_one
from errors import ApiError

bp = Blueprint("notifications", __name__)

LIMIT = 50


@bp.get("/notifications")
@require_auth
def list_notifications():
    uid = g.user["user_id"]
    rows = fetch_all(
        "SELECT notif_id, message, is_read, created_at FROM notifications "
        "WHERE user_id = %s ORDER BY created_at DESC, notif_id DESC LIMIT %s",
        (uid, LIMIT),
    )
    counts = fetch_one(
        "SELECT COUNT(*) AS total, COALESCE(SUM(is_read = 0), 0) AS unread FROM notifications WHERE user_id = %s",
        (uid,),
    )
    for r in rows:
        r["is_read"] = bool(r["is_read"])
    # total = 本人全部通知數（data 最多 50 筆），unread = 本人未讀數
    return {"data": rows, "total": int(counts["total"]), "unread": int(counts["unread"])}


@bp.put("/notifications/<int:notif_id>/read")
@require_auth
def mark_read(notif_id):
    n = fetch_one("SELECT user_id FROM notifications WHERE notif_id = %s", (notif_id,))
    if not n:
        raise ApiError("NOT_FOUND")
    if n["user_id"] != g.user["user_id"]:
        raise ApiError("FORBIDDEN")
    execute("UPDATE notifications SET is_read = 1 WHERE notif_id = %s", (notif_id,))
    return {"notif_id": notif_id, "is_read": True}
