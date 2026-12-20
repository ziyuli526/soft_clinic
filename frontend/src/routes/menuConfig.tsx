import { type MenuProps } from 'antd';
import {
  BellOutlined,
  CalendarOutlined,
  ClockCircleOutlined,
  FileTextOutlined,
  HomeOutlined,
  UnorderedListOutlined,
  UserOutlined,
} from '@ant-design/icons';
import type { UserRole } from '../types/auth';

export const ROLE_MENUS: Record<UserRole, NonNullable<MenuProps['items']>> = {
  patient: [
    {
      key: '/patient',
      label: '病患首頁',
      icon: <HomeOutlined />,
    },
    {
      key: '/patient/schedules',
      label: '門診查詢',
      icon: <CalendarOutlined />,
    },
    {
      key: '/patient/appointments',
      label: '我的掛號',
      icon: <UnorderedListOutlined />,
    },
    {
      key: '/patient/queue',
      label: '候診進度',
      icon: <ClockCircleOutlined />,
    },
    {
      key: '/patient/records',
      label: '就診紀錄',
      icon: <FileTextOutlined />,
    },
    {
      key: '/patient/notifications',
      label: '通知',
      icon: <BellOutlined />,
    },
    {
      key: '/patient/profile',
      label: '個人資料',
      icon: <UserOutlined />,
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
