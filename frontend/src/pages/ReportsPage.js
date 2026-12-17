import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getDashboardSummary, getLoans } from '../api';

export default function ReportsPage() {
  const [summary, setSummary] = useState({
    customers: 0,
    active_loans: 0,
    due_installments: 0,
    total_outstanding: 0,
    total_paid: 0,
    today_collections: 0,
    assignment_pending: 0,
    assignment_collected: 0,
    assignment_skipped: 0,
  });
  const [loans, setLoans] = useState([]);

  useEffect(() => {
    getDashboardSummary().then((res) => setSummary(res.data)).catch(() => {});
    getLoans().then((res) => setLoans(res.data.slice(0, 6))).catch(() => setLoans([]));
  }, []);

  const money = (value) => `LKR ${Number(value || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Portfolio Reports</h2>
          <p className="text-muted mb-0">Commercial-grade performance and recovery insights for your lending business.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <div className="row g-3 mb-4">
        <div className="col-md-3">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted text-uppercase">Portfolio Value</small>
              <h3 className="mt-2">{money(summary.total_outstanding)}</h3>
            </div>
          </div>
        </div>
        <div className="col-md-3">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted text-uppercase">Cash Collected</small>
              <h3 className="mt-2">{money(summary.total_paid)}</h3>
            </div>
          </div>
        </div>
        <div className="col-md-3">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted text-uppercase">Today</small>
              <h3 className="mt-2">{money(summary.today_collections)}</h3>
            </div>
          </div>
        </div>
        <div className="col-md-3">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <small className="text-muted text-uppercase">Recovery Rate</small>
              <h3 className="mt-2">{summary.total_paid && summary.total_outstanding ? `${Math.min(100, Math.round((summary.total_paid / (summary.total_outstanding + summary.total_paid)) * 100))}%` : '0%'}</h3>
            </div>
          </div>
        </div>
      </div>

      <div className="row g-4">
        <div className="col-lg-7">
          <div className="card border-0 shadow-sm">
            <div className="card-body">
              <h5 className="mb-3">Recent Loan Portfolio</h5>
              <div className="table-responsive">
                <table className="table table-hover align-middle">
                  <thead>
                    <tr>
                      <th>Reference</th>
                      <th>Customer</th>
                      <th>Principal</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {loans.length ? loans.map((loan) => (
                      <tr key={loan.id}>
                        <td>{loan.reference_no}</td>
                        <td>{loan.customer}</td>
                        <td>{money(loan.principal_amount)}</td>
                        <td><span className="badge bg-success">{loan.status || 'active'}</span></td>
                      </tr>
                    )) : <tr><td colSpan="4" className="text-center">No recent loans found.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>

        <div className="col-lg-5">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <h5 className="mb-3">Field Collection Overview</h5>
              <ul className="list-group list-group-flush">
                <li className="list-group-item d-flex justify-content-between"><span>Pending</span><strong>{summary.assignment_pending}</strong></li>
                <li className="list-group-item d-flex justify-content-between"><span>Collected</span><strong>{summary.assignment_collected}</strong></li>
                <li className="list-group-item d-flex justify-content-between"><span>Skipped</span><strong>{summary.assignment_skipped}</strong></li>
                <li className="list-group-item d-flex justify-content-between"><span>Due Installments</span><strong>{summary.due_installments}</strong></li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
