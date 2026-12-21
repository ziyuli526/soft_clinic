import { useEffect, useState } from 'react';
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
    Typography,
    message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import dayjs from 'dayjs';

import {
    getStaffPayments,
    collectPayment,
} from '../services/staff';

import type {
    StaffPayment,
    PaymentStatus,
    PaymentMethod,
} from '../types/staff';

import { SESSION_LABELS } from '../types/clinic';

const { Title, Text } = Typography;

const STATUS_LABELS: Record<PaymentStatus, string> = {
    unpaid: '未繳費',
    paid: '已繳費',
};

const METHOD_LABELS: Record<PaymentMethod, string> = {
    cash: '現金',
    card: '信用卡',
    mobile: '行動支付',
};

export default function CounterPaymentsPage() {
    const screens = Grid.useBreakpoint();
    const [payments, setPayments] = useState<StaffPayment[]>([]);
    const [loading, setLoading] = useState(false);
    const [collectingId, setCollectingId] = useState<number | null>(null);

    const [status, setStatus] = useState<PaymentStatus | undefined>('unpaid');
    const [date, setDate] = useState<string | undefined>(undefined);

    const [page, setPage] = useState(1);
    const [pageSize, setPageSize] = useState(20);
    const [total, setTotal] = useState(0);

    // 收費確認視窗
    const [selectedPayment, setSelectedPayment] =
        useState<StaffPayment | null>(null);

    const [paymentMethod, setPaymentMethod] =
        useState<PaymentMethod>('cash');

    // 載入繳費資料
    const loadPayments = async () => {
        setLoading(true);

        try {
            const result = await getStaffPayments({
                page,
                per_page: pageSize,
                status,
                date,
            });

            setPayments(result.data);
            setTotal(result.total);
        } catch (error) {
            console.error('載入收費資料失敗：', error);
            message.error('載入收費資料失敗，請稍後再試');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        void loadPayments();
    }, [page, pageSize, status, date]);

    // 開啟收費確認視窗
    const handleCollect = (payment: StaffPayment) => {
        setSelectedPayment(payment);
        setPaymentMethod('cash');
    };

    // 確認收費
    const handleConfirmPayment = async () => {
        if (!selectedPayment) return;

        setCollectingId(selectedPayment.payment_id);

        try {
            await collectPayment(selectedPayment.payment_id, {
                method: paymentMethod,
            });

            message.success('收費成功');

            setSelectedPayment(null);

            await loadPayments();
        } catch (error) {
            console.error('收費失敗：', error);
            message.error('收費失敗，請重新整理後確認付款狀態');
        } finally {
            setCollectingId(null);
        }
    };

    // 表格欄位
    const columns: ColumnsType<StaffPayment> = [
        {
            title: '看診日期',
            dataIndex: ['schedule', 'schedule_date'],
            key: 'schedule_date',
            width: 120,
        },
        {
            title: '診次',
            dataIndex: ['schedule', 'session_period'],
            key: 'session_period',
            width: 90,
            render: (value: keyof typeof SESSION_LABELS) =>
                SESSION_LABELS[value],
        },
        {
            title: '科別',
            dataIndex: ['schedule', 'department', 'name'],
            key: 'department',
            width: 110,
        },
        {
            title: '看診號碼',
            dataIndex: 'queue_no',
            key: 'queue_no',
            width: 90,
            render: (value: number) => `${value} 號`,
        },
        {
            title: '病患姓名',
            dataIndex: ['patient', 'name'],
            key: 'patient',
            width: 110,
        },
        {
            title: '繳費狀態',
            dataIndex: 'status',
            key: 'status',
            width: 100,
            render: (value: PaymentStatus) => (
                <Tag color={value === 'paid' ? 'success' : 'warning'}>
                    {STATUS_LABELS[value]}
                </Tag>
            ),
        },
        {
            title: '付款方式',
            dataIndex: 'method',
            key: 'method',
            width: 110,
            render: (value: PaymentMethod | null) =>
                value ? METHOD_LABELS[value] : '—',
        },
        {
            title: '掛號費',
            dataIndex: 'registration_fee',
            key: 'registration_fee',
            width: 100,
            render: (value: string) =>
                `NT$ ${Number(value).toLocaleString()}`,
        },
        {
            title: '藥費',
            dataIndex: 'drug_fee',
            key: 'drug_fee',
            width: 100,
            render: (value: string) =>
                `NT$ ${Number(value).toLocaleString()}`,
        },
        {
            title: '總金額',
            dataIndex: 'amount',
            key: 'amount',
            width: 110,
            render: (value: string) => (
                <Text strong type="danger">
                    NT$ {Number(value).toLocaleString()}
                </Text>
            ),
        },
        {
            title: '操作',
            key: 'action',
            width: 120,
            fixed: screens.md ? 'right' : undefined,
            render: (_, record) =>
                record.status === 'unpaid' ? (
                    <Button
                        type="primary"
                        size="small"
                        loading={collectingId === record.payment_id}
                        onClick={() => handleCollect(record)}
                    >
                        收費
                    </Button>
                ) : (
                    <Tag color="success">已完成</Tag>
                ),
        },
    ];

    return (
        <div style={{ padding: 24 }}>
            <Title level={3}>櫃檯收費管理</Title>

            {/* 查詢條件 */}
            <Card style={{ marginBottom: 16 }}>
                <Space wrap>
                    <span>繳費狀態：</span>

                    <Select
                        value={status}
                        allowClear
                        placeholder="全部狀態"
                        style={{ width: 130 }}
                        options={[
                            { label: '未繳費', value: 'unpaid' },
                            { label: '已繳費', value: 'paid' },
                        ]}
                        onChange={(value) => {
                            setPage(1);
                            setStatus(value);
                        }}
                    />

                    <span>看診日期：</span>

                    <DatePicker
                        value={date ? dayjs(date) : null}
                        placeholder="全部日期"
                        onChange={(value) => {
                            setPage(1);
                            setDate(
                                value
                                    ? value.format('YYYY-MM-DD')
                                    : undefined
                            );
                        }}
                    />

                    <Button onClick={() => void loadPayments()}>
                        重新整理
                    </Button>
                </Space>
            </Card>

            {/* 繳費資料 */}
            <Card>
                <div style={{ marginBottom: 16 }}>
                    <Text type="secondary">
                        共 {total} 筆繳費紀錄
                    </Text>
                </div>

                <Table<StaffPayment>
                    rowKey="payment_id"
                    columns={columns}
                    dataSource={payments}
                    loading={loading}
                    scroll={{ x: 'max-content' }}
                    locale={{
                        emptyText: '目前沒有繳費紀錄',
                    }}
                    pagination={{
                        current: page,
                        pageSize,
                        total,
                        showSizeChanger: true,
                        showTotal: (count) => `共 ${count} 筆`,
                        onChange: (newPage, newPageSize) => {
                            setPage(newPage);
                            setPageSize(newPageSize);
                        },
                    }}
                />
            </Card>

            {/* 收費確認視窗 */}
            <Modal
                title="確認收費"
                open={!!selectedPayment}
                onCancel={() => setSelectedPayment(null)}
                onOk={handleConfirmPayment}
                confirmLoading={collectingId !== null}
                okText="確認收費"
                cancelText="取消"
                destroyOnHidden
            >
                {selectedPayment && (
                    <>
                        <p>
                            病患：
                            {selectedPayment.patient.name}
                        </p>

                        <p>
                            看診科別：
                            {selectedPayment.schedule.department.name}
                        </p>

                        <p>
                            看診號碼：
                            {selectedPayment.queue_no} 號
                        </p>

                        <p>
                            應收金額：
                            <Text strong type="danger">
                                NT$ {Number(
                                    selectedPayment.amount
                                ).toLocaleString()}
                            </Text>
                        </p>

                        <p>付款方式：</p>

                        <Select
                            value={paymentMethod}
                            style={{ width: '100%' }}
                            onChange={setPaymentMethod}
                            options={[
                                { label: '現金', value: 'cash' },
                                { label: '信用卡', value: 'card' },
                                { label: '行動支付', value: 'mobile' },
                            ]}
                        />
                    </>
                )}
            </Modal>
        </div>
    );
}