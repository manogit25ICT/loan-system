import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { createCollector, getCollectors, getProfile } from '../api';

export default function CollectorManagePage() {
  const [collectors, setCollectors] = useState([]);
  const [profile, setProfile] = useState({ role: 'user' });
  const [form, setForm] = useState({ username: '', password: '', first_name: '', last_name: '', email: '', phone: '', role: 'collector', is_active: true });
  const [message, setMessage] = useState('');

  useEffect(() => {
    getProfile().then((res) => setProfile(res.data)).catch(() => {});
    loadCollectors();
  }, []);

  const loadCollectors = () => {
    getCollectors().then((res) => setCollectors(res.data)).catch(() => setCollectors([]));
  };

  const submit = async (e) => {
    e.preventDefault();
    try {
      await createCollector(form);
      setMessage('Collector created successfully.');
      setForm({ username: '', password: '', first_name: '', last_name: '', email: '', phone: '', role: 'collector', is_active: true });
      loadCollectors();
    } catch (err) {
      setMessage(err.response?.data?.detail || 'Unable to create collector.');
    }
  };

  if (profile.role !== 'admin') {
    return (
      <div className="alert alert-warning">
        Only admin users can manage collector accounts.
      </div>
    );
  }

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Collector Accounts</h2>
          <p className="text-muted mb-0">Create login accounts for collectors and manage their access roles.</p>
        </div>
        <Link to="/people" className="btn btn-outline-secondary">Back</Link>
      </div>

      {message && <div className="alert alert-info">{message}</div>}

      <div className="row g-4">
        <div className="col-lg-5">
          <div className="card shadow-sm border-0">
            <div className="card-body">
              <h5 className="mb-3">New Collector</h5>
              <form onSubmit={submit}>
                <div className="mb-3">
                  <label className="form-label">Username</label>
                  <input className="form-control" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required />
                </div>
                <div className="mb-3">
                  <label className="form-label">Password</label>
                  <input type="password" className="form-control" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={8} />
                </div>
                <div className="mb-3">
                  <label className="form-label">First Name</label>
                  <input className="form-control" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
                </div>
                <div className="mb-3">
                  <label className="form-label">Last Name</label>
                  <input className="form-control" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
                </div>
                <div className="mb-3">
                  <label className="form-label">Email</label>
                  <input type="email" className="form-control" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                </div>
                <div className="mb-3">
                  <label className="form-label">Phone</label>
                  <input className="form-control" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
                </div>
                <button type="submit" className="btn btn-primary w-100">Create Collector</button>
              </form>
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="card shadow-sm border-0">
            <div className="card-body">
              <h5 className="mb-3">Collector List</h5>
              <ul className="list-group list-group-flush">
                {collectors.length ? collectors.map((collector) => (
                  <li key={collector.id} className="list-group-item d-flex justify-content-between align-items-center">
                    <div>
                      <div className="fw-semibold">{collector.user.username}</div>
                      <small className="text-muted">{collector.role} · {collector.phone || 'No phone'}</small>
                    </div>
                    <span className="badge bg-success">Active</span>
                  </li>
                )) : <li className="list-group-item">No collectors found.</li>}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
