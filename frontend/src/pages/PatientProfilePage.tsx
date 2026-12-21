import { useCallback, useEffect, useState } from 'react';
import { KeyOutlined } from '@ant-design/icons';
import { ChangePasswordModal } from '../components/ChangePasswordModal';
import {
  Alert,
  Button,
  Col,
  Row,
  Card,
  Descriptions,
  Form,
  Input,
  Select,
  Space,
  Spin,
  Typography,
} from 'antd';
import { ReloadOutlined, SaveOutlined } from '@ant-design/icons';
import { getProfile, updateProfile } from '../services/clinic';
import { ApiError } from '../types/api';
import {
  GENDER_LABELS,
  type Gender,
  type PatientProfile,
  type UpdateProfileRequest,
} from '../types/clinic';

const { Title, Text } = Typography;

interface ProfileFormValues {
  name: string;
  phone?: string;
  birthday?: string;
  gender?: Gender;
  emergency_contact?: string;
  emergency_phone?: string;
}

const PHONE_PATTERN = /^\+?[0-9\-\s]{8,20}$/;

export function PatientProfilePage() {
  const [form] = Form.useForm<ProfileFormValues>();

  const [profile, setProfile] = useState<PatientProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [saving, setSaving] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [passwordOpen, setPasswordOpen] = useState(false);

  const syncForm = useCallback(
    (data: PatientProfile) => {
      form.setFieldsValue({
        name: data.name,
        phone: data.phone ?? '',
        birthday: data.birthday ?? '',
        gender: data.gender ?? undefined,
        emergency_contact: data.emergency_contact ?? '',
        emergency_phone: data.emergency_phone ?? '',
      });
    },
    [form]
  );

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await getProfile();
      setProfile(data);
      syncForm(data);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '無法取得個人資料');
    } finally {
      setLoading(false);
    }
  }, [syncForm]);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  const handleFinish = async (values: ProfileFormValues) => {
    setSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    const payload: UpdateProfileRequest = {
      name: values.name.trim(),
      phone: values.phone?.trim() || null,
      birthday: values.birthday?.trim() || null,
      gender: values.gender ?? null,
      emergency_contact: values.emergency_contact?.trim() || null,
      emergency_phone: values.emergency_phone?.trim() || null,
    };

    try {
      const updated = await updateProfile(payload);
      setProfile(updated);
      syncForm(updated);
      setSuccessMessage('個人資料已更新');
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '更新個人資料失敗');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card size="small">
        <Space align="start" style={{ width: '100%', justifyContent: 'space-between' }} wrap>
          <Space direction="vertical" size={2}>
            <Title level={4} style={{ margin: 0 }}>
              個人資料
            </Title>
            <Text type="secondary">
              可修改姓名、電話、生日、性別與緊急聯絡人；Email 與身分證號無法自行修改。
            </Text>
          </Space>
          <Button icon={<KeyOutlined />} onClick={() => setPasswordOpen(true)}>
            修改密碼
          </Button>
        </Space>
      </Card>

      {successMessage && (
        <Alert
          type="success"
          message={successMessage}
          showIcon
          closable
          onClose={() => setSuccessMessage(null)}
        />
      )}

      {errorMessage && (
        <Alert
          type="error"
          message={errorMessage}
          showIcon
          closable
          onClose={() => setErrorMessage(null)}
          action={
            !profile ? (
              <Button size="small" onClick={() => void loadProfile()}>
                重試
              </Button>
            ) : undefined
          }
        />
      )}

      <Card
        size="small"
        extra={
          <Button
            icon={<ReloadOutlined />}
            onClick={() => void loadProfile()}
            loading={loading}
            size="small"
          >
            重新載入
          </Button>
        }
        title="基本資料"
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: '32px 0' }}>
            <Spin tip="載入個人資料中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
          </div>
        ) : !profile ? (
          <Text type="secondary">尚無可顯示的個人資料</Text>
        ) : (
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            <Descriptions column={1} bordered size="small">
              <Descriptions.Item label="病患編號">{profile.patient_id}</Descriptions.Item>
              <Descriptions.Item label="Email">{profile.email ?? '-'}</Descriptions.Item>
              <Descriptions.Item label="身分證號">{profile.id_number ?? '-'}</Descriptions.Item>
            </Descriptions>

            <Form<ProfileFormValues>
              form={form}
              layout="vertical"
              onFinish={(v) => void handleFinish(v)}
              autoComplete="off"
            >
              <Row gutter={16}>
                <Col xs={24} md={12}>
                  <Form.Item
                    label="姓名"
                    name="name"
                    rules={[
                      { required: true, whitespace: true, message: '請輸入姓名' },
                      { max: 100, message: '姓名最多 100 字' },
                    ]}
                  >
                    <Input placeholder="請輸入姓名" maxLength={100} />
                  </Form.Item>
                </Col>
                <Col xs={24} md={12}>
                  <Form.Item
                    label="電話"
                    name="phone"
                    rules={[
                      {
                        pattern: PHONE_PATTERN,
                        message: '電話需為 8～15 位數字',
                      },
                    ]}
                  >
                    <Input placeholder="例如：0912345678" />
                  </Form.Item>
                </Col>
              </Row>
              <Row gutter={16}>
                <Col xs={24} md={12}>
                  <Form.Item label="生日" name="birthday">
                    <Input type="date" />
                  </Form.Item>
                </Col>
                <Col xs={24} md={12}>
                  <Form.Item label="性別" name="gender">
                    <Select<Gender>
                      allowClear
                      placeholder="請選擇性別"
                      options={(Object.keys(GENDER_LABELS) as Gender[]).map((key) => ({
                        value: key,
                        label: GENDER_LABELS[key],
                      }))}
                    />
                  </Form.Item>
                </Col>
              </Row>
              <Row gutter={16}>
                <Col xs={24} md={12}>
                  <Form.Item
                    label="緊急聯絡人"
                    name="emergency_contact"
                    rules={[{ max: 100, message: '緊急聯絡人最多 100 字' }]}
                  >
                    <Input placeholder="請輸入緊急聯絡人姓名" maxLength={100} />
                  </Form.Item>
                </Col>
                <Col xs={24} md={12}>
                  <Form.Item
                    label="緊急聯絡電話"
                    name="emergency_phone"
                    rules={[
                      {
                        pattern: PHONE_PATTERN,
                        message: '電話需為 8～15 位數字',
                      },
                    ]}
                  >
                    <Input placeholder="例如：0987654321" />
                  </Form.Item>
                </Col>
              </Row>

              <Form.Item style={{ marginBottom: 0 }}>
                <Button
                  type="primary"
                  htmlType="submit"
                  icon={<SaveOutlined />}
                  loading={saving}
                  block
                >
                  儲存變更
                </Button>
              </Form.Item>
            </Form>
          </Space>
        )}
      </Card>

      <ChangePasswordModal open={passwordOpen} onClose={() => setPasswordOpen(false)} />
    </Space>
  );
}
