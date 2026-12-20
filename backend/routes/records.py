"""看診紀錄（醫師寫、病患讀）。負責：B3。規格見 docs/spec.md 6.3、6.4、6.7；契約補充第 9、10 項。

  GET  /records                   病患本人的就診紀錄與處方（沿 record → appointment → patient_id）
  GET  /records/<id>              單筆（格式同列表的一筆）
  GET  /staff/records?patient_id= 醫師：該病患須曾在自己的門診掛號（已取消的不算）
  POST /staff/records             看診紀錄與處方；unit_price 由後端帶入 medicines.price
  PUT  /staff/records/<id>        修改；payments 已 paid 回 ALREADY_PAID，unpaid 時重算金額
"""
from flask import Blueprint, request

from auth import current_doctor_id, current_patient_id, require_role
from db import fetch_one
from errors import ApiError
from services.formatters import listing
from services.records import create_record, list_records, update_record
from validate import json_body, req_int

bp = Blueprint("records", __name__)


@bp.get("/records")
@require_role("patient")
def my_records():
    return listing(list_records("a.patient_id = %s", (current_patient_id(),)))


@bp.get("/records/<int:record_id>")
@require_role("patient")
def my_record(record_id):
    r = fetch_one(
        "SELECT a.patient_id FROM medical_records mr JOIN appointments a ON a.appt_id = mr.appt_id "
        "WHERE mr.record_id = %s",
        (record_id,),
    )
    if not r:
        raise ApiError("NOT_FOUND", "看診紀錄不存在")
    if r["patient_id"] != current_patient_id():
        raise ApiError("FORBIDDEN")
    return list_records("mr.record_id = %s", (record_id,))[0]


@bp.get("/staff/records")
@require_role("doctor")
def patient_records():
    patient_id = req_int(request.args, "patient_id", "病患", 1)
    seen = fetch_one(
        "SELECT 1 FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id "
        "WHERE a.patient_id = %s AND s.doctor_id = %s AND a.status <> 'cancelled' LIMIT 1",
        (patient_id, current_doctor_id()),
    )
    if not seen:
        raise ApiError("FORBIDDEN")
    return listing(list_records("a.patient_id = %s", (patient_id,)))


@bp.post("/staff/records")
@require_role("doctor")
def create():
    return create_record(current_doctor_id(), json_body()), 201


@bp.put("/staff/records/<int:record_id>")
@require_role("doctor")
def update(record_id):
    return update_record(current_doctor_id(), record_id, json_body())
