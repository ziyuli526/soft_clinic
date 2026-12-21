import { type MenuProps } from 'antd';
import {
  BellOutlined,
  CalendarOutlined,
  ClockCircleOutlined,
  FileTextOutlined,
  HomeOutlined,
  UnorderedListOutlined,
  UserOutlined,
  UserAddOutlined,
  DollarOutlined,
  TeamOutlined,
  MedicineBoxOutlined,
  ScheduleOutlined,
  BarChartOutlined,
} from '@ant-design/icons';

import type { UserRole } from '../types/auth';

export const ROLE_MENUS: Record<UserRole, NonNullable<MenuProps['items']>> = {
  // 病患端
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

  // 櫃檯端
  counter: [
    {
      key: '/counter',
      label: '櫃檯首頁',
      icon: <HomeOutlined />,
    },
    {
      key: '/counter/patients',
      label: '病患查詢與建檔',
      icon: <UserOutlined />,
    },
    {
      key: '/counter/appointments',
      label: '掛號管理',
      icon: <UnorderedListOutlined />,
    },
    {
      key: '/counter/walk-in-booking',
      label: '現場掛號',
      icon: <UserAddOutlined />,
    },
    {
      key: '/counter/schedules',
      label: '門診時段查詢',
      icon: <CalendarOutlined />,
    },
    {
      key: '/counter/payments',
      label: '收費管理',
      icon: <DollarOutlined />,
    },
  ],

  // 醫師端
  doctor: [
    {
      key: '/doctor',
      label: '醫師首頁',
      icon: <HomeOutlined />,
    },
    {
      key: '/doctor/clinic',
      label: '我的門診與候診清單',
      icon: <CalendarOutlined />,
    },
  ],

  // 管理員端
  admin: [
    {
      key: '/admin',
      label: '管理員首頁',
      icon: <HomeOutlined />,
    },
    {
      key: '/admin/departments',
      label: '科別管理',
      icon: <TeamOutlined />,
    },
    {
      key: '/admin/doctors',
      label: '醫師管理',
      icon: <MedicineBoxOutlined />,
    },
    {
      key: '/admin/schedules',
      label: '門診排班管理',
      icon: <ScheduleOutlined />,
    },
    {
      key: '/admin/users',
      label: '帳號管理',
      icon: <UserOutlined />,
    },
    {
      key: '/admin/medicines',
      label: '藥品管理',
      icon: <MedicineBoxOutlined />,
    },
    {
      key: '/admin/dashboard',
      label: '統計儀表板',
      icon: <BarChartOutlined />,
    },
  ],
};
