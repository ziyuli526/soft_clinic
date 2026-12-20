import { useEffect, useState } from 'react';
import {
    Alert,
    Button,
    Card,
    DatePicker,
    Form,
    Input,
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
    createStaffAppointment,
    getStaffSchedules,
    searchPatients,
} from '../services/staff';
import { getDepartments, getDoctors } from '../services/clinic';
import { SESSION_LABELS } from '../types/clinic';
import type { Department, Doctor } from '../types/clinic';
import type {
    StaffPatient,
    StaffSchedule,
} from '../types/staff';

const { Text } = Typography;

export function CounterWalkInBookingPage() {
    const [patients, setPatients] = useState<StaffPatient[]>([]);
    const [selectedPatient, setSelectedPatient] = useState<StaffPatient | null>(null);
    const [schedules, setSchedules] = useState<StaffSchedule[]>([]);
    const [departments, setDepartments] = useState<Department[]>([]);
    const [doctors, setDoctors] = useState<Doctor[]>([]);
    const [date, setDate] = useState<Dayjs>(dayjs());
    const [deptId, setDeptId] = useState<number | undefined>();
    const [doctorId, setDoctorId] = useState<number | undefined>();
    const [searching, setSearching] = useState(false);
    const [loadingSchedules, setLoadingSchedules] = useState(false);
    const [bookingId, setBookingId] = useState<number | null>(null);
    const [searchForm] = Form.useForm();

    const loadDepartments = async () => {
        try {
            const result = await getDepartments();
            setDepartments(result.data);
        } catch (error) {
            message.error(error instanceof Error ? error.message : '無法載入科別');
        }
    };

    const handlePatientSearch = async () => {
        const values = searchForm.getFieldsValue();
        const params = Object.fromEntries(
            Object.entries(values).filter(
                ([, value]) => typeof value === 'string' && value.trim() !== ''
            )
        );

        if (Object.keys(params).length === 0) {
            message.warning('請輸入姓名、身分證字號或電話');
            return;
        }

        setSearching(true);
        try {
            const result = await searchPatients(params);
            setPatients(result.data);
            setSelectedPatient(null);

            if (result.data.length === 0) {
                message.info('查無病患資料，請先至病患建檔頁面新增');
            }
        } catch (error) {
            message.error(error instanceof Error ? error.message : '查詢病患失敗');
        } finally {
            setSearching(false);
        }
    };

    const handleDepartmentChange = async (value?: number) => {
        setDeptId(value);
        setDoctorId(undefined);
        setDoctors([]);

        if (!value) return;

        try {
            const result = await getDoctors(value);
            setDoctors(result.data);
        } catch (error) {
            message.error(error instanceof Error ? error.message : '載入醫師失敗');
        }
    };

    const loadSchedules = async () => {
        setLoadingSchedules(true);
        try {
            const result = await getStaffSchedules({
                date: date.format('YYYY-MM-DD'),
                dept_id: deptId,
                doctor_id: doctorId,
                page: 1,
                per_page: 100,
            });

            setSchedules(
                result.data.filter(
                    (item) => item.is_active && !item.is_ended && item.remaining > 0
                )
            );
        } catch (error) {
            message.error(error instanceof Error ? error.message : '載入門診失敗');
        } finally {
            setLoadingSchedules(false);
        }
    };

    const handleBooking = (schedule: StaffSchedule) => {
        if (!selectedPatient) {
            message.warning('請先選擇病患');
            return;
        }

        Modal.confirm({
            title: '確認現場掛號',
            content: (
                <div>
                    <p>病患：{selectedPatient.name}</p>
                    <p>科別：{schedule.department.name}</p>
                    <p>醫師：{schedule.doctor.name}</p>
                    <p>日期：{schedule.schedule_date}</p>
                    <p>時段：{SESSION_LABELS[schedule.session_period]}</p>
                </div>
            ),
            okText: '確認掛號',
            cancelText: '返回',
            onOk: async () => {
                setBookingId(schedule.schedule_id);
                try {
                    const result = await createStaffAppointment({
                        schedule_id: schedule.schedule_id,
                        patient_id: selectedPatient.patient_id,
                    });

                    Modal.success({
                        title: '掛號成功',
                        content: (
                            <div>
                                <p>病患：{selectedPatient.name}</p>
                                <p>候診號碼：<Text strong type="success">{result.queue_no} 號</Text></p>
                                <p>掛號編號：{result.appt_id}</p>
                            </div>
                        ),
                    });

                    await loadSchedules();
                } catch (error) {
                    message.error(error instanceof Error ? error.message : '掛號失敗');
                } finally {
                    setBookingId(null);
                }
            },
        });
    };

    const patientColumns: ColumnsType<StaffPatient> = [
        { title: '姓名', dataIndex: 'name', key: 'name' },
        { title: '身分證字號', dataIndex: 'id_number', key: 'id_number' },
        { title: '電話', dataIndex: 'phone', key: 'phone', render: (v) => v || '-' },
        {
            title: '操作',
            key: 'action',
            render: (_, record) => (
                <Button
                    size="small"
                    type={selectedPatient?.patient_id === record.patient_id ? 'primary' : 'default'}
                    onClick={() => setSelectedPatient(record)}
                >
                    {selectedPatient?.patient_id === record.patient_id ? '已選擇' : '選擇病患'}
                </Button>
            ),
        },
    ];

    const scheduleColumns: ColumnsType<StaffSchedule> = [
        { title: '日期', dataIndex: 'schedule_date', key: 'date' },
        {
            title: '時段',
            dataIndex: 'session_period',
            key: 'session',
            render: (value) => SESSION_LABELS[value as keyof typeof SESSION_LABELS],
        },
        { title: '科別', dataIndex: ['department', 'name'], key: 'department' },
        { title: '醫師', dataIndex: ['doctor', 'name'], key: 'doctor' },
        { title: '名額', dataIndex: 'quota', key: 'quota' },
        {
            title: '剩餘名額',
            dataIndex: 'remaining',
            key: 'remaining',
            render: (value: number) => <Tag color="green">{value}</Tag>,
        },
        {
            title: '操作',
            key: 'action',
            render: (_, record) => (
                <Button
                    type="primary"
                    size="small"
                    loading={bookingId === record.schedule_id}
                    disabled={bookingId !== null}
                    onClick={() => handleBooking(record)}
                >
                    現場掛號
                </Button>
            ),
        },
    ];

    // 初次載入科別
    useEffect(() => {
        void loadDepartments();
    }, []);

    return (
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Card title="第一步：搜尋並選擇病患">
                <Form form={searchForm} layout="vertical" onFinish={handlePatientSearch}>
                    <Space wrap align="start">
                        <Form.Item label="姓名" name="name">
                            <Input placeholder="病患姓名" allowClear />
                        </Form.Item>
                        <Form.Item label="身分證字號" name="id_number">
                            <Input placeholder="身分證字號" allowClear />
                        </Form.Item>
                        <Form.Item label="電話" name="phone">
                            <Input placeholder="聯絡電話" allowClear />
                        </Form.Item>
                        <Form.Item label=" ">
                            <Button type="primary" htmlType="submit" loading={searching}>
                                搜尋病患
                            </Button>
                        </Form.Item>
                    </Space>
                </Form>

                {selectedPatient && (
                    <Alert
                        type="success"
                        showIcon
                        message={`目前選擇：${selectedPatient.name}（${selectedPatient.id_number}）`}
                        style={{ marginBottom: 16 }}
                    />
                )}

                <Table
                    rowKey="patient_id"
                    columns={patientColumns}
                    dataSource={patients}
                    loading={searching}
                    pagination={{ pageSize: 5 }}
                    scroll={{ x: 650 }}
                    locale={{ emptyText: '請先搜尋病患' }}
                />
            </Card>

            <Card title="第二步：選擇門診時段">
                <Space wrap style={{ marginBottom: 20 }}>
                    <DatePicker
                        value={date}
                        disabledDate={(current) => current.isBefore(dayjs(), 'day')}
                        onChange={(value) => value && setDate(value)}
                    />

                    <Select
                        allowClear
                        placeholder="選擇科別"
                        style={{ width: 160 }}
                        value={deptId}
                        onChange={handleDepartmentChange}
                        options={departments.map((item) => ({
                            value: item.dept_id,
                            label: item.name,
                        }))}
                    />

                    <Select
                        allowClear
                        placeholder="選擇醫師"
                        style={{ width: 160 }}
                        value={doctorId}
                        onChange={setDoctorId}
                        disabled={!deptId}
                        options={doctors.map((item) => ({
                            value: item.doctor_id,
                            label: item.name,
                        }))}
                    />

                    <Button
                        type="primary"
                        onClick={loadSchedules}
                        loading={loadingSchedules}
                    >
                        查詢門診
                    </Button>
                </Space>

                {!selectedPatient && (
                    <Alert
                        type="warning"
                        showIcon
                        message="請先選擇病患，再進行現場掛號"
                        style={{ marginBottom: 16 }}
                    />
                )}

                <Table
                    rowKey="schedule_id"
                    columns={scheduleColumns}
                    dataSource={schedules}
                    loading={loadingSchedules}
                    pagination={{ pageSize: 10 }}
                    scroll={{ x: 850 }}
                    locale={{ emptyText: '目前沒有符合條件的可掛號門診' }}
                />
            </Card>
        </Space>
    );
}