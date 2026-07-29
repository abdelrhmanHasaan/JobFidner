import { createBrowserRouter, Navigate } from 'react-router-dom';
import { ProtectedRoute } from '@/components/layout/ProtectedRoute';
import AppLayout from '@/components/layout/AppLayout';

// Pages
import Login from '@/features/auth/Login';
import Register from '@/features/auth/Register';
import Dashboard from '@/features/dashboard/Dashboard';
import UploadCV from '@/features/cv/UploadCV';
import ClarifyCV from '@/features/cv/ClarifyCV';
import ChatCVCreator from '@/features/cv/ChatCVCreator';
import JobSearch from '@/features/jobs/JobSearch';
import AdminDashboard from '@/features/admin/AdminDashboard';

const Dummy = ({ title }: { title: string }) => <div className="p-8 text-2xl font-heading">{title}</div>;

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Login />,
  },
  {
    path: '/login',
    element: <Login />,
  },
  {
    path: '/register',
    element: <Register />,
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppLayout />,
        children: [
          {
            path: '/dashboard',
            element: <Dashboard />,
          },
          {
            path: '/cv/upload',
            element: <UploadCV />,
          },
          {
            path: '/cv/create',
            element: <ChatCVCreator />,
          },
          {
            path: '/cv/:id/clarify',
            element: <ClarifyCV />,
          },
          {
            path: '/jobs/search',
            element: <JobSearch />,
          },
          {
            path: '/cv/:id/search',
            element: <JobSearch />,
          },
          {
            path: '/admin',
            element: <AdminDashboard />,
          },
        ]
      }
    ]
  },
  {
    element: <ProtectedRoute requireRole="admin" />,
    children: [
      {
        element: <AppLayout />,
        children: [
          {
            path: '/admin',
            element: <Dummy title="Admin Dashboard" />,
          }
        ]
      }
    ]
  },
  {
    // Catch-all: redirect any unknown route to login
    path: '*',
    element: <Navigate to="/" replace />,
  },
]);
