import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Button,
  Card,
  DatePicker,
  Form,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  Typography,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import dayjs, { type Dayjs } from 'dayjs';
import {
  createAdminSchedule,
  deleteAdminSchedule,
  getAdminDepartments,
  getAdminDoctors,
  getAdminSchedules,
  updateAdminSchedule,
} from '../services/admin';
import type {
  AdminDepartment,
  AdminDoctor,
  AdminSchedule,
  AdminSchedulesParams,
  CreateAdminScheduleRequest,
} from '../types/admin';
import { SESSION_LABELS, type SessionPeriod } from '../types/clinic';

interface ScheduleFormValues {
  doctor_id: number;
  schedule_date: Dayjs;
  session_period: SessionPeriod;
  quota: number;
}

const SESSION_OPTIONS = Object.entries(SESSION_LABELS).map(([value, label]) => ({
  value: value as SessionPeriod,
  label,
}));

export function AdminSchedulesPage() {
  const [schedules, setSchedules] = useState<AdminSchedule[]>([]);
  const [departments, setDepartments] = useState<AdminDepartment[]>([]);
  const [doctors, setDoctors] = useState<AdminDoctor[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [filterRange, setFilterRange] = useState<[Dayjs, Dayjs] | null>(null);
  const [filterDeptId, setFilterDeptId] = useState<number>();
  const [filterDoctorId, setFilterDoctorId] = useState<number>();
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AdminSchedule | null>(null);
  const [form] = Form.useForm<ScheduleFormValues>();

  const loadOptions = useCallback(async () => {
    try {
      const [departmentResult, doctorResult] = await Promise.all([
        getAdminDepartments(),
        getAdminDoctors({ page: 1, per_page: 100 }),
      ]);
      setDepartments(departmentResult.data);
      setDoctors(doctorResult.data);
    } catch (error) {
      message.error(error instanceof Error ? error.message : '載入科別或醫師失敗');
    }
  }, []);

  const loadSchedules = useCallback(async () => {
    setLoading(true);
    try {
      const params: AdminSchedulesParams = {
        page,
        per_page: 20,
        from: filterRange?.[0].format('YYYY-MM-DD'),
        to: filterRange?.[1].format('YYYY-MM-DD'),
        dept_id: filterDeptId,
        doctor_id: filterDoctorId,
      };
      const result = await getAdminSchedules(params);
      setSchedules(result.data);
      setTotal(result.total);
    } catch (error) {
      message.error(error instanceof Error ? error.message : '載入排班失敗');
    } finally {
      setLoading(false);
    }
  }, [filterDeptId, filterDoctorId, filterRange, page]);

  useEffect(() => { void loadOptions(); }, [loadOptions]);
  useEffect(() => { void loadSchedules(); }, [loadSchedules]);

  const availableDoctors = useMemo(
    () => doctors.filter((doctor) => !filterDeptId || doctor.department.dept_id === filterDeptId),
    [doctors, filterDeptId]
  );
  const formDoctors = useMemo(
    () => doctors.filter((doctor) => !editing || !editing.booked_count || doctor.department.dept_id === editing.department.dept_id || doctor.doctor_id !== editing.doctor.doctor_id),
    [doctors, editing]
  );

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ quota: 20 });
    setModalOpen(true);
  };

  const openEdit = (schedule: AdminSchedule) => {
    setEditing(schedule);
    form.setFieldsValue({
      doctor_id: schedule.doctor.doctor_id,
      schedule_date: dayjs(schedule.schedule_date),
      session_period: schedule.session_period,
      quota: schedule.quota,
    });
    setModalOpen(true);
  };

  const save = async (values: ScheduleFormValues) => {
    setSaving(true);
    try {
      const scheduleDate = values.schedule_date.format('YYYY-MM-DD');
      if (editing) {
        await updateAdminSchedule(editing.schedule_id, {
          doctor_id: values.doctor_id,
          schedule_date: scheduleDate,
          session_period: values.session_period,
          quota: values.quota,
        });
        message.success('排班已更新');
      } else {
        const payload: CreateAdminScheduleRequest = {
          doctor_id: values.doctor_id,
          schedule_date: scheduleDate,
          session_period: values.session_period,
          quota: values.quota,
        };
        await createAdminSchedule(payload);
        message.success('排班已新增');
      }
      setModalOpen(false);
      form.resetFields();
      await loadSchedules();
    } catch (error) {
      message.error(error instanceof Error ? error.message : '儲存排班失敗');
    } finally {
      setSaving(false);
    }
  };

  const stopSchedule = (schedule: AdminSchedule) => {
    Modal.confirm({
      title: '確認停診',
      content: `停診「${schedule.schedule_date} ${SESSION_LABELS[schedule.session_period]}・${schedule.doctor.name}」會取消此門診所有已預約及已報到掛號，並通知病患。此操作無法復原，是否繼續？`,
      okText: '確認停診',
      okButtonProps: { danger: true },
      cancelText: '返回',
      onOk: async () => {
        try {
          const result = await updateAdminSchedule(schedule.schedule_id, { is_active: 0 });
          message.success(`停診完成，已取消 ${result.cancelled_count ?? 0} 筆掛號`);
          await loadSchedules();
        } catch (error) {
          message.error(error instanceof Error ? error.message : '停診失敗');
        }
      },
    });
  };

  const removeSchedule = (schedule: AdminSchedule) => {
    Modal.confirm({
      title: '刪除排班？',
      content: `確定刪除 ${schedule.schedule_date} ${SESSION_LABELS[schedule.session_period]}・${schedule.doctor.name}？已有任何掛號紀錄的門診無法刪除，請改為停診。`,
      okText: '刪除',
      okButtonProps: { danger: true },
      cancelText: '取消',
      onOk: async () => {
        try {
          await deleteAdminSchedule(schedule.schedule_id);
          message.success('排班已刪除');
          await loadSchedules();
        } catch (error) {
          message.error(error instanceof Error ? error.message : '刪除排班失敗');
        }
      },
    });
  };

  const columns: ColumnsType<AdminSchedule> = [
    { title: '日期', dataIndex: 'schedule_date', key: 'date' },
    {
      title: '時段', dataIndex: 'session_period', key: 'session',
      render: (value: SessionPeriod) => SESSION_LABELS[value],
    },
    { title: '科別', dataIndex: ['department', 'name'], key: 'department' },
    { title: '醫師', dataIndex: ['doctor', 'name'], key: 'doctor' },
    { title: '名額', dataIndex: 'quota', key: 'quota' },
    {
      title: '剩餘名額', dataIndex: 'remaining', key: 'remaining',
      render: (value: number) => <Tag color={value > 0 ? 'green' : 'red'}>{value}</Tag>,
    },
    { title: '預約數', dataIndex: 'booked_count', key: 'booked_count' },
    { title: '報到數', dataIndex: 'checked_in_count', key: 'checked_in_count' },
    {
      title: '門診狀態', key: 'status',
      render: (_, schedule) => {
        if (!schedule.is_active) return <Tag color="red">已停診</Tag>;
        if (schedule.is_ended) return <Tag>已結束</Tag>;
        return <Tag color="green">開診中</Tag>;
      },
    },
    {
      title: '操作', key: 'actions', width: 210,
      render: (_, schedule) => (
        <Space wrap>
          <Button size="small" onClick={() => openEdit(schedule)}>編輯</Button>
          {Boolean(schedule.is_active) && (
            <Button size="small" danger onClick={() => stopSchedule(schedule)}>停診</Button>
          )}
          <Button size="small" danger onClick={() => removeSchedule(schedule)}>刪除</Button>
        </Space>
      ),
    },
  ];

  return (
    <Card
      title="門診排班管理"
      extra={<Button type="primary" onClick={openCreate} disabled={doctors.length === 0}>新增排班</Button>}
    >
      <Space wrap style={{ marginBottom: 16 }}>
        <DatePicker.RangePicker
          value={filterRange}
          onChange={(value) => { setFilterRange(value as [Dayjs, Dayjs] | null); setPage(1); }}
          placeholder={['開始日期', '結束日期']}
        />
        <Select
          allowClear
          placeholder="全部科別"
          style={{ width: 180 }}
          value={filterDeptId}
          onChange={(value?: number) => {
            setFilterDeptId(value);
            setFilterDoctorId(undefined);
            setPage(1);
          }}
          options={departments.map((department) => ({ value: department.dept_id, label: department.name }))}
        />
        <Select
          allowClear
          placeholder="全部醫師"
          style={{ width: 180 }}
          value={filterDoctorId}
          onChange={(value?: number) => { setFilterDoctorId(value); setPage(1); }}
          options={availableDoctors.map((doctor) => ({ value: doctor.doctor_id, label: doctor.name }))}
        />
        <Button onClick={() => void loadSchedules()}>重新整理</Button>
      </Space>

      <Table<AdminSchedule>
        rowKey="schedule_id"
        columns={columns}
        dataSource={schedules}
        loading={loading}
        scroll={{ x: 1200 }}
        locale={{ emptyText: '目前沒有符合條件的排班' }}
        pagination={{ current: page, pageSize: 20, total, onChange: setPage, showSizeChanger: false }}
      />

      <Modal
        title={editing ? '編輯排班' : '新增排班'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saving}
        okText="儲存"
        cancelText="取消"
        destroyOnHidden
      >
        {editing && editing.booked_count > 0 && (
          <Typography.Paragraph type="warning">
            此門診已有未取消掛號，依 API 規則不可修改醫師、日期或時段；名額不可低於 {editing.booked_count}。
          </Typography.Paragraph>
        )}
        <Form form={form} layout="vertical" onFinish={save}>
          <Form.Item name="doctor_id" label="醫師" rules={[{ required: true, message: '請選擇醫師' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              disabled={Boolean(editing?.booked_count)}
              options={formDoctors.map((doctor) => ({
                value: doctor.doctor_id,
                label: `${doctor.name}｜${doctor.department.name}`,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="schedule_date"
            label="門診日期"
            rules={[{ required: true, message: '請選擇門診日期' }]}
          >
            <DatePicker style={{ width: '100%' }} disabled={Boolean(editing?.booked_count)} />
          </Form.Item>
          <Form.Item
            name="session_period"
            label="時段"
            rules={[{ required: true, message: '請選擇時段' }]}
          >
            <Select options={SESSION_OPTIONS} disabled={Boolean(editing?.booked_count)} />
          </Form.Item>
          <Form.Item
            name="quota"
            label="名額"
            rules={[
              { required: true, message: '請輸入名額' },
              { type: 'number', min: Math.max(1, editing?.booked_count ?? 1), max: 500, message: `名額需為 ${Math.max(1, editing?.booked_count ?? 1)} 至 500` },
            ]}
          >
            <InputNumber min={Math.max(1, editing?.booked_count ?? 1)} max={500} precision={0} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
