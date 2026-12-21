import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Empty, Row, Space, Spin, Table, Typography } from 'antd';
import { ListPager } from '../components/ListPager';
import { ReloadOutlined } from '@ant-design/icons';
import { getMyRecords } from '../services/clinic';
import { ApiError } from '../types/api';
import {
  SESSION_HOURS_LABELS,
  SESSION_LABELS,
  type MedicalRecord,
  type PrescriptionItem,
} from '../types/clinic';

const { Title, Text } = Typography;

const RECORD_PAGE_SIZE = 5;

export function PatientRecordsPage() {
  const [records, setRecords] = useState<MedicalRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const loadRecords = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const res = await getMyRecords();
      setRecords(res.data);
      setPage(1);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得就診紀錄');
      setRecords([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRecords();
  }, [loadRecords]);

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Row justify="space-between" align="middle" gutter={[12, 12]}>
          <Col xs={24} sm="auto">
            <Title level={4} style={{ margin: 0 }}>
              就診紀錄
            </Title>
            <Text type="secondary">檢視歷史診斷與處方明細</Text>
          </Col>
          <Col xs={24} sm="auto">
            <Button icon={<ReloadOutlined />} onClick={() => void loadRecords()} loading={loading}>
              重新整理
            </Button>
          </Col>
        </Row>
      </Card>

      <Card
        title="歷史就診資料"
        extra={!loading && !errorMessage ? <Text type="secondary">共 {records.length} 筆</Text> : null}
        size="small"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="載入就診紀錄中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
          </div>
        ) : errorMessage ? (
          <Alert
            type="error"
            showIcon
            message={errorMessage}
            action={
              <Button size="small" onClick={() => void loadRecords()}>
                重試
              </Button>
            }
          />
        ) : records.length === 0 ? (
          <Empty description="目前尚無就診紀錄" />
        ) : (
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            {records.slice((page - 1) * RECORD_PAGE_SIZE, page * RECORD_PAGE_SIZE).map((rec) => (
              <Card
                key={rec.record_id}
                size="small"
                title={
                  <Space size="small" wrap>
                    <Text strong>{rec.schedule.department.name}</Text>
                    <Text type="secondary">{rec.schedule.doctor.name}</Text>
                  </Space>
                }
                extra={<Text type="secondary">{rec.schedule.schedule_date}</Text>}
              >
                <Descriptions column={1} bordered size="small">
                  <Descriptions.Item label="時段">
                    {SESSION_LABELS[rec.schedule.session_period]}（
                    {SESSION_HOURS_LABELS[rec.schedule.session_period]}）
                  </Descriptions.Item>
                  <Descriptions.Item label="診斷">{rec.diagnosis}</Descriptions.Item>
                  <Descriptions.Item label="醫囑／備註">{rec.notes ?? '-'}</Descriptions.Item>
                  <Descriptions.Item label="建立時間">{rec.created_at}</Descriptions.Item>
                </Descriptions>

                {rec.prescriptions.length > 0 && (
                  <div style={{ marginTop: 12 }}>
                    <Text strong style={{ display: 'block', marginBottom: 8 }}>
                      處方明細
                    </Text>
                    <Table<PrescriptionItem>
                      size="small"
                      rowKey="medicine_id"
                      pagination={false}
                      scroll={{ x: true }}
                      dataSource={rec.prescriptions}
                      columns={[
                        { title: '藥品名稱', dataIndex: 'name' },
                        { title: '用法用量', dataIndex: 'dosage' },
                        { title: '天數', dataIndex: 'days', className: 'nowrap', render: (v: number) => `${v} 天` },
                        { title: '單位', dataIndex: 'unit', className: 'nowrap' },
                        { title: '單價', dataIndex: 'unit_price', className: 'nowrap', render: (v: string) => `NT$ ${v}` },
                      ]}
                    />
                  </div>
                )}
              </Card>
            ))}
            <ListPager page={page} pageSize={RECORD_PAGE_SIZE} total={records.length} onChange={setPage} />
          </Space>
        )}
      </Card>
    </Space>
  );
}
