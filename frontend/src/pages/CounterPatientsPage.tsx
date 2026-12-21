import { useState } from 'react';
import {
    Alert,
    Button,
    Card,
    Form,
    Input,
    Modal,
    Select,
    Space,
    Table,
    Tag,
    message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
    createPatient,
    searchPatients,
} from '../services/staff';
import {
    GENDER_LABELS,
    type Gender,
} from '../types/clinic';
import type {
    CreatePatientRequest,
    StaffPatient,
} from '../types/staff';

export function CounterPatientsPage() {
    const [patients, setPatients] = useState<StaffPatient[]>([]);
    const [loading, setLoading] = useState(false);
    const [creating, setCreating] = useState(false);
    const [modalOpen, setModalOpen] = useState(false);
    const [searchForm] = Form.useForm();
    const [createForm] = Form.useForm();

    const handleSearch = async () => {
        const values = searchForm.getFieldsValue();
        const params = Object.fromEntries(
            Object.entries(values).filter(
                ([, value]) => typeof value === 'string' && value.trim() !== ''
            )
        );

        if (Object.keys(params).length === 0) {
            message.warning('請輸入身分證字號、姓名或電話');
            return;
        }

        setLoading(true);
        try {
            const result = await searchPatients(params);
            setPatients(result.data);
            if (result.data.length === 0) {
                message.info('查無符合條件的病患');
            }
        } catch (error) {
            message.error(error instanceof Error ? error.message : '查詢失敗');
        } finally {
            setLoading(false);
        }
    };

    const handleCreate = async (values: CreatePatientRequest) => {
        setCreating(true);
        try {
            await createPatient(values);
            message.success('病患建檔成功');
            setModalOpen(false);
            createForm.resetFields();

            searchForm.setFieldsValue({
                id_number: values.id_number,
                name: undefined,
                phone: undefined,
            });
            await handleSearch();
        } catch (error) {
            message.error(error instanceof Error ? error.message : '建檔失敗');
        } finally {
            setCreating(false);
        }
    };

    const columns: ColumnsType<StaffPatient> = [
        {
            title: '姓名',
            dataIndex: 'name',
            key: 'name',
        },
        {
            title: '身分證字號',
            dataIndex: 'id_number',
            key: 'id_number',
        },
        {
            title: '生日',
            dataIndex: 'birthday',
            key: 'birthday',
        },
        {
            title: '電話',
            dataIndex: 'phone',
            key: 'phone',
            render: (value: string | null) => value || '-',
        },
        {
            title: '性別',
            dataIndex: 'gender',
            key: 'gender',
            render: (value: Gender | null) =>
                value ? GENDER_LABELS[value] : '-',
        },
        {
            title: '帳號狀態',
            dataIndex: 'has_account',
            key: 'has_account',
            render: (value: boolean) => (
                <Tag color={value ? 'green' : 'default'}>
                    {value ? '已有帳號' : '現場建檔'}
                </Tag>
            ),
        },
    ];

    return (
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Card title="病患查詢">
                <Form form={searchForm} layout="vertical" onFinish={handleSearch}>
                    <Space wrap align="start" style={{ width: '100%' }}>
                        <Form.Item label="身分證字號" name="id_number">
                            <Input placeholder="請輸入身分證字號" allowClear />
                        </Form.Item>

                        <Form.Item label="姓名" name="name">
                            <Input placeholder="請輸入姓名" allowClear />
                        </Form.Item>

                        <Form.Item label="電話" name="phone">
                            <Input placeholder="請輸入電話" allowClear />
                        </Form.Item>

                        <Form.Item label=" ">
                            <Space>
                                <Button type="primary" htmlType="submit" loading={loading}>
                                    查詢
                                </Button>
                                <Button onClick={() => {
                                    searchForm.resetFields();
                                    setPatients([]);
                                }}>
                                    清除
                                </Button>
                            </Space>
                        </Form.Item>
                    </Space>
                </Form>

                <Alert
                    message="請至少輸入一項查詢條件"
                    type="info"
                    showIcon
                    style={{ marginBottom: 16 }}
                />

                <Table
                    rowKey="patient_id"
                    columns={columns}
                    dataSource={patients}
                    loading={loading}
                    scroll={{ x: 850 }}
                    pagination={{ pageSize: 10 }}
                    locale={{ emptyText: '尚無查詢結果' }}
                />
            </Card>

            <Card title="現場病患建檔">
                <Button type="primary" onClick={() => setModalOpen(true)}>
                    新增病患
                </Button>
            </Card>

            <Modal
                title="新增病患資料"
                open={modalOpen}
                onCancel={() => {
                    setModalOpen(false);
                    createForm.resetFields();
                }}
                onOk={() => createForm.submit()}
                confirmLoading={creating}
                destroyOnHidden
            >
                <Form
                    form={createForm}
                    layout="vertical"
                    onFinish={handleCreate}
                >
                    <Form.Item
                        label="姓名"
                        name="name"
                        rules={[{ required: true, message: '請輸入姓名' }]}
                    >
                        <Input />
                    </Form.Item>

                    <Form.Item
                        label="身分證字號"
                        name="id_number"
                        rules={[{ required: true, message: '請輸入身分證字號' }]}
                    >
                        <Input />
                    </Form.Item>

                    <Form.Item
                        label="出生日期"
                        name="birthday"
                        rules={[{ required: true, message: '請選擇出生日期' }]}
                    >
                        <Input type="date" />
                    </Form.Item>

                    <Form.Item label="電話" name="phone">
                        <Input />
                    </Form.Item>

                    <Form.Item label="性別" name="gender">
                        <Select
                            allowClear
                            placeholder="請選擇性別"
                            options={Object.entries(GENDER_LABELS).map(([value, label]) => ({
                                value,
                                label,
                            }))}
                        />
                    </Form.Item>
                </Form>
            </Modal>
        </Space>
    );
}