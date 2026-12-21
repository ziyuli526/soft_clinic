import { useCallback, useEffect, useState } from 'react';
import {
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
  createAdminDoctor,
  getAdminDepartments,
  getAdminDoctors,
  updateAdminDoctor,
} from '../services/admin';
import type {
  AdminDepartment,
  AdminDoctor,
  AdminDoctorsParams,
  CreateAdminDoctorRequest,
} from '../types/admin';

interface DoctorFormValues {
  name: string;
  email?: string;
  password?: string;
  phone?: string;
  dept_id: number;
  title?: string;
}

export function AdminDoctorsPage() {
  const [doctors, setDoctors] = useState<AdminDoctor[]>([]);
  const [departments, setDepartments] = useState<AdminDepartment[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [departmentFilter, setDepartmentFilter] = useState<number>();
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AdminDoctor | null>(null);
  const [form] = Form.useForm<DoctorFormValues>();

  const loadDepartments = useCallback(async () => {
    try {
      const result = await getAdminDepartments();
      setDepartments(result.data);
    } catch (error) {
      message.error(error instanceof Error ? error.message : '載入科別失敗');
    }
  }, []);

  const loadDoctors = useCallback(async () => {
    setLoading(true);
    try {
      const params: AdminDoctorsParams = { page, per_page: 20, dept_id: departmentFilter };
      const result = await getAdminDoctors(params);
      setDoctors(result.data);
      setTotal(result.total);
    } catch (error) {
      message.error(error instanceof Error ? error.message : '載入醫師失敗');
    } finally {
      setLoading(false);
    }
  }, [departmentFilter, page]);

  useEffect(() => { void loadDepartments(); }, [loadDepartments]);
  useEffect(() => { void loadDoctors(); }, [loadDoctors]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  };

  const openEdit = (doctor: AdminDoctor) => {
    setEditing(doctor);
    form.setFieldsValue({
      name: doctor.name,
      phone: doctor.phone ?? '',
      dept_id: doctor.department.dept_id,
      title: doctor.title ?? '',
    });
    setModalOpen(true);
  };

  const save = async (values: DoctorFormValues) => {
    setSaving(true);
    try {
      if (editing) {
        await updateAdminDoctor(editing.doctor_id, {
          name: values.name.trim(),
          phone: values.phone?.trim() || null,
          dept_id: values.dept_id,
          title: values.title?.trim() || null,
        });
        message.success('醫師資料已更新');
      } else {
        const payload: CreateAdminDoctorRequest = {
          name: values.name.trim(),
          email: values.email?.trim() ?? '',
          password: values.password ?? '',
          phone: values.phone?.trim() || null,
          dept_id: values.dept_id,
          title: values.title?.trim() || null,
        };
        await createAdminDoctor(payload);
        message.success('醫師帳號已建立');
      }
      setModalOpen(false);
      form.resetFields();
      await loadDoctors();
    } catch (error) {
      message.error(error instanceof Error ? error.message : '儲存醫師資料失敗');
    } finally {
      setSaving(false);
    }
  };

  const columns: ColumnsType<AdminDoctor> = [
    { title: '姓名', dataIndex: 'name', key: 'name' },
    { title: 'Email', dataIndex: 'email', key: 'email' },
    { title: '電話', dataIndex: 'phone', key: 'phone', render: (value: string | null) => value || '-' },
    { title: '職稱', dataIndex: 'title', key: 'title', render: (value: string | null) => value || '-' },
    { title: '科別', dataIndex: ['department', 'name'], key: 'department' },
    {
      title: '狀態', dataIndex: 'is_active', key: 'is_active',
      render: (value: number) => <Tag color={value ? 'green' : 'default'}>{value ? '啟用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'actions',
      render: (_, doctor) => <Button size="small" onClick={() => openEdit(doctor)}>編輯</Button>,
    },
  ];

  return (
    <Card
      title="醫師管理"
      extra={<Button type="primary" onClick={openCreate} disabled={departments.length === 0}>新增醫師</Button>}
    >
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          placeholder="全部科別"
          style={{ width: 220 }}
          value={departmentFilter}
          onChange={(value?: number) => { setDepartmentFilter(value); setPage(1); }}
          options={departments.map((department) => ({ value: department.dept_id, label: department.name }))}
        />
      </Space>
      <Table<AdminDoctor>
        rowKey="doctor_id"
        columns={columns}
        dataSource={doctors}
        loading={loading}
        scroll={{ x: 850 }}
        locale={{ emptyText: '目前沒有醫師資料' }}
        pagination={{ current: page, pageSize: 20, total, onChange: setPage, showSizeChanger: false }}
      />
      <Modal
        title={editing ? '編輯醫師' : '新增醫師'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saving}
        okText="儲存"
        cancelText="取消"
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={save}>
          <Form.Item
            name="name"
            label="姓名"
            rules={[{ required: true, whitespace: true, message: '請輸入姓名' }, { max: 100, message: '姓名最多 100 字' }]}
          >
            <Input maxLength={100} />
          </Form.Item>
          {!editing && (
            <>
              <Form.Item
                name="email"
                label="Email"
                rules={[{ required: true, type: 'email', message: '請輸入有效 Email' }]}
              >
                <Input />
              </Form.Item>
              <Form.Item
                name="password"
                label="初始密碼"
                rules={[{ required: true, min: 6, max: 72, message: '密碼長度需為 6 至 72 字元' }]}
              >
                <Input.Password maxLength={72} />
              </Form.Item>
            </>
          )}
          <Form.Item name="phone" label="電話">
            <Input placeholder="選填" />
          </Form.Item>
          <Form.Item name="dept_id" label="科別" rules={[{ required: true, message: '請選擇科別' }]}>
            <Select options={departments.map((department) => ({ value: department.dept_id, label: department.name }))} />
          </Form.Item>
          <Form.Item name="title" label="職稱">
            <Input maxLength={100} placeholder="選填" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
