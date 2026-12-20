import { type MenuProps } from 'antd';
import { HomeOutlined } from '@ant-design/icons';
import type { UserRole } from '../types/auth';

export const ROLE_MENUS: Record<UserRole, NonNullable<MenuProps['items']>> = {
  patient: [
    {
      key: '/patient',
      label: '病患首頁',
      icon: <HomeOutlined />,
    },
  ],
  counter: [
    {
      key: '/counter',
      label: '櫃檯首頁',
      icon: <HomeOutlined />,
    },
  ],
  doctor: [
    {
      key: '/doctor',
      label: '醫師首頁',
      icon: <HomeOutlined />,
    },
  ],
  admin: [
    {
      key: '/admin',
      label: '管理員首頁',
      icon: <HomeOutlined />,
    },
  ],
};
