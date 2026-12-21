import { useCallback, useEffect, useState } from 'react';
import {
    Button,
    Card,
    DatePicker,
    Grid,
    Modal,
    Select,
    Space,
    Table,
    Tag,
    message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import dayjs from 'dayjs';
import {
    cancelStaffAppointment,
    checkInAppointment,
    getStaffAppointments,
    markAppointmentNoShow,
} from '../services/staff';
import {
    APPT_STATUS_LABELS,
    APPT_STATUS_COLORS,
    SESSION_LABELS,
    type ApptStatus,
} from '../types/clinic';
import type { StaffAppointment } from '../types/staff';

export function CounterAppointmentsPage() {
    const screens = Grid.useBreakpoint();
    const [appointments, setAppointments] = useState<StaffAppointment[]>([]);
    const [loading, setLoading] = useState(false);
    const [date, setDate] = useState(dayjs());
    const [status, setStatus] = useState<ApptStatus | undefined>();
    const [page, setPage] = useState(1);
    const [total, setTotal] = useState(0);

    const loadAppointments = useCallback(async () => {
        setLoading(true);
        try {
            const result = await getStaffAppointments({
                date: date.format('YYYY-MM-DD'),
                status,
                page,
                per_page: 20,
            });
            setAppointments(result.data);
            setTotal(result.total);
        } catch (error) {
            message.error(error instanceof Error ? error.message : '查詢掛號失敗');
        } finally {
            setLoading(false);
        }
    }, [date, status, page]);

    useEffect(() => {
        void loadAppointments();
    }, [loadAppointments]);

    const confirmAction = (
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
                try {
                    await action();
                    message.success(successText);
                    await loadAppointments();
                } catch (error) {
                    message.error(error instanceof Error ? error.message : '操作失敗，請稍後再試');
                }
            },
        });
    };

    const columns: ColumnsType<StaffAppointment> = [
        {
            title: '號碼',
            dataIndex: 'queue_no',
            key: 'queue_no',
            width: 75,
        },
        {
            title: '病患姓名',
            dataIndex: ['patient', 'name'],
            key: 'patient',
        },
        {
            title: '狀態',
            dataIndex: 'status',
            key: 'status',
            render: (value: ApptStatus) => (
                <Tag color={APPT_STATUS_COLORS[value]}>
                    {APPT_STATUS_LABELS[value]}
                </Tag>
            ),
        },
        {
            title: '聯絡電話',
            dataIndex: ['patient', 'phone'],
            key: 'phone',
            render: (value: string | null) => value || '-',
        },
        {
            title: '看診科別',
            dataIndex: ['schedule', 'department', 'name'],
            key: 'department',
        },
        {
            title: '看診醫師',
            dataIndex: ['schedule', 'doctor', 'name'],
            key: 'doctor',
        },
        {
            title: '時段',
            dataIndex: ['schedule', 'session_period'],
            key: 'session',
            render: (value: keyof typeof SESSION_LABELS) =>
                SESSION_LABELS[value] ?? value,
        },
        {
            title: '來源',
            dataIndex: 'source',
            key: 'source',
            render: (value: string) => value === 'online' ? '線上掛號' : '現場掛號',
        },
        {
            title: '操作',
            key: 'actions',
            fixed: screens.md ? 'right' : undefined,
            width: 230,
            render: (_, record) => (
                <Space wrap>
                    {(record.status === 'booked' || record.status === 'no_show') && (
                        <Button
                            type="primary"
                            size="small"
                            onClick={() => confirmAction(
                                '確認病患報到',
                                () => checkInAppointment(record.appt_id),
                                '報到成功'
                            )}
                        >
                            報到
                        </Button>
                    )}

                    {record.status === 'booked' && (
                        <Button
                            danger
                            size="small"
                            onClick={() => confirmAction(
                                '取消掛號',
                                () => cancelStaffAppointment(record.appt_id),
                                '已取消掛號'
                            )}
                        >
                            取消
                        </Button>
                    )}

                    {(record.status === 'booked' || record.status === 'checked_in') && (
                        <Button
                            size="small"
                            onClick={() => confirmAction(
                                '標記未到診',
                                () => markAppointmentNoShow(record.appt_id),
                                '已標記未到診'
                            )}
                        >
                            未到診
                        </Button>
                    )}
                </Space>
            ),
        },
    ];

    return (
        <Card title="櫃檯掛號管理">
            <Space wrap style={{ marginBottom: 20 }}>
                <DatePicker
                    value={date}
                    onChange={(value) => {
                        if (value) {
                            setDate(value);
                            setPage(1);
                        }
                    }}
                    allowClear={false}
                />

                <Select
                    allowClear
                    placeholder="全部掛號狀態"
                    style={{ width: 150 }}
                    value={status}
                    onChange={(value) => {
                        setStatus(value);
                        setPage(1);
                    }}
                    options={Object.entries(APPT_STATUS_LABELS).map(([value, label]) => ({
                        value,
                        label,
                    }))}
                />

                <Button onClick={() => void loadAppointments()}>
                    重新整理
                </Button>
            </Space>

            <Table
                rowKey="appt_id"
                columns={columns}
                dataSource={appointments}
                loading={loading}
                scroll={{ x: 'max-content' }}
                pagination={{
                    current: page,
                    pageSize: 20,
                    total,
                    showSizeChanger: false,
                    onChange: (nextPage) => setPage(nextPage),
                }}
                locale={{ emptyText: '目前沒有符合條件的掛號資料' }}
            />
        </Card>
    );
}
