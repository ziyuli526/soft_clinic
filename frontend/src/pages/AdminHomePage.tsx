import { Card, Descriptions } from 'antd';
import { useAuth } from '../hooks/useAuth';
import { ROLE_LABELS } from '../routes/rolePaths';

export function AdminHomePage() {
  const { user } = useAuth();
  if (!user) return null;

  return (
    <Card title="管理員首頁">
      <Descriptions column={1} bordered size="small">
        <Descriptions.Item label="姓名">{user.name}</Descriptions.Item>
        <Descriptions.Item label="角色">{ROLE_LABELS[user.role]}</Descriptions.Item>
        <Descriptions.Item label="Email">{user.email ?? '-'}</Descriptions.Item>
        <Descriptions.Item label="電話">{user.phone ?? '-'}</Descriptions.Item>
      </Descriptions>
    </Card>
  );
}
