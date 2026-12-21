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
import { CalendarOutlined, ReloadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { WaitEstimate } from '../components/WaitEstimate';
import { useActiveAppointments } from '../hooks/useActiveAppointments';
import {
  APPT_STATUS_COLORS,
  APPT_STATUS_LABELS,
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
} from '../types/clinic';

const { Title, Text } = Typography;

export function PatientQueuePage() {
  const navigate = useNavigate();
  const { items, loading, errorMessage, updatedAt, reload: loadQueue } = useActiveAppointments(true);

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Row justify="space-between" align="middle" gutter={[12, 12]}>
          <Col xs={24} sm="auto">
            <Title level={4} style={{ margin: 0 }}>
              候診進度
            </Title>
            <Text type="secondary">
              顯示今天起進行中掛號之號碼、目前叫號及前方人數，每 15 秒自動更新
              {updatedAt ? `（最後更新 ${updatedAt}）` : ''}
            </Text>
          </Col>
          <Col xs={24} sm="auto">
            <Button icon={<ReloadOutlined />} onClick={() => void loadQueue()} loading={loading}>
              重新整理
            </Button>
          </Col>
        </Row>
      </Card>

      <Card
        title="進行中候診"
        extra={!loading && !errorMessage ? <Text type="secondary">共 {items.length} 筆</Text> : null}
        size="small"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="載入候診進度中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
          </div>
        ) : errorMessage ? (
          <Alert
            type="error"
            showIcon
            message={errorMessage}
            action={
              <Button size="small" onClick={() => void loadQueue()}>
                重試
              </Button>
            }
          />
        ) : items.length === 0 ? (
          <Empty description="目前沒有進行中的候診資料">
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
            {items.map((item) => (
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
                          title="目前看診"
                          value={item.current_no ?? '-'}
                          suffix={item.current_no !== null ? '號' : undefined}
                        />
                      </Col>
                      <Col span={8}>
                        <Statistic title="前方人數" value={item.ahead} suffix="人" />
                      </Col>
                    </Row>
                    <WaitEstimate item={item} />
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
