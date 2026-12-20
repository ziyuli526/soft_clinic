import { Button, Card, Descriptions, Empty, Result, Space, Tag } from 'antd';
import { CalendarOutlined, HomeOutlined } from '@ant-design/icons';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  APPT_STATUS_COLORS,
  APPT_STATUS_LABELS,
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
  type CreateAppointmentResponse,
  type Schedule,
} from '../types/clinic';

interface ResultLocationState {
  success?: boolean;
  schedule?: Schedule;
  result?: CreateAppointmentResponse;
  errorCode?: string;
  errorMessage?: string;
}

export function PatientAppointmentResultPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const state = (location.state ?? {}) as ResultLocationState;

  if (typeof state.success !== 'boolean') {
    return (
      <Card size="small">
        <Empty description="查無掛號結果，請由門診查詢開始操作。">
          <Space wrap>
            <Button
              type="primary"
              icon={<CalendarOutlined />}
              onClick={() => navigate('/patient/schedules', { replace: true })}
            >
              前往門診查詢
            </Button>
            <Button
              icon={<HomeOutlined />}
              onClick={() => navigate('/patient', { replace: true })}
            >
              返回首頁
            </Button>
          </Space>
        </Empty>
      </Card>
    );
  }

  const { success, schedule, result, errorCode, errorMessage } = state;

  return (
    <Card size="small">
      {success && result ? (
        <Result
          status="success"
          title="掛號成功"
          subTitle={`您的候診號碼為 ${result.queue_no} 號`}
          extra={[
            <Button
              key="home"
              type="primary"
              icon={<HomeOutlined />}
              onClick={() => navigate('/patient', { replace: true })}
            >
              返回首頁查看候診
            </Button>,
            <Button
              key="schedules"
              icon={<CalendarOutlined />}
              onClick={() => navigate('/patient/schedules', { replace: true })}
            >
              繼續查詢門診
            </Button>,
          ]}
        >
          <Descriptions column={1} bordered size="small">
            <Descriptions.Item label="掛號編號">{result.appt_id}</Descriptions.Item>
            <Descriptions.Item label="候診號碼">{result.queue_no} 號</Descriptions.Item>
            <Descriptions.Item label="狀態">
              <Tag color={APPT_STATUS_COLORS[result.status]}>
                {APPT_STATUS_LABELS[result.status]}
              </Tag>
            </Descriptions.Item>
            {schedule && (
              <>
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
              </>
            )}
            <Descriptions.Item label="掛號時間">{result.created_at}</Descriptions.Item>
          </Descriptions>
        </Result>
      ) : (
        <Result
          status="error"
          title="掛號失敗"
          subTitle={errorMessage ?? '掛號過程中發生錯誤，請稍後再試'}
          extra={[
            <Button
              key="retry"
              type="primary"
              icon={<CalendarOutlined />}
              onClick={() => navigate('/patient/schedules', { replace: true })}
            >
              重新選擇門診
            </Button>,
            <Button
              key="home"
              icon={<HomeOutlined />}
              onClick={() => navigate('/patient', { replace: true })}
            >
              返回首頁
            </Button>,
          ]}
        >
          {(errorCode || schedule) && (
            <Descriptions column={1} bordered size="small">
              {errorCode && <Descriptions.Item label="錯誤代碼">{errorCode}</Descriptions.Item>}
              {schedule && (
                <>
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
                </>
              )}
            </Descriptions>
          )}
        </Result>
      )}
    </Card>
  );
}
