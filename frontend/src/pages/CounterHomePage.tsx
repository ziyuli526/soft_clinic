import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, Descriptions, Space, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { DesktopOutlined, ReloadOutlined } from '@ant-design/icons';
import { useAuth } from '../hooks/useAuth';
import { ROLE_LABELS } from '../routes/rolePaths';
import { getServerNow } from '../services/clinic';
import { getStaffSchedules } from '../services/staff';
import { ApiError } from '../types/api';
import { SESSION_LABELS } from '../types/clinic';
import type { StaffSchedule } from '../types/staff';

const { Text } = Typography;

export function CounterHomePage() {
  const { user } = useAuth();
  const [today, setToday] = useState<string | null>(null);
  const [rows, setRows] = useState<StaffSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const date = (await getServerNow()).slice(0, 10);
      const res = await getStaffSchedules({ date });
      setToday(date);
      setRows(res.data);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得今日門診');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) return null;

  const columns: ColumnsType<StaffSchedule> = [
    { title: '時段', dataIndex: 'session_period', key: 'session', render: (v: StaffSchedule['session_period']) => SESSION_LABELS[v] },
    { title: '科別', dataIndex: ['department', 'name'], key: 'department' },
    { title: '醫師', dataIndex: ['doctor', 'name'], key: 'doctor' },
    { title: '名額', dataIndex: 'quota', key: 'quota' },
    { title: '已掛號', dataIndex: 'booked_count', key: 'booked_count' },
    { title: '已報到', dataIndex: 'checked_in_count', key: 'checked_in_count' },
    { title: '候診', dataIndex: 'waiting', key: 'waiting' },
    { title: '目前叫號', dataIndex: 'current_no', key: 'current_no', render: (v: number | null) => v ?? '-' },
    {
      title: '狀態',
      key: 'status',
      render: (_, r) =>
        !r.is_active ? <Tag color="red">停診</Tag> : r.is_ended ? <Tag>已結束</Tag> : <Tag color="green">開診中</Tag>,
    },
  ];

  const total = (key: 'booked_count' | 'checked_in_count' | 'waiting') =>
    rows.filter((r) => r.is_active).reduce((sum, r) => sum + r[key], 0);

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card
        title={`今日門診${today ? `（${today}）` : ''}`}
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} onClick={() => void load()} loading={loading}>
              重新整理
            </Button>
            <Button type="primary" icon={<DesktopOutlined />} href="/board" target="_blank">
              開啟叫號看板
            </Button>
          </Space>
        }
      >
        {errorMessage ? (
          <Alert type="error" showIcon message={errorMessage} />
        ) : (
          <Table<StaffSchedule>
            rowKey="schedule_id"
            size="small"
            loading={loading}
            columns={columns}
            dataSource={rows}
            pagination={false}
            scroll={{ x: 'max-content' }}
            locale={{ emptyText: '今天沒有排班' }}
            summary={() =>
              rows.length > 0 ? (
                <Table.Summary.Row>
                  <Table.Summary.Cell index={0} colSpan={4}>
                    <Text strong>合計（不含停診）</Text>
                  </Table.Summary.Cell>
                  <Table.Summary.Cell index={4}>{total('booked_count')}</Table.Summary.Cell>
                  <Table.Summary.Cell index={5}>{total('checked_in_count')}</Table.Summary.Cell>
                  <Table.Summary.Cell index={6}>{total('waiting')}</Table.Summary.Cell>
                  <Table.Summary.Cell index={7} colSpan={2} />
                </Table.Summary.Row>
              ) : null
            }
          />
        )}
      </Card>

      <Card title="帳號資料" size="small">
        <Descriptions column={1} bordered size="small">
          <Descriptions.Item label="姓名">{user.name}</Descriptions.Item>
          <Descriptions.Item label="角色">{ROLE_LABELS[user.role]}</Descriptions.Item>
          <Descriptions.Item label="Email">{user.email ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="電話">{user.phone ?? '-'}</Descriptions.Item>
        </Descriptions>
      </Card>
    </Space>
  );
}
