import { useCallback, useEffect, useRef, useState } from 'react';
import { getAppointmentDetail, getMyAppointments, getServerNow } from '../services/clinic';
import { ApiError } from '../types/api';
import type { PatientAppointmentDetail } from '../types/clinic';

const ACTIVE_STATUSES = new Set(['booked', 'checked_in', 'in_consultation']);
/** 候診進度每 15 秒重新查詢（spec 畫面清單「候診進度」） */
export const QUEUE_POLL_MS = 15_000;

/**
 * 病患進行中的掛號（含候診進度與預估時間）。
 * 只列今天以後的門診：過去日期還停在「已預約」的掛號不算進行中。「今天」取自後端時間。
 * poll 為 true 時每 15 秒在背景更新一次，更新時不顯示載入中。
 */
export function useActiveAppointments(poll: boolean) {
  const [items, setItems] = useState<PatientAppointmentDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const busy = useRef(false);

  const load = useCallback(async (silent: boolean) => {
    if (busy.current) return;
    busy.current = true;
    if (!silent) {
      setLoading(true);
      setErrorMessage(null);
    }
    try {
      const [now, res] = await Promise.all([getServerNow(), getMyAppointments()]);
      const today = now.slice(0, 10);
      const targets = res.data.filter(
        (a) => ACTIVE_STATUSES.has(a.status) && a.schedule.schedule_date >= today,
      );
      const details = await Promise.all(targets.map((a) => getAppointmentDetail(a.appt_id)));
      details.sort((a, b) => a.schedule.schedule_date.localeCompare(b.schedule.schedule_date));
      setItems(details);
      setErrorMessage(null);
      setUpdatedAt(now.slice(11, 19));
    } catch (error) {
      // 背景更新失敗時保留畫面上的資料，只在手動載入時顯示錯誤
      if (!silent) {
        setErrorMessage(error instanceof ApiError ? error.message : '無法取得候診進度');
        setItems([]);
      }
    } finally {
      busy.current = false;
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(false);
    if (!poll) return undefined;
    const timer = window.setInterval(() => {
      if (!document.hidden) void load(true);
    }, QUEUE_POLL_MS);
    return () => window.clearInterval(timer);
  }, [load, poll]);

  const reload = useCallback(() => load(false), [load]);
  return { items, loading, errorMessage, updatedAt, reload };
}
