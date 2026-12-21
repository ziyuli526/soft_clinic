import { useState } from 'react';
import { Button, Drawer, Grid, Layout, Menu, Space, Tag, Typography } from 'antd';
import {
  KeyOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuOutlined,
  MenuUnfoldOutlined,
} from '@ant-design/icons';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { ChangePasswordModal } from '../components/ChangePasswordModal';
import { useAuth } from '../hooks/useAuth';
import { ROLE_MENUS } from '../routes/menuConfig';
import { ROLE_LABELS } from '../routes/rolePaths';

const { Header, Sider, Content } = Layout;
const { Title, Text } = Typography;
const { useBreakpoint } = Grid;

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const screens = useBreakpoint();

  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [passwordOpen, setPasswordOpen] = useState(false);

  if (!user) {
    return null;
  }

  const isPatient = user.role === 'patient';
  const menuItems = ROLE_MENUS[user.role];
  const isDesktop = Boolean(screens.lg);
  const isTabletOrUp = Boolean(screens.md);

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  const handleMenuClick = ({ key }: { key: string }) => {
    navigate(key);
    setDrawerOpen(false);
  };

  const selectedKeys = [location.pathname];

  const brandBlock = (
    <div
      style={{
        height: 64,
        display: 'flex',
        alignItems: 'center',
        justifyContent: collapsed && !isPatient && isDesktop ? 'center' : 'flex-start',
        paddingInline: collapsed && !isPatient && isDesktop ? 0 : 20,
        borderBottom: '1px solid rgba(255, 255, 255, 0.12)',
      }}
    >
      <Title level={4} style={{ color: '#fff', margin: 0, whiteSpace: 'nowrap' }}>
        {collapsed && !isPatient && isDesktop ? 'SC' : 'Soft Clinic'}
      </Title>
    </div>
  );

  const userActions = (
    <Space size={isTabletOrUp ? 'middle' : 'small'} wrap={false}>
      {isTabletOrUp && <Text>{user.name}</Text>}
      <Tag color="blue" style={{ marginInlineEnd: 0 }}>
        {ROLE_LABELS[user.role]}
      </Tag>
      {/* 病患在個人資料頁修改密碼；後台人員在這裡 */}
      {!isPatient && (
        <Button icon={<KeyOutlined />} onClick={() => setPasswordOpen(true)} size={isTabletOrUp ? 'middle' : 'small'}>
          {isTabletOrUp ? '修改密碼' : null}
        </Button>
      )}
      <ChangePasswordModal open={passwordOpen} onClose={() => setPasswordOpen(false)} />
      <Button
        icon={<LogoutOutlined />}
        onClick={handleLogout}
        size={isTabletOrUp ? 'middle' : 'small'}
      >
        {isTabletOrUp ? '登出' : null}
      </Button>
    </Space>
  );

  // 病患端：手機優先 RWD（頂部導覽列 + 手機抽屜選單 / 桌面水平選單）
  if (isPatient) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Header
          style={{
            position: 'sticky',
            top: 0,
            zIndex: 100,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: '#fff',
            borderBottom: '1px solid #f0f0f0',
            paddingInline: isTabletOrUp ? 24 : 12,
            gap: 12,
          }}
        >
          <Space size="small" style={{ minWidth: 0 }}>
            {!isTabletOrUp && (
              <Button
                type="text"
                icon={<MenuOutlined />}
                aria-label="開啟選單"
                onClick={() => setDrawerOpen(true)}
              />
            )}
            <Title level={5} style={{ margin: 0, whiteSpace: 'nowrap' }}>
              Soft Clinic
            </Title>
            {isTabletOrUp && (
              <Menu
                mode="horizontal"
                selectedKeys={selectedKeys}
                items={menuItems}
                onClick={handleMenuClick}
                style={{ borderBottom: 'none', minWidth: 200 }}
              />
            )}
          </Space>
          {userActions}
        </Header>

        <Drawer
          title="選單"
          placement="left"
          width={240}
          open={drawerOpen}
          onClose={() => setDrawerOpen(false)}
          styles={{ body: { padding: 0 } }}
        >
          <div style={{ padding: '12px 16px', borderBottom: '1px solid #f0f0f0' }}>
            <Text strong>{user.name}</Text>
            <div>
              <Tag color="blue" style={{ marginTop: 4 }}>
                {ROLE_LABELS[user.role]}
              </Tag>
            </div>
          </div>
          <Menu
            mode="inline"
            selectedKeys={selectedKeys}
            items={menuItems}
            onClick={handleMenuClick}
            style={{ borderInlineEnd: 'none' }}
          />
        </Drawer>

        <Content
          style={{
            padding: isTabletOrUp ? 24 : 12,
            width: '100%',
            maxWidth: 960,
            marginInline: 'auto',
          }}
        >
          <Outlet />
        </Content>
      </Layout>
    );
  }

  // 後台（櫃檯 / 醫師 / 管理員）：桌面優先、兼顧平板（可收合側邊選單 + 平板/手機抽屜選單）
  return (
    <Layout style={{ minHeight: '100vh' }}>
      {isDesktop && (
        <Sider
          collapsible
          collapsed={collapsed}
          trigger={null}
          width={220}
          collapsedWidth={72}
          style={{
            position: 'sticky',
            top: 0,
            height: '100vh',
            overflow: 'auto',
          }}
        >
          {brandBlock}
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={selectedKeys}
            items={menuItems}
            onClick={handleMenuClick}
          />
        </Sider>
      )}

      <Drawer
        title="Soft Clinic"
        placement="left"
        width={240}
        open={!isDesktop && drawerOpen}
        onClose={() => setDrawerOpen(false)}
        styles={{ body: { padding: 0 } }}
      >
        <Menu
          mode="inline"
          selectedKeys={selectedKeys}
          items={menuItems}
          onClick={handleMenuClick}
          style={{ borderInlineEnd: 'none' }}
        />
      </Drawer>

      <Layout>
        <Header
          style={{
            position: 'sticky',
            top: 0,
            zIndex: 100,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: '#fff',
            borderBottom: '1px solid #f0f0f0',
            paddingInline: isTabletOrUp ? 24 : 12,
          }}
        >
          <Space size="small">
            <Button
              type="text"
              icon={
                isDesktop ? (
                  collapsed ? (
                    <MenuUnfoldOutlined />
                  ) : (
                    <MenuFoldOutlined />
                  )
                ) : (
                  <MenuOutlined />
                )
              }
              aria-label="切換選單"
              onClick={() => (isDesktop ? setCollapsed((prev) => !prev) : setDrawerOpen(true))}
            />
            {!isDesktop && (
              <Title level={5} style={{ margin: 0, whiteSpace: 'nowrap' }}>
                Soft Clinic
              </Title>
            )}
          </Space>
          {userActions}
        </Header>

        <Content style={{ padding: isTabletOrUp ? 24 : 12 }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
