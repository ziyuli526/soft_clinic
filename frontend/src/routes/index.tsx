import { Spin } from 'antd';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { ProtectedRoute } from '../components/ProtectedRoute';
import { useAuth } from '../hooks/useAuth';
import { AppLayout } from '../layouts/AppLayout';
import { AdminHomePage } from '../pages/AdminHomePage';
import { CounterHomePage } from '../pages/CounterHomePage';
import { DoctorHomePage } from '../pages/DoctorHomePage';
import { LoginPage } from '../pages/LoginPage';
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
        <Spin size="large" tip="載入中..." />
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
    ],
  },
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
    ],
  },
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
    ],
  },
  {
    path: '*',
    element: <Navigate to="/" replace />,
  },
]);
