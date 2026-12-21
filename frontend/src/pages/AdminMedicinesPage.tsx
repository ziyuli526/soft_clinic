import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
  createAdminMedicine,
  getAdminMedicines,
  updateAdminMedicine,
} from '../services/admin';
import type {
  AdminMedicine,
  AdminMedicinesParams,
  CreateAdminMedicineRequest,
} from '../types/admin';

interface MedicineFormValues {
  name: string;
  unit: string;
  price: number;
}

export function AdminMedicinesPage() {
  const [medicines, setMedicines] = useState<AdminMedicine[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [filterActive, setFilterActive] = useState<0 | 1>();
  const [keywordInput, setKeywordInput] = useState('');
  const [appliedKeyword, setAppliedKeyword] = useState('');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AdminMedicine | null>(null);
  const [form] = Form.useForm<MedicineFormValues>();

  const loadMedicines = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const params: AdminMedicinesParams = {
        page,
        per_page: 20,
        keyword: appliedKeyword || undefined,
        is_active: filterActive,
      };
      const result = await getAdminMedicines(params);
      setMedicines(result.data);
      setTotal(result.total);
    } catch (error) {
      const text = error instanceof Error ? error.message : '載入藥品失敗';
      setLoadError(text);
      message.error(text);
    } finally {
      setLoading(false);
    }
  }, [appliedKeyword, filterActive, page]);

  useEffect(() => { void loadMedicines(); }, [loadMedicines]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  };

  const openEdit = (medicine: AdminMedicine) => {
    setEditing(medicine);
    form.setFieldsValue({
      name: medicine.name,
      unit: medicine.unit,
      price: Number(medicine.price),
    });
    setModalOpen(true);
  };

  const save = async (values: MedicineFormValues) => {
    setSaving(true);
    try {
      if (editing) {
        await updateAdminMedicine(editing.medicine_id, {
          name: values.name.trim(),
          unit: values.unit.trim(),
          price: values.price,
        });
        message.success('藥品資料已更新');
      } else {
        const payload: CreateAdminMedicineRequest = {
          name: values.name.trim(),
          unit: values.unit.trim(),
          price: values.price,
        };
        await createAdminMedicine(payload);
        message.success('藥品已新增');
      }
      setModalOpen(false);
      form.resetFields();
      await loadMedicines();
    } catch (error) {
      message.error(error instanceof Error ? error.message : '儲存藥品失敗');
    } finally {
      setSaving(false);
    }
  };

  const confirmActiveChange = (medicine: AdminMedicine) => {
    const nextActive: 0 | 1 = medicine.is_active ? 0 : 1;
    const verb = nextActive ? '啟用' : '停用';
    Modal.confirm({
      title: `確認${verb}藥品？`,
      content: nextActive
        ? `確定啟用「${medicine.name}」？`
        : `確定停用「${medicine.name}」？停用後醫師不能再開立此藥品，既有處方不受影響。`,
      okText: `確認${verb}`,
      okButtonProps: nextActive ? undefined : { danger: true },
      cancelText: '取消',
      onOk: async () => {
        try {
          await updateAdminMedicine(medicine.medicine_id, { is_active: nextActive });
          message.success(`藥品已${verb}`);
          await loadMedicines();
        } catch (error) {
          message.error(error instanceof Error ? error.message : `${verb}藥品失敗`);
        }
      },
    });
  };

  const columns: ColumnsType<AdminMedicine> = [
    { title: '藥品名稱', dataIndex: 'name', key: 'name' },
    { title: '單位', dataIndex: 'unit', key: 'unit' },
    {
      title: '每日劑量單價', dataIndex: 'price', key: 'price', align: 'right',
      render: (price: string) => `$${Number(price).toFixed(2)}`,
    },
    {
      title: '狀態', dataIndex: 'is_active', key: 'is_active',
      render: (active: number) => <Tag color={active ? 'green' : 'default'}>{active ? '啟用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'actions', width: 180,
      render: (_, medicine) => (
        <Space wrap>
          <Button size="small" onClick={() => openEdit(medicine)}>編輯</Button>
          <Button
            size="small"
            type={medicine.is_active ? 'default' : 'primary'}
            danger={Boolean(medicine.is_active)}
            onClick={() => confirmActiveChange(medicine)}
          >
            {medicine.is_active ? '停用' : '啟用'}
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <Card title="藥品管理" extra={<Button type="primary" onClick={openCreate}>新增藥品</Button>}>
      <Space wrap style={{ marginBottom: 16 }}>
        <Input.Search
          allowClear
          placeholder="依藥品名稱搜尋"
          value={keywordInput}
          onChange={(event) => setKeywordInput(event.target.value)}
          onSearch={(value) => { setAppliedKeyword(value.trim()); setPage(1); }}
          style={{ width: 260 }}
        />
        <Select
          allowClear
          placeholder="全部狀態"
          style={{ width: 140 }}
          value={filterActive}
          onChange={(value?: 0 | 1) => { setFilterActive(value); setPage(1); }}
          options={[{ value: 1, label: '啟用' }, { value: 0, label: '停用' }]}
        />
        <Button onClick={() => {
          setKeywordInput('');
          setAppliedKeyword('');
          setFilterActive(undefined);
          setPage(1);
        }}>清除篩選</Button>
      </Space>

      {loadError && (
        <Alert
          type="error"
          showIcon
          message={loadError}
          action={<Button size="small" onClick={() => void loadMedicines()}>重試</Button>}
          style={{ marginBottom: 16 }}
        />
      )}
      <Table<AdminMedicine>
        rowKey="medicine_id"
        columns={columns}
        dataSource={medicines}
        loading={loading}
        scroll={{ x: 700 }}
        locale={{ emptyText: loadError ? '載入失敗' : '目前沒有符合條件的藥品' }}
        pagination={{ current: page, pageSize: 20, total, onChange: setPage, showSizeChanger: false }}
      />

      <Modal
        title={editing ? '編輯藥品' : '新增藥品'}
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
            label="藥品名稱"
            rules={[{ required: true, whitespace: true, message: '請輸入藥品名稱' }, { max: 150, message: '藥品名稱最多 150 字' }]}
          >
            <Input maxLength={150} />
          </Form.Item>
          <Form.Item
            name="unit"
            label="單位"
            rules={[{ required: true, whitespace: true, message: '請輸入單位' }, { max: 20, message: '單位最多 20 字' }]}
          >
            <Input maxLength={20} />
          </Form.Item>
          <Form.Item
            name="price"
            label="每日劑量單價"
            rules={[{ required: true, message: '請輸入價格' }, { type: 'number', min: 0, max: 99999999.99, message: '價格需介於 0 至 99,999,999.99' }]}
          >
            <InputNumber
              min={0}
              max={99999999.99}
              precision={2}
              step={0.01}
              addonBefore="$"
              style={{ width: '100%' }}
            />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
