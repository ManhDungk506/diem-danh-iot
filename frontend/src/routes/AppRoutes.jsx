import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import Layout from '../components/layout/Layout';
import ProtectedRoute from '../components/ProtectedRoute';

import LoginPage from '../pages/LoginPage';
import DashboardPage from '../pages/DashboardPage';
import StudentsPage from '../pages/StudentsPage';
import StudentDetailPage from '../pages/StudentDetailPage';
import SessionsPage from '../pages/SessionsPage';
import ClassesPage from '../pages/ClassesPage';
import DevicesPage from '../pages/DevicesPage';
import ReportsPage from '../pages/ReportsPage';
import AttendanceHistoryPage from '../pages/AttendanceHistoryPage';
import AiAnalysisPage from '../pages/AiAnalysisPage';
import AdministrationPage from '../pages/AdministrationPage';
import SessionAttendancePage from '../pages/SessionAttendancePage';
import RfidCardsPage from '../pages/RfidCardsPage';

function HomeRedirect() {
  return <Navigate to="/dashboard" replace />;
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<HomeRedirect />} />
        <Route path="dashboard" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><DashboardPage /></ProtectedRoute>} />
        <Route path="students" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><StudentsPage /></ProtectedRoute>} />
        <Route path="students/:id" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><StudentDetailPage /></ProtectedRoute>} />
        <Route path="rfid-cards" element={<ProtectedRoute allowedRoles={['admin']}><RfidCardsPage /></ProtectedRoute>} />
        <Route path="classes" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><ClassesPage /></ProtectedRoute>} />
        <Route path="sessions" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><SessionsPage /></ProtectedRoute>} />
        <Route path="attendance-history" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><AttendanceHistoryPage /></ProtectedRoute>} />
        <Route path="devices" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><DevicesPage /></ProtectedRoute>} />
        <Route path="reports" element={<ProtectedRoute allowedRoles={['admin', 'lecturer']}><ReportsPage /></ProtectedRoute>} />
        <Route path="ai-analysis" element={<AiAnalysisPage />} />
        <Route path="session-attendance" element={<SessionAttendancePage />} />
        <Route path="training/:section" element={<ClassesPage />} />
        <Route path="lecturers" element={<ProtectedRoute allowedRoles={['admin']}><AdministrationPage /></ProtectedRoute>} />
        <Route path="accounts" element={<ProtectedRoute allowedRoles={['admin']}><AdministrationPage /></ProtectedRoute>} />
        <Route path="system-logs" element={<ProtectedRoute allowedRoles={['admin']}><AdministrationPage logsOnly /></ProtectedRoute>} />
      </Route>

      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  );
}
