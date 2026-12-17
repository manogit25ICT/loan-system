import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import CustomersPage from './pages/CustomersPage';
import LoansPage from './pages/LoansPage';
import PaymentsPage from './pages/PaymentsPage';
import CashInHandPage from './pages/CashInHandPage';
import LoanListPage from './pages/LoanListPage';
import PeoplePage from './pages/PeoplePage';
import DailyLoansPage from './pages/DailyLoansPage';
import WeeklyLoansPage from './pages/WeeklyLoansPage';
import MonthlyLoansPage from './pages/MonthlyLoansPage';
import DeveloperPage from './pages/DeveloperPage';
import AssignmentsPage from './pages/AssignmentsPage';
import CollectorManagePage from './pages/CollectorManagePage';
import CollectorPerformancePage from './pages/CollectorPerformancePage';
import CompletedLoansPage from './pages/CompletedLoansPage';
import ReportsPage from './pages/ReportsPage';
import AuditPage from './pages/AuditPage';
import LoanCalculatorPage from './pages/LoanCalculatorPage';
import BackupPage from './pages/BackupPage';
import ProtectedRoute from './pages/ProtectedRoute';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<Layout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/customers" element={<CustomersPage />} />
            <Route path="/loans" element={<LoansPage />} />
            <Route path="/daily-loans" element={<DailyLoansPage />} />
            <Route path="/weekly-loans" element={<WeeklyLoansPage />} />
            <Route path="/monthly-loans" element={<MonthlyLoansPage />} />
            <Route path="/payments" element={<PaymentsPage />} />
            <Route path="/completed-loans" element={<CompletedLoansPage />} />
            <Route path="/cash-in-hand" element={<CashInHandPage />} />
            <Route path="/loan-list" element={<LoanListPage />} />
            <Route path="/people" element={<PeoplePage />} />
            <Route path="/assignments" element={<AssignmentsPage />} />
            <Route path="/collectors" element={<CollectorManagePage />} />
            <Route path="/collector-performance" element={<CollectorPerformancePage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/audit" element={<AuditPage />} />
            <Route path="/loan-calculator" element={<LoanCalculatorPage />} />
            <Route path="/backups" element={<BackupPage />} />
            <Route path="/developer" element={<DeveloperPage />} />
          </Route>
        </Route>
        <Route path="/" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  );
}