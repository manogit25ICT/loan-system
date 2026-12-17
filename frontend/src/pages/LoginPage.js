import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getProfile, getSystemSettings, getToken } from '../api';

export default function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [settings, setSettings] = useState({ company_name: 'LoanFlow Pro', welcome_message: 'Professional loan operations platform' });
  const navigate = useNavigate();

  useEffect(() => {
    getSystemSettings().then(res => setSettings(res.data)).catch(() => {});
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    try {
      const res = await getToken(username, password);
      localStorage.setItem('access', res.data.access);
      localStorage.setItem('refresh', res.data.refresh);
      const profileRes = await getProfile();
      localStorage.setItem('role', profileRes.data.role || 'user');
      localStorage.setItem('username', profileRes.data.username || username);
      localStorage.setItem('page_permissions', JSON.stringify(profileRes.data.page_permissions || []));
      navigate('/dashboard');
    } catch {
      setError('Login failed. Check username/password.');
    }
  };

  return (
    <div className="login-shell min-vh-100 d-flex align-items-center justify-content-center position-relative px-3">
      <div className="card shadow-lg border-0" style={{ width: '420px', borderTop: `4px solid ${settings.primary_color || '#2563eb'}` }}>
        <div className="card-body p-4">
          <h2 className="mb-2" style={{ color: settings.primary_color || '#2563eb' }}>{settings.company_name || 'LoanFlow Pro'}</h2>
          <p className="text-muted">{settings.welcome_message || 'Professional loan operations platform'}</p>
          {error && <div className="alert alert-danger">{error}</div>}
          <form onSubmit={submit}>
            <label className="form-label">Username</label>
            <input className="form-control mb-3" value={username} onChange={(e) => setUsername(e.target.value)} />
            <label className="form-label">Password</label>
            <input type="password" className="form-control mb-3" value={password} onChange={(e) => setPassword(e.target.value)} />
            <button className="btn btn-primary w-100" style={{ backgroundColor: settings.primary_color || '#2563eb', borderColor: settings.primary_color || '#2563eb' }}>Sign In</button>
          </form>

        </div>
      </div>
    </div>
  );
}