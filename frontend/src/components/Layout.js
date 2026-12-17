import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { getProfile, getSystemSettings } from '../api';

const navigation = [
  { label: 'Dashboard', to: '/dashboard', permission: 'dashboard', color: '#3976a8' },
  { label: 'Customers', to: '/customers', permission: 'customers', color: '#2b806d' },
  { label: 'Loans', to: '/loans', permission: 'loans', color: '#648143' },
  { label: 'Loan list', to: '/loan-list', permission: 'loan-list', color: '#8b6a36' },
  { label: 'Daily collections', to: '/assignments', permission: 'assignments', color: '#c06b34' },
  { label: 'Payments', to: '/payments', permission: 'payments', color: '#655f9f' },
  { label: 'Completed loans', to: '/completed-loans', permission: 'completed-payments', color: '#4f8064' },
  { label: 'Cash close', to: '/cash-in-hand', permission: 'cash-in-hand', color: '#a67926' },
  { label: 'Reports', to: '/reports', permission: 'reports', color: '#a25858' },
  { label: 'Collector performance', to: '/collector-performance', permission: 'collector-performance', color: '#587a56', roles: ['admin', 'manager'] },
  { label: 'Collectors', to: '/collectors', permission: 'collectors', color: '#356d78', roles: ['admin'] },
  { label: 'Audit log', to: '/audit', permission: 'audit', color: '#975b40', roles: ['admin'] },
  { label: 'Backup & restore', to: '/backups', permission: 'backups', color: '#3e725f', roles: ['admin'] },
  { label: 'Loan calculator', to: '/loan-calculator', permission: 'loan-calculator', color: '#387f8b' },
  { label: 'Settings', to: '/developer', permission: 'settings', color: '#64707a', roles: ['admin'] },
];

export default function Layout() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [profile, setProfile] = useState({ role: '' });
  const [settings, setSettings] = useState({ company_name: 'LoanFlow Pro', primary_color: '#2563eb', accent_color: '#f59e0b' });
  const visibleNavigation = navigation.filter((item) =>
    (!item.roles || item.roles.includes(profile.role)) &&
    (profile.role !== 'collector' || (profile.page_permissions || []).includes(item.permission))
  );
  const pageAccent = navigation.find((item) => pathname === item.to || pathname.startsWith(`${item.to}/`))?.color || settings.primary_color;

  useEffect(() => {
    getProfile().then(res => setProfile(res.data)).catch(() => {});
    getSystemSettings().then(res => setSettings(res.data)).catch(() => {});
  }, []);

  const signOut = () => {
    ['access', 'refresh', 'role', 'username', 'page_permissions'].forEach((key) => localStorage.removeItem(key));
    navigate('/login', { replace: true });
  };

  return (
    <div className="app-shell min-vh-100" style={{ '--brand-accent': settings.primary_color || '#0f766e', '--page-accent': pageAccent || '#0f766e' }}>
      <nav className="navbar app-topbar navbar-dark">
        <div className="container-fluid">
          <Link className="navbar-brand fw-bold d-flex align-items-center gap-2" to="/dashboard"><span className="brand-mark">L</span>{settings.company_name || 'LoanFlow Pro'}</Link>
          <div className="ms-auto d-flex align-items-center gap-3">
            <span className="topbar-identity"><strong>{profile.username || 'Staff workspace'}</strong><small>{profile.role || 'Loading account'}</small></span>
            <button type="button" className="btn btn-sm btn-outline-light" onClick={signOut}>Sign out</button>
          </div>
        </div>
      </nav>

      <nav className="mobile-nav d-lg-none" aria-label="Primary navigation">
        {visibleNavigation.map((item) => <NavLink key={item.to} style={{ '--nav-color': item.color }} className={({ isActive }) => `mobile-nav-link${isActive ? ' active' : ''}`} to={item.to}>{item.label}</NavLink>)}
      </nav>

      <div className="container-fluid">
        <div className="row">
          <aside className="app-sidebar col-xl-2 col-lg-3 d-none d-lg-block">
            <div className="sidebar-inner">
              <div className="sidebar-heading"><small>WORKSPACE</small><strong>{settings.company_name || 'LoanFlow Pro'}</strong></div>
              <nav className="nav flex-column app-navigation" aria-label="Primary navigation">
                {visibleNavigation.map((item) => <NavLink key={item.to} style={{ '--nav-color': item.color }} className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`} to={item.to}>{item.label}</NavLink>)}
              </nav>
              <div className="sidebar-footer"><span className="status-dot" /> Loan operations online</div>
            </div>
          </aside>
          <main className="app-content col-xl-10 col-lg-9 px-3 px-md-4 py-4" data-page={pathname.replaceAll('/', '-').replace(/^-/, '') || 'dashboard'}>
            <div key={pathname} className="page-transition"><Outlet /></div>
          </main>
        </div>
      </div>
    </div>
  );
}
