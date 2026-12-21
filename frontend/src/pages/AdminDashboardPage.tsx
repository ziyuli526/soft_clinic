import { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, DatePicker, Empty, Row, Col, Space, Spin, Statistic, Typography } from 'antd';
import dayjs, { type Dayjs } from 'dayjs';
import { getAdminDashboard } from '../services/admin';
import type { AdminDashboardResponse } from '../types/admin';

export function AdminDashboardPage() {
  const today = dayjs();
  const [selectedRange, setSelectedRange] = useState<[Dayjs, Dayjs]>([today, today]);
  const [appliedRange, setAppliedRange] = useState<[Dayjs, Dayjs]>([today, today]);
  const [rangeError, setRangeError] = useState('');
  const [dashboard, setDashboard] = useState<AdminDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const result = await getAdminDashboard({
          from: appliedRange[0].format('YYYY-MM-DD'),
          to: appliedRange[1].format('YYYY-MM-DD'),
        });
        if (active) setDashboard(result);
      } catch (loadError) {
        if (active) {
          setDashboard(null);
          setError(loadError instanceof Error ? loadError.message : '載入統計資料失敗');
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, [appliedRange]);

  const dailyPoints = useMemo(() => {
    const daily = dashboard?.daily ?? [];
    if (daily.length === 0) return [];
    const maxCount = Math.max(1, ...daily.map((item) => item.count));
    const left = 28;
    const right = 972;
    const top = 20;
    const bottom = 205;
    return daily.map((item, index) => ({
      ...item,
      x: daily.length === 1 ? 500 : left + (index / (daily.length - 1)) * (right - left),
      y: bottom - (item.count / maxCount) * (bottom - top),
    }));
  }, [dashboard]);

  const applyRange = () => {
    if (selectedRange[1].isBefore(selectedRange[0], 'day')) {
      setRangeError('結束日期不可早於起始日期');
      return;
    }
    if (selectedRange[1].diff(selectedRange[0], 'day') > 365) {
      setRangeError('日期區間最多 366 天');
      return;
    }
    setRangeError('');
    setAppliedRange(selectedRange);
  };

  return (
    <Space direction="vertical" size="large" style={{ display: 'flex' }}>
      <Card title="統計期間">
        <Space wrap>
          <DatePicker.RangePicker
            value={selectedRange}
            onChange={(value) => {
              if (value?.[0] && value[1]) {
                setSelectedRange([value[0], value[1]]);
                setRangeError('');
              }
            }}
            allowClear={false}
          />
          <Button type="primary" onClick={applyRange} loading={loading}>查詢</Button>
        </Space>
        {rangeError && <Alert type="error" showIcon message={rangeError} style={{ marginTop: 12 }} />}
      </Card>

      {error && (
        <Alert
          type="error"
          showIcon
          message={error}
          action={<Button size="small" onClick={applyRange}>重試</Button>}
        />
      )}

      <Spin spinning={loading} tip="載入統計資料...">
        {dashboard && (
          <Space direction="vertical" size="large" style={{ display: 'flex' }}>
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={12} xl={6}>
                <Card><Statistic title="總掛號量" value={dashboard.total} suffix="筆" /></Card>
              </Col>
              <Col xs={24} sm={12} xl={6}>
                <Card><Statistic title="取消率" value={dashboard.cancel_rate * 100} precision={2} suffix="%" /></Card>
              </Col>
              <Col xs={24} sm={12} xl={6}>
                <Card><Statistic title="線上掛號比例" value={dashboard.online_ratio * 100} precision={2} suffix="%" /></Card>
              </Col>
              <Col xs={24} sm={12} xl={6}>
                <Card>
                  <Statistic
                    title="平均候診時間"
                    value={dashboard.avg_wait_minutes ?? '-'}
                    suffix={dashboard.avg_wait_minutes === null ? '' : '分鐘'}
                    precision={dashboard.avg_wait_minutes === null ? undefined : 1}
                  />
                </Card>
              </Col>
            </Row>

            <Row gutter={[16, 16]}>
              <Col xs={24} xl={12}>
                <Card title="各科別掛號量">
                  {dashboard.total === 0 || dashboard.by_department.length === 0 ? (
                    <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="此期間沒有掛號資料" />
                  ) : (
                    <Space direction="vertical" style={{ display: 'flex' }}>
                      {dashboard.by_department.map((department) => {
                        const maxCount = Math.max(1, ...dashboard.by_department.map((item) => item.count));
                        const width = department.count === 0 ? 0 : Math.max(2, (department.count / maxCount) * 100);
                        return (
                          <div key={department.dept_id} style={{ display: 'grid', gridTemplateColumns: '100px 1fr 48px', gap: 12, alignItems: 'center' }}>
                            <Typography.Text ellipsis title={department.name}>{department.name}</Typography.Text>
                            <svg role="img" aria-label={`${department.name} ${department.count} 筆`} viewBox="0 0 100 18" preserveAspectRatio="none" style={{ width: '100%', height: 18 }}>
                              <rect x="0" y="2" width="100" height="14" rx="7" fill="#f0f0f0" />
                              <rect x="0" y="2" width={width} height="14" rx="7" fill="#1677ff" />
                            </svg>
                            <Typography.Text style={{ textAlign: 'right' }}>{department.count}</Typography.Text>
                          </div>
                        );
                      })}
                    </Space>
                  )}
                </Card>
              </Col>
              <Col xs={24} xl={12}>
                <Card title="每日掛號趨勢">
                  {dashboard.total === 0 || dashboard.daily.length === 0 ? (
                    <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="此期間沒有掛號資料" />
                  ) : (
                    <svg role="img" aria-label="每日掛號量趨勢圖" viewBox="0 0 1000 260" style={{ width: '100%', height: 260 }}>
                      <line x1="28" y1="205" x2="972" y2="205" stroke="#d9d9d9" />
                      <polyline
                        fill="none"
                        stroke="#1677ff"
                        strokeWidth="4"
                        strokeLinejoin="round"
                        strokeLinecap="round"
                        points={dailyPoints.map((point) => `${point.x},${point.y}`).join(' ')}
                      />
                      {dailyPoints.map((point) => (
                        <circle key={point.date} cx={point.x} cy={point.y} r="3" fill="#1677ff">
                          <title>{`${point.date}：${point.count} 筆`}</title>
                        </circle>
                      ))}
                      {dailyPoints.filter((_, index) => index === 0 || index === dailyPoints.length - 1 || index % Math.ceil(dailyPoints.length / 6) === 0).map((point) => (
                        <text key={`label-${point.date}`} x={point.x} y="235" textAnchor="middle" fontSize="12" fill="#595959">
                          {point.date.slice(5)}
                        </text>
                      ))}
                    </svg>
                  )}
                </Card>
              </Col>
            </Row>
          </Space>
        )}
      </Spin>
    </Space>
  );
}
