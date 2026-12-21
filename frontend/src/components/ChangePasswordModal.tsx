import { useState } from 'react';
import { Alert, Form, Input, Modal, message } from 'antd';
import { api } from '../services/api';
import { setToken } from '../services/token';
import { ApiError } from '../types/api';

interface Values {
  old_password: string;
  new_password: string;
  confirm: string;
}

/** 修改密碼。成功後舊權杖全部失效，改用後端回傳的新權杖（spec PUT /auth/password）。 */
export function ChangePasswordModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form] = Form.useForm<Values>();
  const [saving, setSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const close = () => {
    form.resetFields();
    setErrorMessage(null);
    onClose();
  };

  const submit = async (values: Values) => {
    setSaving(true);
    setErrorMessage(null);
    try {
      const { data } = await api.put<{ message: string; token: string }>('/auth/password', {
        old_password: values.old_password,
        new_password: values.new_password,
      });
      setToken(data.token);
      message.success('密碼已更新，其他裝置需要重新登入');
      close();
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : '修改密碼失敗，請稍後再試');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="修改密碼"
      open={open}
      onCancel={close}
      onOk={() => form.submit()}
      okText="確認修改"
      cancelText="取消"
      confirmLoading={saving}
      destroyOnHidden
    >
      {errorMessage && <Alert type="error" showIcon message={errorMessage} style={{ marginBottom: 16 }} />}
      <Form<Values> form={form} layout="vertical" onFinish={submit} requiredMark={false}>
        <Form.Item label="舊密碼" name="old_password" rules={[{ required: true, message: '請輸入舊密碼' }]}>
          <Input.Password autoComplete="current-password" />
        </Form.Item>
        <Form.Item
          label="新密碼"
          name="new_password"
          rules={[
            { required: true, message: '請輸入新密碼' },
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
        <Form.Item
          label="確認新密碼"
          name="confirm"
          dependencies={['new_password']}
          rules={[
            { required: true, message: '請再輸入一次新密碼' },
            ({ getFieldValue }) => ({
              validator: (_, value?: string) =>
                !value || value === getFieldValue('new_password')
                  ? Promise.resolve()
                  : Promise.reject(new Error('兩次輸入的密碼不一致')),
            }),
          ]}
        >
          <Input.Password autoComplete="new-password" />
        </Form.Item>
      </Form>
    </Modal>
  );
}
