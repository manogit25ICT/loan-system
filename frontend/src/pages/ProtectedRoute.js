import React, { useEffect, useState } from 'react';
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import { getProfile } from '../api';

const routePermissions = [
  ['/dashboard', 'dashboard'], ['/customers', 'customers'], ['/loans', 'loans'],
  ['/daily-loans', 'daily-loans'], ['/weekly-loans', 'weekly-loans'], ['/monthly-loans', 'monthly-loans'],
  ['/assignments', 'assignments'], ['/payments', 'payments'], ['/completed-loans', 'completed-payments'],
  ['/loan-calculator', 'loan-calculator'], ['/cash-in-hand', 'cash-in-hand'], ['/loan-list', 'loan-list'],
  ['/people', 'people'], ['/collectors', 'collectors'], ['/collector-performance', 'collector-performance'],
  ['/reports', 'reports'], ['/audit', 'audit'], ['/backups', 'backups'], ['/developer', 'settings'],
];

export default function ProtectedRoute() {
  const token = localStorage.getItem('access');
  const location = useLocation();
  const [profile, setProfile] = useState(null);
  const [loaded, setLoaded] = useState(false);
  const invalidToken = !token || token === 'null' || token === 'undefined' || !token.trim();

  useEffect(() => {
    if (invalidToken) return undefined;
    let active = true;
    getProfile().then((response) => {
      if (!active) return;
      setProfile(response.data);
      localStorage.setItem('page_permissions', JSON.stringify(response.data.page_permissions || []));
    }).catch(() => active && setProfile(null)).finally(() => active && setLoaded(true));
    return () => { active = false; };
  }, [invalidToken, token]);

  if (invalidToken) {
    ['access', 'refresh', 'role', 'username', 'page_permissions'].forEach((key) => localStorage.removeItem(key));
    return <Navigate to="/login" replace />;
  }
  if (!loaded) return <div className="p-4 text-muted">Checking account access...</div>;
  if (!profile) return <Navigate to="/login" replace state={{ from: location }} />;

  const permission = routePermissions.find(([path]) => location.pathname === path || location.pathname.startsWith(`${path}/`))?.[1];
  const adminOnly = ['collectors', 'collector-performance', 'audit', 'backups', 'settings'].includes(permission);
  if ((adminOnly && profile.role !== 'admin') || (profile.role === 'collector' && permission && !(profile.page_permissions || []).includes(permission))) {
    return <div className="container py-5"><h2>Page not authorized</h2><p className="text-muted">Your administrator has not granted access to this page.</p><Link className="btn btn-primary" to="/dashboard">Return to dashboard</Link></div>;
  }
  return <Outlet />;
}
