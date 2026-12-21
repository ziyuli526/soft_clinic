import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  Input,
  Row,
  Select,
  Space,
  Spin,
  Tag,
  Typography,
} from 'antd';
import { ClearOutlined, SearchOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { ListPager } from '../components/ListPager';
import { getDepartments, getDoctors, getSchedules } from '../services/clinic';
import { ApiError } from '../types/api';
import {
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
  type Department,
  type Doctor,
  type Schedule,
  type ScheduleQueryParams,
} from '../types/clinic';

const { Title, Text } = Typography;

const SCHEDULE_PAGE_SIZE = 12;

export function PatientSchedulesPage() {
  const navigate = useNavigate();
  const [departments, setDepartments] = useState<Department[]>([]);
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [page, setPage] = useState(1);

  const [deptId, setDeptId] = useState<number | undefined>(undefined);
  const [doctorId, setDoctorId] = useState<number | undefined>(undefined);
  const [date, setDate] = useState<string>('');

  const [metaLoading, setMetaLoading] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState<boolean>(false);

  const fetchSchedules = useCallback(async (params?: ScheduleQueryParams) => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const res = await getSchedules(params);
      setSchedules(res.data);
      setPage(1);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '查詢門診失敗，請稍後再試');
      setSchedules([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function init() {
      setMetaLoading(true);
      try {
        const [deptRes, docRes] = await Promise.all([getDepartments(), getDoctors()]);
        if (active) {
          setDepartments(deptRes.data);
          setDoctors(docRes.data);
        }
      } catch (error) {
        if (active) {
          setErrorMessage(
            error instanceof ApiError ? error.message : '無法載入科別與醫師資料'
          );
        }
      } finally {
        if (active) {
          setMetaLoading(false);
        }
      }
    }
    void init();
    void fetchSchedules();
    return () => {
      active = false;
    };
  }, [fetchSchedules]);

  const handleDeptChange = async (value: number | undefined) => {
    setDeptId(value);
    setDoctorId(undefined);
    try {
      const docRes = await getDoctors(value);
      setDoctors(docRes.data);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法載入醫師清單');
    }
  };

  const buildParams = (): ScheduleQueryParams => {
    const params: ScheduleQueryParams = {};
    if (deptId !== undefined) params.dept_id = deptId;
    if (doctorId !== undefined) params.doctor_id = doctorId;
    if (date.trim()) params.date = date.trim();
    return params;
  };

  const handleSearch = () => {
    setHasSearched(true);
    void fetchSchedules(buildParams());
  };

  const handleReset = async () => {
    setDeptId(undefined);
    setDoctorId(undefined);
    setDate('');
    setHasSearched(false);
    try {
      const docRes = await getDoctors();
      setDoctors(docRes.data);
    } catch {
      // ignore reset dropdown error; schedule fetch below surfaces API errors
    }
    void fetchSchedules();
  };

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Title level={4} style={{ marginTop: 0, marginBottom: 4 }}>
          門診查詢
        </Title>
        <Text type="secondary">
          未指定日期時，預設顯示今日起 7 天內開放且尚未結束的門診。
        </Text>

        <Row gutter={[12, 12]} style={{ marginTop: 16 }}>
          <Col xs={24} sm={8}>
            <Text strong style={{ display: 'block', marginBottom: 4 }}>
              科別
            </Text>
            <Select
              allowClear
              placeholder="全部科別"
              loading={metaLoading}
              value={deptId}
              onChange={(v) => void handleDeptChange(v)}
              style={{ width: '100%' }}
              options={departments.map((d) => ({
                value: d.dept_id,
                label: d.name,
              }))}
            />
          </Col>

          <Col xs={24} sm={8}>
            <Text strong style={{ display: 'block', marginBottom: 4 }}>
              醫師
            </Text>
            <Select
              allowClear
              placeholder="全部醫師"
              loading={metaLoading}
              value={doctorId}
              onChange={(v) => setDoctorId(v)}
              style={{ width: '100%' }}
              options={doctors.map((d) => ({
                value: d.doctor_id,
                label: d.title ? `${d.name}（${d.title}）` : d.name,
              }))}
            />
          </Col>

          <Col xs={24} sm={8}>
            <Text strong style={{ display: 'block', marginBottom: 4 }}>
              日期
            </Text>
            <Input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              allowClear
              style={{ width: '100%' }}
            />
          </Col>

          <Col xs={24}>
            <Space wrap style={{ width: '100%' }}>
              <Button
                type="primary"
                icon={<SearchOutlined />}
                onClick={handleSearch}
                loading={loading}
              >
                查詢
              </Button>
              <Button icon={<ClearOutlined />} onClick={() => void handleReset()} disabled={loading}>
                清除條件
              </Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Card
        title={hasSearched ? '查詢結果' : '近期開放門診'}
        extra={!loading && !errorMessage ? <Text type="secondary">共 {schedules.length} 筆</Text> : null}
        size="small"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="查詢門診中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
          </div>
        ) : errorMessage ? (
          <Alert
            type="error"
            showIcon
            message={errorMessage}
            action={
              <Button size="small" onClick={() => void fetchSchedules(buildParams())}>
                重試
              </Button>
            }
          />
        ) : schedules.length === 0 ? (
          <Empty description="查無符合條件的門診時段" />
        ) : (
          <>
          <Row gutter={[12, 12]}>
            {schedules.slice((page - 1) * SCHEDULE_PAGE_SIZE, page * SCHEDULE_PAGE_SIZE).map((s) => {
              const isFull = s.remaining <= 0;
              return (
                <Col xs={24} sm={12} md={8} key={s.schedule_id}>
                  <Card
                    size="small"
                    title={
                      <Space size="small" wrap>
                        <Text strong>{s.department.name}</Text>
                        <Tag color={isFull ? 'default' : 'green'} style={{ marginInlineEnd: 0 }}>
                          {isFull ? '已額滿' : `可掛號（剩 ${s.remaining} 名）`}
                        </Tag>
                      </Space>
                    }
                  >
                    <Space direction="vertical" size={4} style={{ width: '100%' }}>
                      <Text>
                        醫師：{s.doctor.name}
                        {s.doctor.title ? `（${s.doctor.title}）` : ''}
                      </Text>
                      <Text>日期：{s.schedule_date}</Text>
                      <Text>
                        時段：{SESSION_LABELS[s.session_period]}（
                        {SESSION_HOURS_LABELS[s.session_period]}）
                      </Text>
                      <Text type="secondary">
                        名額：{s.remaining} / {s.quota}
                      </Text>
                      <Button
                        type="primary"
                        block
                        disabled={isFull}
                        style={{ marginTop: 8 }}
                        onClick={() =>
                          navigate('/patient/appointments/confirm', {
                            state: { schedule: s },
                          })
                        }
                      >
                        {isFull ? '已額滿' : '選擇此時段'}
                      </Button>
                    </Space>
                  </Card>
                </Col>
              );
            })}
          </Row>
          <ListPager page={page} pageSize={SCHEDULE_PAGE_SIZE} total={schedules.length} onChange={setPage} />
          </>
        )}
      </Card>
    </Space>
  );
}
