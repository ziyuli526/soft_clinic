import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Alert, Button, Card, Empty, Modal, Select, Space, Table, Tag, Typography, message } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
  APPT_STATUS_COLORS,
  APPT_STATUS_LABELS,
  SESSION_LABELS,
  type ApptStatus,
} from '../types/clinic';
import type { DoctorSchedule } from '../types/doctor';
import type { StaffAppointment } from '../types/staff';
import { DoctorRecordModal } from './DoctorRecordModal';
import {
  callNextPatient,
  completeDoctorAppointment,
  getDoctorAppointments,
  getMySchedules,
  markDoctorAppointmentNoShow,
} from '../services/doctor';

export function DoctorClinicPage() {
  const [searchParams] = useSearchParams();
  const requestedScheduleId = Number(searchParams.get('schedule_id')) || undefined;
  const [schedules, setSchedules] = useState<DoctorSchedule[]>([]);
  const [selectedScheduleId, setSelectedScheduleId] = useState<number>();
  const [appointments, setAppointments] = useState<StaffAppointment[]>([]);
  const [scheduleLoading, setScheduleLoading] = useState(true);
  const [appointmentLoading, setAppointmentLoading] = useState(false);
  const [scheduleError, setScheduleError] = useState('');
  const [appointmentError, setAppointmentError] = useState('');
  const [actionLoading, setActionLoading] = useState<string>();
  const [recordAppointment, setRecordAppointment] = useState<StaffAppointment | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setScheduleLoading(true);
      setScheduleError('');
      try {
        const result = await getMySchedules();
        if (!active) return;
        setSchedules(result.data);
        // 優先順序：目前選的 → 網址帶的 schedule_id（從醫師首頁進來）→ 第一個還沒結束的門診 → 第一個
        setSelectedScheduleId((current) => {
          const exists = (id?: number) => id !== undefined && result.data.some((item) => item.schedule_id === id);
          if (exists(current)) return current;
          if (exists(requestedScheduleId)) return requestedScheduleId;
          return (result.data.find((item) => item.is_active && !item.is_ended) ?? result.data[0])?.schedule_id;
        });
      } catch (error) {
        if (active) {
          setScheduleError(error instanceof Error ? error.message : '載入門診失敗');
        }
      } finally {
        if (active) setScheduleLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    if (selectedScheduleId === undefined) {
      setAppointments([]);
      setAppointmentError('');
      setAppointmentLoading(false);
      return () => { active = false; };
    }
    const load = async () => {
      setAppointmentLoading(true);
      setAppointmentError('');
      try {
        const result = await getDoctorAppointments({
          schedule_id: selectedScheduleId,
          page: 1,
          per_page: 100,
        });
        if (active) setAppointments(result.data);
      } catch (error) {
        if (active) {
          setAppointments([]);
          setAppointmentError(error instanceof Error ? error.message : '載入候診名單失敗');
        }
      } finally {
        if (active) setAppointmentLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, [selectedScheduleId]);

  const selectedSchedule = useMemo(
    () => schedules.find((item) => item.schedule_id === selectedScheduleId),
    [schedules, selectedScheduleId]
  );
  const currentAppointment = appointments.find((item) => item.status === 'in_consultation');
  const hasCheckedInPatients = appointments.some((item) => item.status === 'checked_in');
  const todayInTaipei = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
  const isTodaySchedule = selectedSchedule?.schedule_date === todayInTaipei;

  const refreshData = async () => {
    if (selectedScheduleId === undefined) return;
    const [scheduleResult, appointmentResult] = await Promise.all([
      getMySchedules(),
      getDoctorAppointments({ schedule_id: selectedScheduleId, page: 1, per_page: 100 }),
    ]);
    setSchedules(scheduleResult.data);
    setAppointments(appointmentResult.data);
  };

  const confirmAction = (
    key: string,
    title: string,
    action: () => Promise<unknown>,
    successText: string
  ) => {
    Modal.confirm({
      title,
      content: '確定要執行此操作嗎？',
      okText: '確定',
      cancelText: '取消',
      onOk: async () => {
        setActionLoading(key);
        try {
          await action();
          message.success(successText);
          await refreshData();
        } catch (error) {
          message.error(error instanceof Error ? error.message : '操作失敗');
        } finally {
          setActionLoading(undefined);
        }
      },
    });
  };

  const columns: ColumnsType<StaffAppointment> = [
    {
      title: '掛號序號',
      dataIndex: 'queue_no',
      key: 'queue_no',
      width: 110,
      sorter: (a, b) => a.queue_no - b.queue_no,
    },
    {
      title: '病患姓名',
      dataIndex: ['patient', 'name'],
      key: 'patient',
    },
    {
      title: '報到狀態',
      key: 'check_in',
      render: (_, record) => {
        const checkedIn = record.checked_in_at !== null;
        return <Tag color={checkedIn ? 'cyan' : 'default'}>{checkedIn ? '已報到' : '未報到'}</Tag>;
      },
    },
    {
      title: '看診狀態',
      dataIndex: 'status',
      key: 'status',
      render: (value: ApptStatus) => (
        <Tag color={APPT_STATUS_COLORS[value]}>{APPT_STATUS_LABELS[value]}</Tag>
      ),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_, record) => (
        <Space wrap>
          {record.status === 'in_consultation' && (
            <Button
              type="primary"
              size="small"
              loading={actionLoading === `complete-${record.appt_id}`}
              disabled={Boolean(actionLoading)}
              onClick={() => confirmAction(
                `complete-${record.appt_id}`,
                '完成看診',
                () => completeDoctorAppointment(record.appt_id),
                '看診已完成'
              )}
            >
              完成看診
            </Button>
          )}
          {(record.status === 'checked_in' || record.status === 'in_consultation') && (
            <Button
              size="small"
              loading={actionLoading === `no-show-${record.appt_id}`}
              disabled={Boolean(actionLoading)}
              onClick={() => confirmAction(
                `no-show-${record.appt_id}`,
                '標記未到診',
                () => markDoctorAppointmentNoShow(record.appt_id),
                '已標記未到診'
              )}
            >
              未到診
            </Button>
          )}
          {(record.status === 'in_consultation' || record.status === 'completed') && (
            <Button size="small" onClick={() => setRecordAppointment(record)}>
              病歷與處方
            </Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <Space direction="vertical" size="large" style={{ display: 'flex' }}>
      <Card title="我的門診" loading={scheduleLoading}>
        {scheduleError && <Alert type="error" showIcon message={scheduleError} style={{ marginBottom: 16 }} />}
        {!scheduleLoading && !scheduleError && schedules.length === 0 ? (
          <Empty description="目前沒有門診" />
        ) : (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Typography.Text strong>選擇門診</Typography.Text>
            <Select
              aria-label="選擇門診"
              style={{ width: '100%', maxWidth: 520 }}
              placeholder="請選擇門診"
              value={selectedScheduleId}
              onChange={setSelectedScheduleId}
              options={schedules.map((item) => ({
                value: item.schedule_id,
                label: `${item.schedule_date}｜${SESSION_LABELS[item.session_period]}｜${item.department.name}`,
              }))}
            />
            {selectedSchedule && (
              <Space direction="vertical">
                <Typography.Text type="secondary">
                  {selectedSchedule.schedule_date}・{SESSION_LABELS[selectedSchedule.session_period]}・
                  候診 {selectedSchedule.waiting} 人・目前看診號碼 {selectedSchedule.current_no ?? '-'}
                </Typography.Text>
                <Button
                  type="primary"
                  loading={actionLoading === 'call-next'}
                  disabled={Boolean(actionLoading) || !isTodaySchedule || Boolean(currentAppointment) || !hasCheckedInPatients}
                  onClick={() => confirmAction(
                    'call-next',
                    '叫下一位病患',
                    () => callNextPatient(selectedSchedule.schedule_id),
                    '已叫號下一位病患'
                  )}
                >
                  叫下一位已報到病患
                </Button>
              </Space>
            )}
          </Space>
        )}
      </Card>

      {selectedSchedule && (
        <Card title="門診病患候診清單" loading={Boolean(actionLoading)}>
          {appointmentError && <Alert type="error" showIcon message={appointmentError} style={{ marginBottom: 16 }} />}
          <Card size="small" title="目前看診中的病患" style={{ marginBottom: 16 }}>
            {currentAppointment ? (
              <Space>
                <Typography.Text strong>{currentAppointment.patient.name}</Typography.Text>
                <Tag color="processing">{currentAppointment.queue_no} 號・看診中</Tag>
              </Space>
            ) : (
              <Typography.Text type="secondary">目前沒有看診中的病患</Typography.Text>
            )}
          </Card>
          <Table<StaffAppointment>
            rowKey="appt_id"
            columns={columns}
            dataSource={appointments}
            loading={appointmentLoading}
            pagination={false}
            locale={{ emptyText: appointmentError ? '無法載入候診名單' : <Empty description="此門診目前沒有掛號病患" /> }}
            scroll={{ x: 700 }}
          />
        </Card>
      )}
      <DoctorRecordModal
        appointment={recordAppointment}
        onClose={() => setRecordAppointment(null)}
        onSaved={refreshData}
      />
    </Space>
  );
}
