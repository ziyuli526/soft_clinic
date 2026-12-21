import { Spin } from 'antd';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { ProtectedRoute } from '../components/ProtectedRoute';
import { useAuth } from '../hooks/useAuth';
import { AppLayout } from '../layouts/AppLayout';

import { AdminHomePage } from '../pages/AdminHomePage';
import { AdminDepartmentsPage } from '../pages/AdminDepartmentsPage';
import { AdminDoctorsPage } from '../pages/AdminDoctorsPage';
import { AdminSchedulesPage } from '../pages/AdminSchedulesPage';
import { AdminUsersPage } from '../pages/AdminUsersPage';
import { AdminMedicinesPage } from '../pages/AdminMedicinesPage';
import { AdminDashboardPage } from '../pages/AdminDashboardPage';
import { CounterHomePage } from '../pages/CounterHomePage';
import { DoctorHomePage } from '../pages/DoctorHomePage';
import { DoctorClinicPage } from '../pages/DoctorClinicPage';
import { LoginPage } from '../pages/LoginPage';
import { RegisterPage } from '../pages/RegisterPage';
import { QueueBoardPage } from '../pages/QueueBoardPage';

import { CounterPatientsPage } from '../pages/CounterPatientsPage';
import { CounterAppointmentsPage } from '../pages/CounterAppointmentsPage';
import { CounterWalkInBookingPage } from '../pages/CounterWalkInBookingPage';
import { CounterSchedulesPage } from '../pages/CounterSchedulesPage';
import CounterPaymentsPage from '../pages/CounterPaymentsPage';

import { PatientAppointmentConfirmPage } from '../pages/PatientAppointmentConfirmPage';
import { PatientAppointmentResultPage } from '../pages/PatientAppointmentResultPage';
import { PatientAppointmentsPage } from '../pages/PatientAppointmentsPage';
import { PatientHomePage } from '../pages/PatientHomePage';
import { PatientNotificationsPage } from '../pages/PatientNotificationsPage';
import { PatientProfilePage } from '../pages/PatientProfilePage';
import { PatientQueuePage } from '../pages/PatientQueuePage';
import { PatientRecordsPage } from '../pages/PatientRecordsPage';
import { PatientSchedulesPage } from '../pages/PatientSchedulesPage';

import { getRoleHomePath } from './rolePaths';

function HomeRedirect() {
  const { user, isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <Spin size="large" tip="載入中..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin>
      </div>
    );
  }

  if (isAuthenticated && user) {
    return <Navigate to={getRoleHomePath(user.role)} replace />;
  }

  return <Navigate to="/login" replace />;
}

export const router = createBrowserRouter([
  {
    path: '/',
    element: <HomeRedirect />,
  },
  {
    path: '/login',
    element: <LoginPage />,
  },
  {
    path: '/register',
    element: <RegisterPage />,
  },
  {
    // 候診室叫號看板：公開頁面，不需登入
    path: '/board',
    element: <QueueBoardPage />,
  },

  // 病患端
  {
    path: '/patient',
    element: (
      <ProtectedRoute allowedRoles={['patient']}>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        index: true,
        element: <PatientHomePage />,
      },
      {
        path: 'schedules',
        element: <PatientSchedulesPage />,
      },
      {
        path: 'appointments',
        element: <PatientAppointmentsPage />,
      },
      {
        path: 'appointments/confirm',
        element: <PatientAppointmentConfirmPage />,
      },
      {
        path: 'appointments/result',
        element: <PatientAppointmentResultPage />,
      },
      {
        path: 'queue',
        element: <PatientQueuePage />,
      },
      {
        path: 'records',
        element: <PatientRecordsPage />,
      },
      {
        path: 'notifications',
        element: <PatientNotificationsPage />,
      },
      {
        path: 'profile',
        element: <PatientProfilePage />,
      },
    ],
  },

  // 櫃檯端
  {
    path: '/counter',
    element: (
      <ProtectedRoute allowedRoles={['counter']}>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        index: true,
        element: <CounterHomePage />,
      },
      {
        path: 'patients',
        element: <CounterPatientsPage />,
      },
      {
        path: 'appointments',
        element: <CounterAppointmentsPage />,
      },
      {
        path: 'walk-in-booking',
        element: <CounterWalkInBookingPage />,
      },
      {
        path: 'schedules',
        element: <CounterSchedulesPage />,
      },
      {
        path: 'payments',
        element: <CounterPaymentsPage />,
      },
    ],
  },

  // 醫師端
  {
    path: '/doctor',
    element: (
      <ProtectedRoute allowedRoles={['doctor']}>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        index: true,
        element: <DoctorHomePage />,
      },
      {
        path: 'clinic',
        element: <DoctorClinicPage />,
      },
    ],
  },

  // 管理員端
  {
    path: '/admin',
    element: (
      <ProtectedRoute allowedRoles={['admin']}>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        index: true,
        element: <AdminHomePage />,
      },
      {
        path: 'departments',
        element: <AdminDepartmentsPage />,
      },
      {
        path: 'doctors',
        element: <AdminDoctorsPage />,
      },
      {
        path: 'schedules',
        element: <AdminSchedulesPage />,
      },
      {
        path: 'users',
        element: <AdminUsersPage />,
      },
      {
        path: 'medicines',
        element: <AdminMedicinesPage />,
      },
      {
        path: 'dashboard',
        element: <AdminDashboardPage />,
      },
    ],
  },

  {
    path: '*',
    element: <Navigate to="/" replace />,
  },
]);
