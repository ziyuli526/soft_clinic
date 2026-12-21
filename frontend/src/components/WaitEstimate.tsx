import { Alert } from 'antd';
import type { PatientAppointmentDetail } from '../types/clinic';

/**
 * 預估候診時間（spec 6.7 第 29 項）：後端算不出來（null）時不顯示；
 * 60 分鐘以內顯示「約 N 分鐘」，超過則顯示預計叫號時刻。
 */
export function WaitEstimate({ item }: { item: PatientAppointmentDetail }) {
  const minutes = item.estimated_wait_minutes;
  if (minutes === null || item.estimated_call_at === null) return null;

  const title =
    minutes === 0
      ? '即將輪到您，請留意叫號'
      : minutes <= 60
        ? `預估約 ${minutes} 分鐘後叫號`
        : `預計 ${item.estimated_call_at.slice(11, 16)} 左右叫號`;
  const note =
    item.status === 'checked_in'
      ? '依醫師近期平均看診時間估算，僅供參考'
      : '尚未報到，請於看診前到櫃檯報到；預估時間僅供參考';

  return <Alert type={minutes === 0 ? 'warning' : 'info'} showIcon message={title} description={note} />;
}
