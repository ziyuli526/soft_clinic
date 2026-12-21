import { useCallback, useEffect, useState } from 'react';
import { Alert, Badge, Button, Card, Col, Empty, List, Row, Space, Spin, Tag, Typography } from 'antd';
import { CheckOutlined, ReloadOutlined } from '@ant-design/icons';
import { getMyNotifications, markNotificationRead } from '../services/clinic';
import { ApiError } from '../types/api';
import type { NotificationItem } from '../types/clinic';

const { Title, Text } = Typography;

export function PatientNotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unread, setUnread] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [markingId, setMarkingId] = useState<number | null>(null);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const res = await getMyNotifications();
      setItems(res.data);
      setUnread(res.unread);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得通知');
      setItems([]);
      setUnread(0);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (notifId: number) => {
    setMarkingId(notifId);
    setErrorMessage(null);
    try {
      await markNotificationRead(notifId);
      setItems((prev) =>
        prev.map((item) => (item.notif_id === notifId ? { ...item, is_read: 1 } : item))
      );
      setUnread((prev) => Math.max(0, prev - 1));
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '標記已讀失敗');
    } finally {
      setMarkingId(null);
    }
  };

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Row justify="space-between" align="middle" gutter={[12, 12]}>
          <Col xs={24} sm="auto">
            <Space size="small">
              <Title level={4} style={{ margin: 0 }}>
                通知
              </Title>
              <Badge count={unread} showZero={false} />
            </Space>
            <div>
              <Text type="secondary">未讀通知：{unread} 則</Text>
            </div>
          </Col>
          <Col xs={24} sm="auto">
            <Button
              icon={<ReloadOutlined />}
              onClick={() => void loadNotifications()}
              loading={loading}
            >
              重新整理
            </Button>
          </Col>
        </Row>
      </Card>

      {errorMessage && (
        <Alert
          type="error"
          showIcon
          message={errorMessage}
          closable
          onClose={() => setErrorMessage(null)}
          action={
            <Button size="small" onClick={() => void loadNotifications()}>
              重試
            </Button>
          }
        />
      )}

      <Card
        title="通知列表"
        extra={!loading ? <Text type="secondary">共 {items.length} 則</Text> : null}
        size="small"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="載入通知中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
          </div>
        ) : items.length === 0 ? (
          <Empty description="目前沒有通知" />
        ) : (
          <List
            itemLayout="vertical"
            dataSource={items}
            renderItem={(item) => {
              const isRead = Boolean(item.is_read);
              return (
                <List.Item
                  key={item.notif_id}
                  extra={
                    !isRead ? (
                      <Button
                        size="small"
                        icon={<CheckOutlined />}
                        loading={markingId === item.notif_id}
                        onClick={() => void handleMarkRead(item.notif_id)}
                      >
                        標記已讀
                      </Button>
                    ) : null
                  }
                >
                  <Space direction="vertical" size={4} style={{ width: '100%' }}>
                    <Space size="small" wrap>
                      <Tag color={isRead ? 'default' : 'blue'} style={{ marginInlineEnd: 0 }}>
                        {isRead ? '已讀' : '未讀'}
                      </Tag>
                      <Text type="secondary">{item.created_at}</Text>
                    </Space>
                    <Text strong={!isRead}>{item.message}</Text>
                  </Space>
                </List.Item>
              );
            }}
          />
        )}
      </Card>
    </Space>
  );
}
