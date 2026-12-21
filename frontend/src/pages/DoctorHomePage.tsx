import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Empty, Row, Space, Spin, Statistic, Tag } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { ROLE_LABELS } from '../routes/rolePaths';
import { getServerNow } from '../services/clinic';
import { getMySchedules } from '../services/doctor';
import { ApiError } from '../types/api';
import { SESSION_HOURS_LABELS, SESSION_LABELS } from '../types/clinic';
import type { DoctorSchedule } from '../types/doctor';

export function DoctorHomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [today, setToday] = useState<string | null>(null);
  const [schedules, setSchedules] = useState<DoctorSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const date = (await getServerNow()).slice(0, 10);
      const res = await getMySchedules({ date });
      setToday(date);
      setSchedules(res.data);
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

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card
        title={`今日門診${today ? `（${today}）` : ''}`}
        extra={
          <Button icon={<ReloadOutlined />} onClick={() => void load()} loading={loading}>
            重新整理
          </Button>
        }
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '24px 0' }}>
            <Spin />
          </div>
        ) : errorMessage ? (
          <Alert type="error" showIcon message={errorMessage} />
        ) : schedules.length === 0 ? (
          <Empty description="今天沒有門診" />
        ) : (
          <Row gutter={[12, 12]}>
            {schedules.map((s) => (
              <Col xs={24} md={12} xl={8} key={s.schedule_id}>
                <Card
                  size="small"
                  title={`${SESSION_LABELS[s.session_period]}（${SESSION_HOURS_LABELS[s.session_period]}）`}
                  extra={
                    !s.is_active ? <Tag color="red">停診</Tag> : s.is_ended ? <Tag>已結束</Tag> : <Tag color="green">開診中</Tag>
                  }
                  actions={
                    s.is_active && !s.is_ended
                      ? [
                          <Button type="link" key="go" onClick={() => navigate(`/doctor/clinic?schedule_id=${s.schedule_id}`)}>
                            進入候診與叫號
                          </Button>,
                        ]
                      : undefined
                  }
                >
                  <Row gutter={8}>
                    <Col span={8}>
                      <Statistic title="目前叫號" value={s.current_no ?? '-'} />
                    </Col>
                    <Col span={8}>
                      <Statistic title="候診" value={s.waiting} suffix="人" />
                    </Col>
                    <Col span={8}>
                      <Statistic title="已掛號" value={s.booked_count} suffix={`/ ${s.quota}`} />
                    </Col>
                  </Row>
                </Card>
              </Col>
            ))}
          </Row>
        )}
      </Card>

      <Card title="醫師資料" size="small">
        <Descriptions column={1} bordered size="small">
          <Descriptions.Item label="姓名">{user.name}</Descriptions.Item>
          <Descriptions.Item label="角色">{ROLE_LABELS[user.role]}</Descriptions.Item>
          <Descriptions.Item label="Email">{user.email ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="電話">{user.phone ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="醫師編號">{user.doctor?.doctor_id ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="職稱">{user.doctor?.title ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="科別">{user.doctor?.department.name ?? '-'}</Descriptions.Item>
        </Descriptions>
      </Card>
    </Space>
  );
}
