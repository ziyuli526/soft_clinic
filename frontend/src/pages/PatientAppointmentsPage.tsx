import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  Modal,
  Pagination,
  Row,
  Select,
  Space,
  Spin,
  Tag,
  Typography,
} from 'antd';
import { CalendarOutlined, ReloadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { cancelAppointment, getMyAppointments, getServerNow } from '../services/clinic';
import { ApiError } from '../types/api';
import {
  APPT_STATUS_COLORS,
  APPT_STATUS_LABELS,
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
  type ApptStatus,
  type PatientAppointment,
} from '../types/clinic';

const { Title, Text } = Typography;

const SOURCE_LABELS: Record<'online' | 'counter', string> = {
  online: '線上掛號',
  counter: '現場掛號',
};

const STATUS_OPTIONS: Array<{ value: ApptStatus; label: string }> = [
  { value: 'booked', label: APPT_STATUS_LABELS.booked },
  { value: 'checked_in', label: APPT_STATUS_LABELS.checked_in },
  { value: 'in_consultation', label: APPT_STATUS_LABELS.in_consultation },
  { value: 'completed', label: APPT_STATUS_LABELS.completed },
  { value: 'cancelled', label: APPT_STATUS_LABELS.cancelled },
  { value: 'no_show', label: APPT_STATUS_LABELS.no_show },
];

const PAGE_SIZE = 10;

export function PatientAppointmentsPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const [today, setToday] = useState<string | null>(null);

  const [appointments, setAppointments] = useState<PatientAppointment[]>([]);
  const [statusFilter, setStatusFilter] = useState<ApptStatus | undefined>(undefined);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null
  );

  const [cancelTarget, setCancelTarget] = useState<PatientAppointment | null>(null);
  const [cancelling, setCancelling] = useState<boolean>(false);

  const loadAppointments = useCallback(async (status?: ApptStatus) => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const [res, now] = await Promise.all([getMyAppointments(status), getServerNow()]);
      setAppointments(res.data);
      setToday(now.slice(0, 10));
      setPage(1);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得掛號紀錄');
      setAppointments([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAppointments(statusFilter);
  }, [loadAppointments, statusFilter]);

  const handleConfirmCancel = async () => {
    if (!cancelTarget || cancelling) return;
    setCancelling(true);
    setFeedback(null);
    try {
      await cancelAppointment(cancelTarget.appt_id);
      setCancelTarget(null);
      setFeedback({ type: 'success', message: '已取消掛號' });
      await loadAppointments(statusFilter);
    } catch (error) {
      const msg = error instanceof ApiError ? error.message : '取消掛號失敗，請稍後再試';
      setCancelTarget(null);
      setFeedback({ type: 'error', message: msg });
    } finally {
      setCancelling(false);
    }
  };

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Row justify="space-between" align="middle" gutter={[12, 12]}>
          <Col xs={24} sm="auto">
            <Title level={4} style={{ margin: 0 }}>
              我的掛號
            </Title>
            <Text type="secondary">
              顯示目前與歷史掛號紀錄（已預約之門診於門診日前一天 23:59 前可自行取消）
            </Text>
          </Col>
          <Col xs={24} sm="auto">
            <Space wrap>
              <Select<ApptStatus>
                allowClear
                placeholder="篩選狀態"
                value={statusFilter}
                onChange={(v) => setStatusFilter(v)}
                style={{ width: 140 }}
                options={STATUS_OPTIONS}
              />
              <Button
                icon={<ReloadOutlined />}
                onClick={() => void loadAppointments(statusFilter)}
                loading={loading}
              >
                重新整理
              </Button>
            </Space>
          </Col>
        </Row>
      </Card>

      {feedback && (
        <Alert
          type={feedback.type}
          message={feedback.message}
          showIcon
          closable
          onClose={() => setFeedback(null)}
        />
      )}

      <Card
        title="掛號紀錄"
        extra={!loading && !errorMessage ? <Text type="secondary">共 {appointments.length} 筆</Text> : null}
        size="small"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="載入掛號紀錄中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
          </div>
        ) : errorMessage ? (
          <Alert
            type="error"
            showIcon
            message={errorMessage}
            action={
              <Button size="small" onClick={() => void loadAppointments(statusFilter)}>
                重試
              </Button>
            }
          />
        ) : appointments.length === 0 ? (
          <Empty description={statusFilter ? '查無此狀態的掛號紀錄' : '目前尚無任何掛號紀錄'}>
            <Button
              type="primary"
              icon={<CalendarOutlined />}
              onClick={() => navigate('/patient/schedules')}
            >
              前往查詢門診
            </Button>
          </Empty>
        ) : (
          <>
          <Row gutter={[12, 12]}>
            {appointments.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((item) => {
              // 門診日前一天 23:59 前才能取消（spec：CANCEL_DEADLINE_PASSED），當天與過去的不顯示取消按鈕
              const canCancel = item.status === 'booked' && today !== null && item.schedule.schedule_date > today;
              return (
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
                    <Space direction="vertical" size={4} style={{ width: '100%' }}>
                      <Text>日期：{item.schedule.schedule_date}</Text>
                      <Text>
                        時段：{SESSION_LABELS[item.schedule.session_period]}（
                        {SESSION_HOURS_LABELS[item.schedule.session_period]}）
                      </Text>
                      <Text>候診號碼：{item.queue_no} 號</Text>
                      <Text type="secondary">
                        來源：{SOURCE_LABELS[item.source]}｜掛號編號：{item.appt_id}
                      </Text>
                      <Text type="secondary">建立時間：{item.created_at}</Text>
                      {canCancel && (
                        <Button
                          danger
                          block
                          style={{ marginTop: 8 }}
                          onClick={() => setCancelTarget(item)}
                        >
                          取消掛號
                        </Button>
                      )}
                    </Space>
                  </Card>
                </Col>
              );
            })}
          </Row>
          {appointments.length > PAGE_SIZE && (
            <Pagination
              style={{ marginTop: 16, textAlign: 'center' }}
              align="center"
              current={page}
              pageSize={PAGE_SIZE}
              total={appointments.length}
              onChange={(next) => {
                setPage(next);
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
              showSizeChanger={false}
            />
          )}
          </>
        )}
      </Card>

      <Modal
        title="確認取消掛號"
        open={cancelTarget !== null}
        onOk={() => void handleConfirmCancel()}
        onCancel={() => {
          if (!cancelling) setCancelTarget(null);
        }}
        okText="確定取消"
        cancelText="返回"
        okButtonProps={{ danger: true, loading: cancelling }}
        cancelButtonProps={{ disabled: cancelling }}
        closable={!cancelling}
        maskClosable={!cancelling}
      >
        {cancelTarget && (
          <Space direction="vertical" size={4} style={{ width: '100%' }}>
            <Text>確定要取消以下掛號嗎？</Text>
            <Text strong>
              {cancelTarget.schedule.department.name} — {cancelTarget.schedule.doctor.name}
            </Text>
            <Text>
              {cancelTarget.schedule.schedule_date}｜
              {SESSION_LABELS[cancelTarget.schedule.session_period]}（
              {SESSION_HOURS_LABELS[cancelTarget.schedule.session_period]}）｜
              {cancelTarget.queue_no} 號
            </Text>
            <Text type="secondary" style={{ marginTop: 4 }}>
              依診所規定，僅限門診日前一天 23:59 前可自行取消；逾期請洽櫃檯。
            </Text>
          </Space>
        )}
      </Modal>
    </Space>
  );
}
