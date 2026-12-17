import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getDashboardSummary } from '../api';

export default function CashInHandPage() {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    getDashboardSummary().then(res => setSummary(res.data)).catch(() => setError('Unable to load cash summary.'));
  }, []);

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Cash In Hand</h2>
          <p className="text-muted mb-0">Track the current cash position and collection totals.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>
      {error && <div className="alert alert-danger">{error}</div>}
      <div className="row g-3">
        <div className="col-lg-4">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#eff6ff' }}>
            <h6 className="text-muted">Available Cash</h6>
            <h3>LKR {summary ? Number(summary.total_paid).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '0.00'}</h3>
            <p className="mb-0 text-secondary">Total paid into the system across all collections.</p>
          </div>
        </div>
        <div className="col-lg-4">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#ecfdf5' }}>
            <h6 className="text-muted">Pending Collections</h6>
            <h3>{summary ? summary.due_installments : '0'} Items</h3>
            <p className="mb-0 text-secondary">Installments still due or overdue that require action.</p>
          </div>
        </div>
        <div className="col-lg-4">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#fff7ed' }}>
            <h6 className="text-muted">Today’s Collected</h6>
            <h3>LKR {summary ? Number(summary.today_collections).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '0.00'}</h3>
            <p className="mb-0 text-secondary">Total amount recorded today from collectors and payments.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
