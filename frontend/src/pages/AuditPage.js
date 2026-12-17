import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { getAuditLogs, getProfile } from '../api';

export default function AuditPage() {
  const navigate = useNavigate();
  const [logs, setLogs] = useState([]);
  const [profile, setProfile] = useState({ role: 'admin' });

  const load = () => {
    getAuditLogs().then((res) => setLogs(res.data)).catch(() => setLogs([]));
  };

  useEffect(() => {
    getProfile().then((res) => {
      setProfile(res.data);
      if (res.data.role !== 'admin') {
        navigate('/dashboard');
      }
    }).catch(() => {});
    load();
  }, [navigate]);

  const formatDate = (value) => {
    if (!value) return '—';
    const d = new Date(value);
    return d.toLocaleString();
  };

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Audit Log</h2>
          <p className="text-muted mb-0">Track all critical platform activity, changes, and user actions for compliance and review.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <div className="card border-0 shadow-sm">
        <div className="card-body p-0">
          <div className="table-responsive">
            <table className="table table-hover align-middle mb-0">
              <thead className="table-light">
                <tr>
                  <th style={{ width: '180px' }}>Time</th>
                  <th style={{ width: '140px' }}>User</th>
                  <th style={{ width: '140px' }}>Action</th>
                  <th style={{ width: '140px' }}>Model</th>
                  <th style={{ width: '100px' }}>ID</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.length ? logs.map((log) => (
                  <tr key={log.id}>
                    <td>{formatDate(log.timestamp)}</td>
                    <td>{log.username || 'System'}</td>
                    <td><span className="badge bg-secondary">{log.action}</span></td>
                    <td>{log.model || '—'}</td>
                    <td>{log.model_id || '—'}</td>
                    <td>{log.details || 'No additional details'}</td>
                  </tr>
                )) : (
                  <tr>
                    <td colSpan="6" className="text-center py-4 text-muted">No audit activity recorded yet.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
