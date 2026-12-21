import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Empty, Progress, Row, Space, Spin, Statistic, Typography } from 'antd';
import { BarChartOutlined, ReloadOutlined } from '@ant-design/icons';
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { ROLE_LABELS } from '../routes/rolePaths';
import { getAdminDashboard } from '../services/admin';
import { getServerNow } from '../services/clinic';
import { ApiError } from '../types/api';
import type { AdminDashboardResponse } from '../types/admin';

const { Text } = Typography;

/** 管理員首頁：今天的掛號量與各科掛號量（spec：GET /staff/dashboard?from=&to= 皆為今天） */
export function AdminHomePage() {
  const { user } = useAuth();
  const [today, setToday] = useState<string | null>(null);
  const [stats, setStats] = useState<AdminDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const date = (await getServerNow()).slice(0, 10);
      setStats(await getAdminDashboard({ from: date, to: date }));
      setToday(date);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得今日統計');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) return null;

  const max = Math.max(1, ...(stats?.by_department.map((d) => d.count) ?? [0]));

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card
        title={`今日掛號${today ? `（${today}）` : ''}`}
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} onClick={() => void load()} loading={loading}>
              重新整理
            </Button>
            <Link to="/admin/dashboard">
              <Button type="primary" icon={<BarChartOutlined />}>
                統計報表
              </Button>
            </Link>
          </Space>
        }
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '24px 0' }}>
            <Spin />
          </div>
        ) : errorMessage ? (
          <Alert type="error" showIcon message={errorMessage} />
        ) : stats ? (
          <Row gutter={[24, 16]}>
            <Col xs={24} md={8}>
              <Statistic title="今日掛號量" value={stats.total} suffix="筆" />
              <Text type="secondary">含已取消；取消率 {(stats.cancel_rate * 100).toFixed(1)}%</Text>
            </Col>
            <Col xs={24} md={16}>
              <Text strong>各科掛號量</Text>
              {stats.by_department.length === 0 ? (
                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="今天還沒有掛號" />
              ) : (
                stats.by_department.map((d) => (
                  <Row key={d.dept_id} align="middle" gutter={8} style={{ marginTop: 8 }}>
                    <Col flex="80px">{d.name}</Col>
                    <Col flex="auto">
                      <Progress percent={(d.count / max) * 100} showInfo={false} />
                    </Col>
                    <Col flex="48px" style={{ textAlign: 'right' }}>
                      {d.count}
                    </Col>
                  </Row>
                ))
              )}
            </Col>
          </Row>
        ) : null}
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
