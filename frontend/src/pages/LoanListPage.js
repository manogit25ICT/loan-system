import React from 'react';
import { Link } from 'react-router-dom';

export default function LoanListPage() {
  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Loan Lists</h2>
          <p className="text-muted mb-0">View daily, weekly, and monthly loan summaries.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>
      <div className="row g-3">
        <div className="col-lg-4">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#eef2ff' }}>
            <h6 className="text-muted">Daily Loans</h6>
            <p className="mb-0">View loans with daily repayment schedules.</p>
            <button className="btn btn-sm btn-primary mt-3">Open Daily</button>
          </div>
        </div>
        <div className="col-lg-4">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#eff6ff' }}>
            <h6 className="text-muted">Weekly Loans</h6>
            <p className="mb-0">View loans with weekly repayment schedules.</p>
            <button className="btn btn-sm btn-primary mt-3">Open Weekly</button>
          </div>
        </div>
        <div className="col-lg-4">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#fef3c7' }}>
            <h6 className="text-muted">Monthly Loans</h6>
            <p className="mb-0">View loans with monthly repayment schedules.</p>
            <button className="btn btn-sm btn-primary mt-3">Open Monthly</button>
          </div>
        </div>
      </div>
    </div>
  );
}
