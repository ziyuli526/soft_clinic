import { useRef, useState } from 'react';
import { Button, Card, Descriptions, Empty, Space, Typography } from 'antd';
import { ArrowLeftOutlined, CheckOutlined } from '@ant-design/icons';
import { useLocation, useNavigate } from 'react-router-dom';
import { createAppointment } from '../services/clinic';
import { ApiError } from '../types/api';
import {
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
  type Schedule,
} from '../types/clinic';

const { Title, Text } = Typography;

interface ConfirmLocationState {
  schedule?: Schedule;
}

export function PatientAppointmentConfirmPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const state = (location.state ?? {}) as ConfirmLocationState;
  const schedule = state.schedule;

  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);

  if (!schedule) {
    return (
      <Card size="small">
        <Empty description="尚未選擇門診時段，請重新查詢並選擇門診。">
          <Button
            type="primary"
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate('/patient/schedules', { replace: true })}
          >
            前往門診查詢
          </Button>
        </Empty>
      </Card>
    );
  }

  const handleConfirm = async () => {
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);

    try {
      const result = await createAppointment(schedule.schedule_id);
      navigate('/patient/appointments/result', {
        replace: true,
        state: {
          success: true,
          schedule,
          result,
        },
      });
    } catch (error) {
      const errorMessage =
        error instanceof ApiError ? error.message : '掛號失敗，請稍後再試';
      const errorCode = error instanceof ApiError ? error.code : undefined;

      navigate('/patient/appointments/result', {
        replace: true,
        state: {
          success: false,
          schedule,
          errorCode,
          errorMessage,
        },
      });
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Title level={4} style={{ marginTop: 0, marginBottom: 4 }}>
          確認掛號資訊
        </Title>
        <Text type="secondary">請核對以下門診資訊後點擊「確認掛號」。</Text>

        <Descriptions
          column={1}
          bordered
          size="small"
          style={{ marginTop: 16 }}
        >
          <Descriptions.Item label="科別">{schedule.department.name}</Descriptions.Item>
          <Descriptions.Item label="醫師">
            {schedule.doctor.name}
            {schedule.doctor.title ? `（${schedule.doctor.title}）` : ''}
          </Descriptions.Item>
          <Descriptions.Item label="看診日期">{schedule.schedule_date}</Descriptions.Item>
          <Descriptions.Item label="時段">
            {SESSION_LABELS[schedule.session_period]}（
            {SESSION_HOURS_LABELS[schedule.session_period]}）
          </Descriptions.Item>
          <Descriptions.Item label="剩餘名額">
            {schedule.remaining} / {schedule.quota}
          </Descriptions.Item>
        </Descriptions>

        <Space
          wrap
          style={{
            marginTop: 16,
            width: '100%',
            justifyContent: 'flex-end',
          }}
        >
          <Button
            icon={<ArrowLeftOutlined />}
            disabled={submitting}
            onClick={() => navigate('/patient/schedules')}
          >
            返回門診查詢
          </Button>
          <Button
            type="primary"
            icon={<CheckOutlined />}
            loading={submitting}
            disabled={submitting || schedule.remaining <= 0}
            onClick={() => void handleConfirm()}
          >
            確認掛號
          </Button>
        </Space>
      </Card>
    </Space>
  );
}
