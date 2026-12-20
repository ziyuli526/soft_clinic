import { Button, Layout, Space, Tag, Typography } from 'antd';
import { LogoutOutlined } from '@ant-design/icons';
import { Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { ROLE_LABELS } from '../routes/rolePaths';

const { Header, Content } = Layout;
const { Title, Text } = Typography;

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          paddingInline: 24,
        }}
      >
        <Title level={4} style={{ color: '#fff', margin: 0 }}>
          Soft Clinic
        </Title>
        {user && (
          <Space size="middle">
            <Text style={{ color: '#fff' }}>{user.name}</Text>
            <Tag color="blue">{ROLE_LABELS[user.role]}</Tag>
            <Button icon={<LogoutOutlined />} onClick={handleLogout}>
              登出
            </Button>
          </Space>
        )}
      </Header>
      <Content style={{ padding: 24 }}>
        <Outlet />
      </Content>
    </Layout>
  );
}
