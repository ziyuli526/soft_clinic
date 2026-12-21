import { useEffect, useState } from 'react';
import {
    Button,
    Card,
    DatePicker,
    Select,
    Space,
    Table,
    Tag,
    message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import dayjs from 'dayjs';
import {
    getDepartments,
    getDoctors,
} from '../services/clinic';
import { getStaffSchedules } from '../services/staff';
import {
    SESSION_LABELS,
} from '../types/clinic';
import type {
    Department,
    Doctor,
} from '../types/clinic';
import type {
    StaffSchedule,
    StaffSchedulesParams,
} from '../types/staff';

export function CounterSchedulesPage() {
    const [schedules, setSchedules] = useState<StaffSchedule[]>([]);
    const [departments, setDepartments] = useState<Department[]>([]);
    const [doctors, setDoctors] = useState<Doctor[]>([]);
    const [loading, setLoading] = useState(false);

    const [date, setDate] = useState(dayjs());
    const [deptId, setDeptId] = useState<number | undefined>();
    const [doctorId, setDoctorId] = useState<number | undefined>();

    const loadOptions = async () => {
        try {
            const [deptResult] = await Promise.all([
                getDepartments(),
            ]);
            setDepartments(deptResult.data);
        } catch (error) {
            message.error(error instanceof Error ? error.message : '載入科別失敗');
        }
    };

    const loadSchedules = async () => {
        setLoading(true);

        try {
            const params: StaffSchedulesParams = {
                date: date.format('YYYY-MM-DD'),
                dept_id: deptId,
                doctor_id: doctorId,
                page: 1,
                per_page: 100,
            };

            const result = await getStaffSchedules(params);
            setSchedules(result.data);
        } catch (error) {
            message.error(error instanceof Error ? error.message : '查詢門診失敗');
        } finally {
            setLoading(false);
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

    useEffect(() => {
        void loadOptions();
    }, []);

    useEffect(() => {
        void loadSchedules();
    }, [date, deptId, doctorId]);

    const columns: ColumnsType<StaffSchedule> = [
        {
            title: '日期',
            dataIndex: 'schedule_date',
            key: 'date',
        },
        {
            title: '時段',
            dataIndex: 'session_period',
            key: 'session',
            render: (value) => SESSION_LABELS[value as keyof typeof SESSION_LABELS],
        },
        {
            title: '科別',
            dataIndex: ['department', 'name'],
            key: 'department',
        },
        {
            title: '醫師',
            dataIndex: ['doctor', 'name'],
            key: 'doctor',
        },
        {
            title: '總名額',
            dataIndex: 'quota',
            key: 'quota',
        },
        {
            title: '剩餘名額',
            dataIndex: 'remaining',
            key: 'remaining',
            render: (value: number) => (
                <Tag color={value > 0 ? 'green' : 'red'}>
                    {value}
                </Tag>
            ),
        },
        {
            title: '已掛號',
            dataIndex: 'booked_count',
            key: 'booked',
        },
        {
            title: '已報到',
            dataIndex: 'checked_in_count',
            key: 'checked_in',
        },
        {
            title: '候診人數',
            dataIndex: 'waiting',
            key: 'waiting',
        },
        {
            title: '目前看診號碼',
            dataIndex: 'current_no',
            key: 'current_no',
            render: (value: number | null) => value ?? '-',
        },
        {
            title: '門診狀態',
            key: 'status',
            render: (_, record) => {
                if (!record.is_active) {
                    return <Tag color="red">已停診</Tag>;
                }

                if (record.is_ended) {
                    return <Tag>已結束</Tag>;
                }

                return <Tag color="green">開診中</Tag>;
            },
        },
    ];

    return (
        <Card title="門診時段查詢">
            <Space wrap style={{ marginBottom: 20 }}>
                <DatePicker
                    value={date}
                    onChange={(value) => {
                        if (value) setDate(value);
                    }}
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

                <Button onClick={() => void loadSchedules()}>
                    重新整理
                </Button>
            </Space>

            <Table
                rowKey="schedule_id"
                columns={columns}
                dataSource={schedules}
                loading={loading}
                size="small"
                scroll={{ x: 'max-content' }}
                pagination={{ pageSize: 10, hideOnSinglePage: true }}
                locale={{
                    emptyText: '目前沒有門診排班資料',
                }}
            />
        </Card>
    );
}