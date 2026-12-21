import { useCallback, useEffect, useState } from 'react';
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
import { useAuth } from '../hooks/useAuth';
import { createAdminUser, getAdminUsers, updateAdminUser } from '../services/admin';
import type {
  AdminManagedRole,
  AdminUser,
  AdminUsersParams,
  CreateAdminUserRequest,
  UpdateAdminUserRequest,
} from '../types/admin';
import type { UserRole } from '../types/auth';

interface UserFormValues {
  role: AdminManagedRole;
  name: string;
  email?: string;
  password?: string;
  phone?: string;
}

const ROLE_LABELS: Record<UserRole, string> = {
  patient: '病患',
  counter: '櫃檯',
  doctor: '醫師',
  admin: '管理員',
};

export function AdminUsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [filterRole, setFilterRole] = useState<UserRole>();
  const [filterActive, setFilterActive] = useState<0 | 1>();
  const [keywordInput, setKeywordInput] = useState('');
  const [appliedKeyword, setAppliedKeyword] = useState('');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AdminUser | null>(null);
  const [form] = Form.useForm<UserFormValues>();

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const params: AdminUsersParams = {
        page,
        per_page: 20,
        role: filterRole,
        is_active: filterActive,
        keyword: appliedKeyword || undefined,
      };
      const result = await getAdminUsers(params);
      setUsers(result.data);
      setTotal(result.total);
    } catch (error) {
      message.error(error instanceof Error ? error.message : '載入帳號失敗');
    } finally {
      setLoading(false);
    }
  }, [appliedKeyword, filterActive, filterRole, page]);

  useEffect(() => { void loadUsers(); }, [loadUsers]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ role: 'counter' });
    setModalOpen(true);
  };

  const openEdit = (record: AdminUser) => {
    setEditing(record);
    form.setFieldsValue({
      name: record.name,
      phone: record.phone ?? '',
      role: record.role === 'admin' ? 'admin' : 'counter',
    });
    setModalOpen(true);
  };

  const save = async (values: UserFormValues) => {
    setSaving(true);
    try {
      if (editing) {
        const isSelf = editing.user_id === currentUser?.user_id;
        const payload: UpdateAdminUserRequest = {
          name: values.name.trim(),
          phone: values.phone?.trim() || null,
          ...(!isSelf && (editing.role === 'admin' || editing.role === 'counter')
            ? { role: values.role }
            : {}),
        };
        await updateAdminUser(editing.user_id, payload);
        message.success('帳號資料已更新');
      } else {
        const payload: CreateAdminUserRequest = {
          role: values.role,
          name: values.name.trim(),
          email: values.email?.trim() ?? '',
          password: values.password ?? '',
          phone: values.phone?.trim() || null,
        };
        await createAdminUser(payload);
        message.success('帳號已建立');
      }
      setModalOpen(false);
      form.resetFields();
      await loadUsers();
    } catch (error) {
      message.error(error instanceof Error ? error.message : '儲存帳號失敗');
    } finally {
      setSaving(false);
    }
  };

  const confirmActiveChange = (record: AdminUser) => {
    const nextActive: 0 | 1 = record.is_active ? 0 : 1;
    const verb = nextActive ? '啟用' : '停用';
    Modal.confirm({
      title: `確認${verb}帳號？`,
      content: `確定${verb}${record.name}（${record.email}）的帳號？`,
      okText: `確認${verb}`,
      okButtonProps: nextActive ? undefined : { danger: true },
      cancelText: '取消',
      onOk: async () => {
        try {
          await updateAdminUser(record.user_id, { is_active: nextActive });
          message.success(`帳號已${verb}`);
          await loadUsers();
        } catch (error) {
          message.error(error instanceof Error ? error.message : `${verb}帳號失敗`);
        }
      },
    });
  };

  const isManagedRole = (role: UserRole) => role === 'admin' || role === 'counter';

  const columns: ColumnsType<AdminUser> = [
    { title: '姓名', dataIndex: 'name', key: 'name' },
    { title: 'Email', dataIndex: 'email', key: 'email' },
    { title: '電話', dataIndex: 'phone', key: 'phone', render: (value: string | null) => value || '-' },
    { title: '角色', dataIndex: 'role', key: 'role', render: (role: UserRole) => ROLE_LABELS[role] },
    {
      title: '狀態', dataIndex: 'is_active', key: 'is_active',
      render: (active: number) => <Tag color={active ? 'green' : 'default'}>{active ? '啟用' : '停用'}</Tag>,
    },
    { title: '建立時間', dataIndex: 'created_at', key: 'created_at' },
    {
      title: '操作', key: 'actions', width: 190,
      render: (_, record) => {
        const isSelf = record.user_id === currentUser?.user_id;
        return (
          <Space wrap>
            <Button size="small" onClick={() => openEdit(record)}>編輯</Button>
            <Button
              size="small"
              type={record.is_active ? 'default' : 'primary'}
              danger={Boolean(record.is_active)}
              disabled={isSelf}
              title={isSelf ? '不能停用自己' : undefined}
              onClick={() => confirmActiveChange(record)}
            >
              {record.is_active ? '停用' : '啟用'}
            </Button>
          </Space>
        );
      },
    },
  ];

  return (
    <Card
      title="帳號管理"
      extra={<Button type="primary" onClick={openCreate}>新增帳號</Button>}
    >
      <Space wrap style={{ marginBottom: 16 }}>
        <Select
          allowClear
          placeholder="全部角色"
          style={{ width: 150 }}
          value={filterRole}
          onChange={(value?: UserRole) => { setFilterRole(value); setPage(1); }}
          options={Object.entries(ROLE_LABELS).map(([value, label]) => ({ value, label }))}
        />
        <Select
          allowClear
          placeholder="全部狀態"
          style={{ width: 130 }}
          value={filterActive}
          onChange={(value?: 0 | 1) => { setFilterActive(value); setPage(1); }}
          options={[{ value: 1, label: '啟用' }, { value: 0, label: '停用' }]}
        />
        <Input.Search
          allowClear
          placeholder="姓名或 Email"
          value={keywordInput}
          onChange={(event) => setKeywordInput(event.target.value)}
          onSearch={(value) => { setAppliedKeyword(value.trim()); setPage(1); }}
          style={{ width: 260 }}
        />
        <Button onClick={() => {
          setFilterRole(undefined);
          setFilterActive(undefined);
          setKeywordInput('');
          setAppliedKeyword('');
          setPage(1);
        }}>清除篩選</Button>
      </Space>

      <Table<AdminUser>
        rowKey="user_id"
        columns={columns}
        dataSource={users}
        loading={loading}
        scroll={{ x: 950 }}
        locale={{ emptyText: '目前沒有符合條件的帳號' }}
        pagination={{ current: page, pageSize: 20, total, onChange: setPage, showSizeChanger: false }}
      />

      <Modal
        title={editing ? '編輯帳號' : '新增帳號'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saving}
        okText="儲存"
        cancelText="取消"
        destroyOnHidden
      >
        {editing?.user_id === currentUser?.user_id && (
          <Alert
            type="info"
            showIcon
            message="不能變更自己的角色或停用自己；姓名及電話仍可編輯。"
            style={{ marginBottom: 16 }}
          />
        )}
        {editing && !isManagedRole(editing.role) && (
          <Alert
            type="info"
            showIcon
            message="此角色不能透過帳號管理頁變更角色，可編輯姓名及電話。"
            style={{ marginBottom: 16 }}
          />
        )}
        <Form form={form} layout="vertical" onFinish={save}>
          {!editing && (
            <Form.Item name="role" label="角色" rules={[{ required: true, message: '請選擇角色' }]}>
              <Select options={[{ value: 'counter', label: '櫃檯' }, { value: 'admin', label: '管理員' }]} />
            </Form.Item>
          )}
          {editing && isManagedRole(editing.role) && (
            <Form.Item name="role" label="角色" rules={[{ required: true, message: '請選擇角色' }]}>
              <Select
                disabled={editing.user_id === currentUser?.user_id}
                options={[{ value: 'counter', label: '櫃檯' }, { value: 'admin', label: '管理員' }]}
              />
            </Form.Item>
          )}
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
                rules={[
                  { required: true, message: '請輸入密碼' },
                  { min: 6, message: '密碼至少 6 字元' },
                  {
                    validator: async (_, value?: string) => {
                      if (value && new TextEncoder().encode(value).length > 72) {
                        throw new Error('密碼 UTF-8 編碼長度不可超過 72 bytes');
                      }
                    },
                  },
                ]}
              >
                <Input.Password />
              </Form.Item>
            </>
          )}
          <Form.Item
            name="phone"
            label="電話"
            rules={[
              {
                validator: async (_, value?: string) => {
                  const normalized = (value ?? '').replace(/[- ]/g, '');
                  if (normalized && !/^\+?[0-9]{8,15}$/.test(normalized)) {
                    throw new Error('電話需為 8 至 15 位數字，可含開頭 +');
                  }
                },
              },
            ]}
          >
            <Input placeholder="選填" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
