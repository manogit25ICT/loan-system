import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { getProfile, getSystemSettings, saveSystemSettings } from '../api';

export default function DeveloperPage() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState({ username: '', role: '' });
  const [settings, setSettings] = useState({ company_name: 'LoanFlow Pro', primary_color: '#2563eb', accent_color: '#f59e0b', welcome_message: 'Professional loan operations platform' });
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    getProfile().then(res => {
      setProfile(res.data);
      if (res.data.role !== 'admin') {
        navigate('/dashboard');
      }
    }).catch(() => {});
    getSystemSettings().then(res => setSettings(res.data)).catch(() => {});
  }, [navigate]);

  const save = async (e) => {
    e.preventDefault();
    const res = await saveSystemSettings(settings);
    setSettings(res.data);
    setSaved(true);
    setTimeout(() => setSaved(false), 2200);
  };

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Developer Customization</h2>
          <p className="text-muted mb-0">Control the branding and visual style for the whole platform.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <div className="row g-4">
        <div className="col-lg-5">
          <div className="card border-0 shadow-sm">
            <div className="card-body p-4">
              <h5 className="mb-3">Current Access</h5>
              <div className="mb-3 p-3 rounded-3" style={{ background: '#f8fafc' }}>
                <div><strong>Username:</strong> {profile.username}</div>
                <div><strong>Role:</strong> {profile.role}</div>
              </div>
              <div className="small text-muted">This page is designed for developers or admins to customize the experience.</div>
            </div>
          </div>
        </div>
        <div className="col-lg-7">
          <div className="card border-0 shadow-sm">
            <div className="card-body p-4">
              <h5 className="mb-3">System Branding</h5>
              <form onSubmit={save}>
                <label className="form-label">Company Name</label>
                <input className="form-control mb-3" value={settings.company_name || ''} onChange={(e) => setSettings({ ...settings, company_name: e.target.value })} />
                <label className="form-label">Primary Color</label>
                <input type="color" className="form-control form-control-color mb-3" value={settings.primary_color || '#2563eb'} onChange={(e) => setSettings({ ...settings, primary_color: e.target.value })} />
                <label className="form-label">Accent Color</label>
                <input type="color" className="form-control form-control-color mb-3" value={settings.accent_color || '#f59e0b'} onChange={(e) => setSettings({ ...settings, accent_color: e.target.value })} />
                <label className="form-label">Welcome Message</label>
                <input className="form-control mb-3" value={settings.welcome_message || ''} onChange={(e) => setSettings({ ...settings, welcome_message: e.target.value })} />
                <button className="btn btn-primary">Save Customization</button>
                {saved && <span className="ms-2 text-success">Saved</span>}
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
