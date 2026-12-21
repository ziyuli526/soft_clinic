import { useCallback, useEffect, useState } from 'react';
import { Button, Card, Form, Input, Modal, Space, Table, message } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
  createAdminDepartment,
  deleteAdminDepartment,
  getAdminDepartments,
  updateAdminDepartment,
} from '../services/admin';
import type { AdminDepartment, CreateAdminDepartmentRequest } from '../types/admin';

export function AdminDepartmentsPage() {
  const [departments, setDepartments] = useState<AdminDepartment[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AdminDepartment | null>(null);
  const [form] = Form.useForm<CreateAdminDepartmentRequest>();

  const loadDepartments = useCallback(async () => {
    setLoading(true);
    try {
      const result = await getAdminDepartments();
      setDepartments(result.data);
    } catch (error) {
      message.error(error instanceof Error ? error.message : '載入科別失敗');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadDepartments(); }, [loadDepartments]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  };

  const openEdit = (department: AdminDepartment) => {
    setEditing(department);
    form.setFieldsValue({ name: department.name, description: department.description ?? '' });
    setModalOpen(true);
  };

  const save = async (values: CreateAdminDepartmentRequest) => {
    setSaving(true);
    try {
      const payload = { name: values.name.trim(), description: values.description?.trim() || null };
      if (editing) {
        await updateAdminDepartment(editing.dept_id, payload);
        message.success('科別已更新');
      } else {
        await createAdminDepartment(payload);
        message.success('科別已新增');
      }
      setModalOpen(false);
      form.resetFields();
      await loadDepartments();
    } catch (error) {
      message.error(error instanceof Error ? error.message : '儲存科別失敗');
    } finally {
      setSaving(false);
    }
  };

  const remove = (department: AdminDepartment) => {
    Modal.confirm({
      title: `刪除科別「${department.name}」？`,
      content: '此操作無法復原。若科別仍有醫師，系統會拒絕刪除並顯示原因。',
      okText: '刪除',
      okButtonProps: { danger: true },
      cancelText: '取消',
      onOk: async () => {
        try {
          await deleteAdminDepartment(department.dept_id);
          message.success('科別已刪除');
          await loadDepartments();
        } catch (error) {
          message.error(error instanceof Error ? error.message : '刪除科別失敗');
        }
      },
    });
  };

  const columns: ColumnsType<AdminDepartment> = [
    { title: '科別名稱', dataIndex: 'name', key: 'name' },
    { title: '科別介紹', dataIndex: 'description', key: 'description', render: (value: string | null) => value || '-' },
    {
      title: '操作', key: 'actions', width: 170,
      render: (_, department) => (
        <Space>
          <Button size="small" onClick={() => openEdit(department)}>編輯</Button>
          <Button size="small" danger onClick={() => remove(department)}>刪除</Button>
        </Space>
      ),
    },
  ];

  return (
    <Card
      title="科別管理"
      extra={<Button type="primary" onClick={openCreate}>新增科別</Button>}
    >
      <Table<AdminDepartment>
        rowKey="dept_id"
        columns={columns}
        dataSource={departments}
        loading={loading}
        pagination={{ pageSize: 10 }}
        locale={{ emptyText: '目前沒有科別資料' }}
        scroll={{ x: 600 }}
      />
      <Modal
        title={editing ? '編輯科別' : '新增科別'}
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
            label="科別名稱"
            rules={[{ required: true, whitespace: true, message: '請輸入科別名稱' }, { max: 100, message: '科別名稱最多 100 字' }]}
          >
            <Input maxLength={100} />
          </Form.Item>
          <Form.Item name="description" label="科別介紹" rules={[{ max: 65535, message: '科別介紹過長' }]}>
            <Input.TextArea rows={4} maxLength={65535} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
