import { Layout, Typography } from 'antd';

const { Header, Content } = Layout;
const { Title } = Typography;

function App() {
  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header style={{ display: 'flex', alignItems: 'center' }}>
        <Title level={4} style={{ color: '#fff', margin: 0 }}>
          Soft Clinic
        </Title>
      </Header>
      <Content style={{ padding: 24 }}>
        <Typography.Text>Soft Clinic Frontend</Typography.Text>
      </Content>
    </Layout>
  );
}

export default App;
