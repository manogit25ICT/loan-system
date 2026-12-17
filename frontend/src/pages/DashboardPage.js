import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getDailyCollections, getDashboardSummary, getProfile } from '../api';

const money = (value) => `LKR ${Number(value || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [profile, setProfile] = useState({ role: '' });
  const [dailyCollections, setDailyCollections] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    getDashboardSummary()
      .then(res => setSummary(res.data))
      .catch((e) => setError(e.response?.data?.detail || 'Unable to load dashboard summary.'));
    getProfile().then(res => setProfile(res.data)).catch(() => {});
    getDailyCollections().then(res => setDailyCollections(res.data.results || [])).catch(() => setDailyCollections([]));
  }, []);

  const dailyAmount = dailyCollections.reduce((total, item) => total + Number(item.amount_due || 0), 0);

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div>
          <h2 className="mb-1">Good day, {profile.username || 'team'}</h2>
          <p className="text-muted mb-0">{new Date().toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })} · Operations overview</p>
        </div>
        <Link to="/assignments" className="btn btn-primary">Open daily collections</Link>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {!summary ? <div className="alert alert-info">Loading dashboard...</div> : (
        <>
          <section className="dashboard-overview mb-4">
            <div className="row g-3">
              <div className="col-xl-4">
                <div className="dashboard-group dashboard-group-blue h-100">
                  <div className="dashboard-group-head"><span>01</span><div><h5>Portfolio summary</h5><p>Customers and loan position</p></div></div>
                  <div className="dashboard-metrics">
                    <div><small>Registered customers</small><strong>{summary.customers}</strong></div>
                    <div><small>Active loans</small><strong>{summary.active_loans}</strong></div>
                    <div><small>Loan amount issued</small><strong>{money(summary.total_loan_amount_issued)}</strong></div>
                    <div><small>Principal outstanding</small><strong>{money(summary.total_principal_outstanding)}</strong></div>
                  </div>
                </div>
              </div>
              <div className="col-xl-4">
                <div className="dashboard-group dashboard-group-green h-100">
                  <div className="dashboard-group-head"><span>02</span><div><h5>Collection summary</h5><p>Today’s expected and actual work</p></div></div>
                  <div className="dashboard-metrics">
                    <div><small>Expected today</small><strong>{money(summary.today_expected_collections)}</strong></div>
                    <div><small>Collected today</small><strong>{money(summary.today_actual_collections)}</strong></div>
                    <div><small>Overdue installments</small><strong>{summary.total_overdue_installments}</strong></div>
                    <div><small>Today's due visits</small><strong>{dailyCollections.length}</strong></div>
                  </div>
                </div>
              </div>
              <div className="col-xl-4">
                <div className="dashboard-group dashboard-group-warm h-100">
                  <div className="dashboard-group-head"><span>03</span><div><h5>Financial position</h5><p>Income, costs and approvals</p></div></div>
                  <div className="dashboard-metrics">
                    <div><small>Interest earned</small><strong>{money(summary.total_interest_earned)}</strong></div>
                    <div><small>Interest collected</small><strong>{money(summary.total_interest_collected)}</strong></div>
                    <div><small>Company expenses</small><strong>{money(summary.total_company_expenses)}</strong></div>
                    <div><small>Awaiting approval</small><strong>{summary.pending_approval_loans || 0}</strong></div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <div className="row g-3">
            <div className="col-lg-4"><div className="card h-100"><div className="card-body"><h5>Operations</h5><div className="d-grid gap-2 mt-3"><Link to="/assignments" className="btn btn-primary">Daily collections</Link><Link to="/payments" className="btn btn-outline-primary">Record payment</Link><Link to="/reports" className="btn btn-outline-secondary">Portfolio reports</Link><Link to="/cash-in-hand" className="btn btn-outline-secondary">Cash reconciliation</Link></div></div></div></div>
            <div className="col-lg-8"><div className="card h-100"><div className="card-body"><div className="d-flex justify-content-between align-items-start gap-3"><div><h5>Today's field work</h5><p className="text-muted">Scheduled and overdue installments assigned to your route.</p></div><Link to="/assignments" className="btn btn-sm btn-outline-primary">View list</Link></div><div className="d-flex flex-wrap gap-4 mt-4"><div><small className="text-muted d-block">Customers to visit</small><strong className="fs-4">{dailyCollections.length}</strong></div><div><small className="text-muted d-block">Expected collection</small><strong className="fs-4">{money(dailyAmount)}</strong></div><div><small className="text-muted d-block">Route date</small><strong className="fs-5">{new Date().toLocaleDateString()}</strong></div></div></div></div></div>
          </div>
        </>
      )}
    </div>
  );
}