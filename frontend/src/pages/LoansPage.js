import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { approveLoan, createLoan, getCustomers, getLoans, getProfile, removeLoans, resetAllLoans } from '../api';

const formatDate = (date) => date
  ? new Date(`${date}T00:00:00`).toLocaleDateString()
  : 'No outstanding collections';

export default function LoansPage() {
  const [loans, setLoans] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('loan_cache')) || [];
    } catch {
      return [];
    }
  });
  const [customers, setCustomers] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('customer_cache')) || [];
    } catch {
      return [];
    }
  });
  const [form, setForm] = useState({ reference_no: '', customer: '', principal_amount: '', interest_rate_percent: '', total_installments: '6', start_date: '', frequency: 'monthly' });
  const [searchRef, setSearchRef] = useState('');
  const [selectedLoan, setSelectedLoan] = useState(null);
  const [profile, setProfile] = useState({ role: '' });
  const [approvalError, setApprovalError] = useState('');
  const [selectedLoanIds, setSelectedLoanIds] = useState([]);
  const [removalMessage, setRemovalMessage] = useState('');
  const [removalError, setRemovalError] = useState('');

  const load = () => {
    getLoans()
      .then(res => {
        setLoans(res.data);
        localStorage.setItem('loan_cache', JSON.stringify(res.data));
      })
      .catch((e) => {
        console.error('Loan load failed', e);
      });

    getCustomers()
      .then(res => {
        setCustomers(res.data);
        localStorage.setItem('customer_cache', JSON.stringify(res.data));
      })
      .catch((e) => {
        console.error('Customer load failed', e);
      });
  };

  useEffect(() => { load(); }, []);
  useEffect(() => { getProfile().then((res) => setProfile(res.data)).catch(() => {}); }, []);

  const save = (e) => {
    e.preventDefault();
    const payload = { ...form };
    if (!payload.reference_no?.trim()) {
      delete payload.reference_no;
    }

    createLoan(payload).then(() => {
      setForm({ reference_no: '', customer: '', principal_amount: '', interest_rate_percent: '', total_installments: '6', start_date: '', frequency: 'monthly' });
      setSearchRef('');
      setSelectedLoan(null);
      load();
    });
  };

  const searchLoan = () => {
    const loan = loans.find(item => item.reference_no?.toLowerCase() === searchRef.trim().toLowerCase());
    setSelectedLoan(loan || null);
  };

  const approve = (loanId) => {
    approveLoan(loanId).then(() => {
      setApprovalError('');
      load();
    }).catch(() => setApprovalError('Loan approval failed. Refresh and try again.'));
  };

  const toggleLoan = (loanId) => {
    setSelectedLoanIds((current) => current.includes(loanId)
      ? current.filter((id) => id !== loanId)
      : [...current, loanId]);
  };

  const removeSelected = async () => {
    if (!selectedLoanIds.length) return;
    if (!window.confirm(`Permanently remove ${selectedLoanIds.length} selected loan(s), including payments and installment history? Customer and staff records will remain.`)) return;
    setRemovalError('');
    setRemovalMessage('');
    try {
      const response = await removeLoans(selectedLoanIds);
      setSelectedLoanIds([]);
      if (selectedLoanIds.includes(selectedLoan?.id)) setSelectedLoan(null);
      setRemovalMessage(`Removed ${response.data.deleted_loans} loan(s), ${response.data.deleted_payments} payment(s), and ${response.data.deleted_installments} installment(s).`);
      load();
    } catch (requestError) {
      setRemovalError(requestError.response?.data?.detail || 'Could not remove the selected loans.');
    }
  };

  const resetLoans = async () => {
    if (!loans.length) return;
    if (!window.confirm(`RESET ALL ${loans.length} LOANS? This permanently removes all loan, payment, installment, assignment, and follow-up history. Customers, staff, and settings remain.`)) return;
    setRemovalError('');
    setRemovalMessage('');
    try {
      const response = await resetAllLoans();
      setSelectedLoanIds([]);
      setSelectedLoan(null);
      setRemovalMessage(`All loans removed: ${response.data.deleted_loans} loans and ${response.data.deleted_payments} payments. Customer and staff records remain.`);
      load();
    } catch (requestError) {
      setRemovalError(requestError.response?.data?.detail || 'Could not reset loans.');
    }
  };

  const allLoansSelected = loans.length > 0 && selectedLoanIds.length === loans.length;

  const loanStatusBadge = (status) => {
    const color = status === 'active' ? 'bg-success' : status === 'pending_approval' ? 'bg-warning text-dark' : status === 'closed' ? 'bg-secondary' : 'bg-info';
    return <span className={`badge ${color} text-white`}>{status}</span>;
  };

  const recentLoans = useMemo(() => loans.slice(0, 6), [loans]);

  const loanPreview = useMemo(() => {
    const principal = Number(form.principal_amount || 0);
    const rate = Number(form.interest_rate_percent || 0);
    const count = Number(form.total_installments || 0);
    const totalInterest = principal * (rate / 100);
    const totalCollected = principal + totalInterest;
    const perInstallment = count > 0 ? totalCollected / count : 0;
    return { totalInterest, totalCollected, perInstallment };
  }, [form.principal_amount, form.interest_rate_percent, form.total_installments]);

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Pay Weekly Loans</h2>
          <p className="text-muted mb-0">Search by reference, review loan details, and collect payments quickly.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Dashboard</Link>
      </div>

      {profile.role === 'admin' && loans.some((loan) => loan.status === 'pending_approval') && (
        <div className="alert alert-warning d-flex flex-wrap justify-content-between align-items-center gap-2">
          <div><strong>Loans awaiting approval</strong><div className="small">Review and approve before these loans enter collection.</div></div>
          <span className="badge text-bg-warning">{loans.filter((loan) => loan.status === 'pending_approval').length} pending</span>
        </div>
      )}
      {approvalError && <div className="alert alert-danger">{approvalError}</div>}
      {removalError && <div className="alert alert-danger">{removalError}</div>}
      {removalMessage && <div className="alert alert-success">{removalMessage}</div>}

      <div className="row g-4">
        <div className="col-xl-3 col-lg-4">
          <div className="card shadow-sm border-0 h-100" style={{ background: '#f8fafc' }}>
            <div className="card-body p-4">
              <h5 className="mb-3">Action Panel</h5>
              <div className="d-grid gap-2 mb-4">
                <button className="btn btn-primary">Add Loan</button>
                <button className="btn btn-success">Pay Daily</button>
                <button className="btn btn-info text-white">Pay Monthly</button>
                <button className="btn btn-outline-secondary">Loan History</button>
              </div>

              <h6 className="mb-3">Search Loan</h6>
              <div className="input-group mb-3">
                <input type="text" className="form-control" placeholder="W1643" value={searchRef} onChange={(e) => setSearchRef(e.target.value)} />
                <button type="button" className="btn btn-primary" onClick={searchLoan}>Search</button>
              </div>
              <button type="button" className="btn btn-outline-dark w-100 mb-4" onClick={() => { setSearchRef(''); setSelectedLoan(null); }}>Clear</button>

              <h6 className="mb-3">Recent Loans</h6>
              <ul className="list-group list-group-flush">
                {recentLoans.length ? recentLoans.map((loan) => (
                  <li key={loan.id} className="list-group-item d-flex justify-content-between align-items-center" style={{ cursor: 'pointer' }} onClick={() => setSelectedLoan(loan)}>
                    <span>{loan.reference_no}</span>
                    <span className="badge bg-light text-dark">{loan.customer}</span>
                  </li>
                )) : <li className="list-group-item">No recent loans</li>}
              </ul>
            </div>
          </div>
        </div>

        <div className="col-xl-9 col-lg-8">
          <div className="row g-4">
            <div className="col-lg-6">
              <div className="card shadow-sm border-0 h-100">
                <div className="card-body">
                  <h5 className="mb-3">New Loan</h5>
                  <form onSubmit={save}>
                    <div className="mb-3">
                      <label className="form-label">Customer</label>
                      <select className="form-select" value={form.customer} onChange={(e) => setForm({ ...form, customer: e.target.value })} required>
                        <option value="">Select customer</option>
                        {customers.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                      </select>
                    </div>
                    <div className="mb-3"><label className="form-label">Principal Amount (LKR)</label><input className="form-control" value={form.principal_amount} onChange={(e) => setForm({ ...form, principal_amount: e.target.value })} required /></div>
                    <div className="mb-3"><label className="form-label">Interest Rate (%)</label><input className="form-control" value={form.interest_rate_percent} onChange={(e) => setForm({ ...form, interest_rate_percent: e.target.value })} required /></div>
                    <div className="mb-3"><label className="form-label">Installments</label><input className="form-control" value={form.total_installments} onChange={(e) => setForm({ ...form, total_installments: e.target.value })} required /></div>
                    <div className="mb-3"><label className="form-label">Start Date</label><input type="date" className="form-control" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} required /></div>
                    <div className="mb-3"><label className="form-label">Frequency</label><select className="form-select" value={form.frequency} onChange={(e) => setForm({ ...form, frequency: e.target.value })}><option value="monthly">Monthly</option><option value="weekly">Weekly</option><option value="daily">Daily</option></select></div>
                    <div className="alert alert-secondary py-2 mb-3">
                      <div className="d-flex justify-content-between"><span>Total interest</span><strong>LKR {loanPreview.totalInterest.toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong></div>
                      <div className="d-flex justify-content-between"><span>Total to collect</span><strong>LKR {loanPreview.totalCollected.toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong></div>
                      <div className="d-flex justify-content-between"><span>Per installment</span><strong>LKR {loanPreview.perInstallment.toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong></div>
                    </div>
                    <button className="btn btn-primary w-100">Create Loan</button>
                  </form>
                </div>
              </div>
            </div>

            <div className="col-lg-6">
              <div className="card shadow-sm border-0 h-100" style={{ background: '#f7f9ff' }}>
                <div className="card-body">
                  <h5 className="mb-3">Loan Details</h5>
                  {selectedLoan ? (
                    <>
                      <div className="d-flex justify-content-between align-items-start mb-3">
                        <div>
                          <div className="text-muted">Reference No</div>
                          <div className="fw-semibold">{selectedLoan.reference_no}</div>
                        </div>
                        {loanStatusBadge(selectedLoan.status)}
                      </div>
                      <div className="row g-2 mb-3">
                        <div className="col-6"><small className="text-muted">Customer</small><div>{selectedLoan.customer}</div></div>
                        <div className="col-6"><small className="text-muted">Frequency</small><div>{selectedLoan.frequency}</div></div>
                        <div className="col-6"><small className="text-muted">Principal</small><div>LKR {Number(selectedLoan.principal_amount || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div></div>
                        <div className="col-6"><small className="text-muted">Interest</small><div>{selectedLoan.interest_rate_percent}%</div></div>
                        <div className="col-6"><small className="text-muted">Installments</small><div>{selectedLoan.total_installments}</div></div>
                        <div className="col-6"><small className="text-muted">Start Date</small><div>{selectedLoan.start_date}</div></div>
                        <div className="col-6"><small className="text-muted">Next collection</small><div>{formatDate(selectedLoan.next_collection_date)}</div></div>
                        <div className="col-6"><small className="text-muted">Amount to collect</small><div>{selectedLoan.next_collection_amount != null ? `LKR ${Number(selectedLoan.next_collection_amount).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : '—'}</div></div>
                      </div>
                      <div className="d-grid gap-2">
                        <button className="btn btn-success">Record Payment</button>
                        <button className="btn btn-outline-primary">View Schedule</button>
                      </div>
                    </>
                  ) : (
                    <div className="border rounded-3 p-4 bg-white">
                      <h6 className="mb-3">No loan selected</h6>
                      <p className="text-muted mb-0">Search a reference or select a recent loan to show the loan detail card here.</p>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>

          <div className="card shadow-sm border-0 mt-4">
            <div className="card-body">
              <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
                <div><h5 className="mb-1">Loan Overview</h5><small className="text-muted">{loans.length} loans · {selectedLoanIds.length} selected</small></div>
                {profile.role === 'admin' && <div className="d-flex flex-wrap gap-2"><button type="button" className="btn btn-outline-danger" onClick={removeSelected} disabled={!selectedLoanIds.length}>Remove selected</button><button type="button" className="btn btn-danger" onClick={resetLoans} disabled={!loans.length}>Reset all loans</button></div>}
              </div>
              <div className="table-responsive">
                <table className="table table-hover align-middle">
                  <thead><tr>{profile.role === 'admin' && <th><input type="checkbox" aria-label="Select all loans" checked={allLoansSelected} onChange={(event) => setSelectedLoanIds(event.target.checked ? loans.map((loan) => loan.id) : [])} /></th>}<th>Ref</th><th>Customer</th><th>Principal</th><th>Next collection</th><th>Status</th><th></th></tr></thead>
                  <tbody>
                    {loans.map((loan) => (
                      <tr key={loan.id} style={{ cursor: 'pointer' }} onClick={() => setSelectedLoan(loan)}>
                        {profile.role === 'admin' && <td><input type="checkbox" aria-label={`Select loan ${loan.reference_no}`} checked={selectedLoanIds.includes(loan.id)} onClick={(event) => event.stopPropagation()} onChange={() => toggleLoan(loan.id)} /></td>}
                        <td>{loan.reference_no}</td>
                        <td>{loan.customer}</td>
                        <td>LKR {Number(loan.principal_amount || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                        <td>{formatDate(loan.next_collection_date)}</td>
                        <td>{loanStatusBadge(loan.status)}</td>
                        <td>{profile.role === 'admin' && loan.status === 'pending_approval' && <button className="btn btn-sm btn-success" onClick={(event) => { event.stopPropagation(); approve(loan.id); }}>Approve</button>}</td>
                      </tr>
                    ))}
                    {!loans.length && <tr><td colSpan={profile.role === 'admin' ? 7 : 6} className="text-center">No loans found.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
