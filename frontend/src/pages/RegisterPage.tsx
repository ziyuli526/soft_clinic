import { useState } from 'react';
import { Alert, Button, Card, Col, DatePicker, Form, Input, Row, Select, Typography, message } from 'antd';
import type { Dayjs } from 'dayjs';
import { Link, useNavigate } from 'react-router-dom';
import { register } from '../services/auth';
import { ApiError } from '../types/api';
import { GENDER_LABELS, type Gender } from '../types/clinic';

const { Title } = Typography;

interface RegisterFormValues {
  name: string;
  email: string;
  password: string;
  confirm: string;
  phone?: string;
  id_number?: string;
  birthday?: Dayjs;
  gender?: Gender;
}

const optional = (value?: string) => (value?.trim() ? value.trim() : undefined);

export function RegisterPage() {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleFinish = async (values: RegisterFormValues) => {
    setSubmitting(true);
    setErrorMessage(null);
    try {
      await register({
        name: values.name.trim(),
        email: values.email.trim(),
        password: values.password,
        phone: optional(values.phone),
        id_number: optional(values.id_number)?.toUpperCase(),
        birthday: values.birthday?.format('YYYY-MM-DD'),
        gender: values.gender,
      });
      message.success('註冊成功，請登入');
      navigate('/login', { replace: true });
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '註冊失敗，請稍後再試');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f5f5f5',
        padding: 24,
      }}
    >
      <Card style={{ width: '100%', maxWidth: 560 }}>
        <Title level={3} style={{ textAlign: 'center', marginBottom: 16 }}>
          病患註冊
        </Title>

        {errorMessage && (
          <Alert type="error" message={errorMessage} showIcon style={{ marginBottom: 16 }} />
        )}

        <Form<RegisterFormValues> layout="vertical" onFinish={handleFinish} autoComplete="off" requiredMark={false}>
          <Form.Item label="姓名" name="name" rules={[{ required: true, whitespace: true, message: '請輸入姓名' }]}>
            <Input maxLength={50} />
          </Form.Item>

          <Form.Item
            label="Email"
            name="email"
            rules={[
              { required: true, message: '請輸入 email' },
              { type: 'email', message: 'email 格式不正確' },
            ]}
          >
            <Input autoComplete="email" />
          </Form.Item>

          <Row gutter={12}>
            <Col xs={24} sm={12}>
              <Form.Item
                label="密碼"
                name="password"
                rules={[
                  { required: true, message: '請輸入密碼' },
                  { min: 8, message: '密碼至少 8 碼' },
                  {
                    validator: (_, value?: string) =>
                      value && new TextEncoder().encode(value).length > 72
                        ? Promise.reject(new Error('密碼最多 72 bytes（中文字一字約 3 bytes）'))
                        : Promise.resolve(),
                  },
                ]}
              >
                <Input.Password autoComplete="new-password" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                label="確認密碼"
                name="confirm"
                dependencies={['password']}
                rules={[
                  { required: true, message: '請再輸入一次密碼' },
                  ({ getFieldValue }) => ({
                    validator: (_, value?: string) =>
                      !value || value === getFieldValue('password')
                        ? Promise.resolve()
                        : Promise.reject(new Error('兩次輸入的密碼不一致')),
                  }),
                ]}
              >
                <Input.Password autoComplete="new-password" />
              </Form.Item>
            </Col>
          </Row>


          <Row gutter={12}>
            <Col xs={24} sm={12}>
              <Form.Item label="電話" name="phone">
                <Input maxLength={20} />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item label="性別" name="gender">
                <Select
                  allowClear
                  options={(Object.keys(GENDER_LABELS) as Gender[]).map((key) => ({ value: key, label: GENDER_LABELS[key] }))}
                />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={12}>
            <Col xs={24} sm={12}>
              <Form.Item
                label="身分證號"
                name="id_number"
                extra="曾在櫃檯建檔者，填寫身分證號與生日即可綁定原本的資料"
                rules={[{ pattern: /^[A-Za-z][0-9]{9}$/, message: '身分證號格式錯誤（1 個英文字母加 9 個數字）' }]}
              >
                <Input style={{ textTransform: 'uppercase' }} maxLength={10} />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item
                label="生日"
                name="birthday"
                dependencies={['id_number']}
                rules={[
                  ({ getFieldValue }) => ({
                    validator: (_, value?: Dayjs) =>
                      optional(getFieldValue('id_number')) && !value
                        ? Promise.reject(new Error('填寫身分證號時生日為必填'))
                        : Promise.resolve(),
                  }),
                ]}
              >
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>



          <Form.Item style={{ marginBottom: 0 }}>
            <Button type="primary" htmlType="submit" block loading={submitting}>
              註冊
            </Button>
          </Form.Item>
        </Form>

        <div style={{ textAlign: 'center', marginTop: 16 }}>
          <Link to="/login">已有帳號，前往登入</Link>
        </div>
      </Card>
    </div>
  );
}
