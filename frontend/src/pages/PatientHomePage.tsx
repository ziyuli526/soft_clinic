import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  Row,
  Space,
  Spin,
  Statistic,
  Tag,
  Typography,
} from 'antd';
import { CalendarOutlined, ReloadOutlined, UnorderedListOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { getAppointmentDetail, getMyAppointments } from '../services/clinic';
import { ApiError } from '../types/api';
import {
  APPT_STATUS_COLORS,
  APPT_STATUS_LABELS,
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
  type PatientAppointmentDetail,
} from '../types/clinic';

const { Title, Text } = Typography;

const ACTIVE_STATUSES = new Set(['booked', 'checked_in', 'in_consultation']);

export function PatientHomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [activeAppointments, setActiveAppointments] = useState<PatientAppointmentDetail[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const res = await getMyAppointments();
      const targets = res.data.filter((a) => ACTIVE_STATUSES.has(a.status));
      const details = await Promise.all(targets.map((a) => getAppointmentDetail(a.appt_id)));
      setActiveAppointments(details);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得掛號與候診資訊');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (!user) return null;

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Row justify="space-between" align="middle" gutter={[12, 12]}>
          <Col xs={24} sm="auto">
            <Title level={4} style={{ margin: 0 }}>
              {user.name}，您好
            </Title>
            <Text type="secondary">
              病患編號：{user.patient_id ?? '-'}
            </Text>
          </Col>
          <Col xs={24} sm="auto">
            <Space wrap>
              <Button icon={<ReloadOutlined />} onClick={() => void loadData()} loading={loading}>
                重新整理
              </Button>
              <Button
                icon={<UnorderedListOutlined />}
                onClick={() => navigate('/patient/appointments')}
              >
                我的掛號
              </Button>
              <Button
                type="primary"
                icon={<CalendarOutlined />}
                onClick={() => navigate('/patient/schedules')}
              >
                門診查詢
              </Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Card
        title="目前掛號與候診資訊"
        extra={
          !loading && !errorMessage ? (
            <Text type="secondary">共 {activeAppointments.length} 筆</Text>
          ) : null
        }
        size="small"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="載入掛號與候診資訊中..." />
          </div>
        ) : errorMessage ? (
          <Alert
            type="error"
            showIcon
            message={errorMessage}
            action={
              <Button size="small" onClick={() => void loadData()}>
                重試
              </Button>
            }
          />
        ) : activeAppointments.length === 0 ? (
          <Empty description="目前沒有進行中的掛號">
            <Button
              type="primary"
              icon={<CalendarOutlined />}
              onClick={() => navigate('/patient/schedules')}
            >
              前往查詢門診
            </Button>
          </Empty>
        ) : (
          <Row gutter={[12, 12]}>
            {activeAppointments.map((item) => (
              <Col xs={24} md={12} key={item.appt_id}>
                <Card
                  size="small"
                  title={
                    <Space size="small" wrap>
                      <Text strong>{item.schedule.department.name}</Text>
                      <Text type="secondary">{item.schedule.doctor.name}</Text>
                    </Space>
                  }
                  extra={
                    <Tag color={APPT_STATUS_COLORS[item.status]} style={{ marginInlineEnd: 0 }}>
                      {APPT_STATUS_LABELS[item.status]}
                    </Tag>
                  }
                >
                  <Space direction="vertical" size="small" style={{ width: '100%' }}>
                    <Text>
                      {item.schedule.schedule_date}｜{SESSION_LABELS[item.schedule.session_period]}（
                      {SESSION_HOURS_LABELS[item.schedule.session_period]}）
                    </Text>
                    <Row gutter={8}>
                      <Col span={8}>
                        <Statistic title="您的號碼" value={item.queue_no} suffix="號" />
                      </Col>
                      <Col span={8}>
                        <Statistic
                          title="目前叫號"
                          value={item.current_no ?? '-'}
                          suffix={item.current_no !== null ? '號' : undefined}
                        />
                      </Col>
                      <Col span={8}>
                        <Statistic title="前方人數" value={item.ahead} suffix="人" />
                      </Col>
                    </Row>
                  </Space>
                </Card>
              </Col>
            ))}
          </Row>
        )}
      </Card>
    </Space>
  );
}
