import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getLoans } from '../api';

export default function MonthlyLoansPage() {
  const [loans, setLoans] = useState([]);

  useEffect(() => {
    getLoans().then((res) => {
      const filtered = (res.data || []).filter((loan) => String(loan.frequency || '').toLowerCase() === 'monthly');
      setLoans(filtered);
    }).catch(() => setLoans([]));
  }, []);

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Monthly Loans</h2>
          <p className="text-muted mb-0">Manage loans with monthly repayment terms.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <div className="card shadow-sm border-0">
        <div className="card-body">
          <div className="d-flex justify-content-between align-items-center mb-3">
            <h5 className="mb-0">Monthly Loan List</h5>
            <span className="badge bg-primary rounded-pill">{loans.length} records</span>
          </div>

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
                    <td>{loan.customer_name || loan.customer || '—'}</td>
                    <td>LKR {Number(loan.principal_amount || 0).toLocaleString('en-LK')}</td>
                    <td><span className="badge bg-success">{loan.status || 'active'}</span></td>
                  </tr>
                )) : (
                  <tr>
                    <td colSpan="4" className="text-center text-muted py-4">No monthly loans found.</td>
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
