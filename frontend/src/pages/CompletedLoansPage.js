import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { getCompletedLoans } from '../api';

const money = (value) => `LKR ${Number(value || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function CompletedLoansPage() {
  const [loans, setLoans] = useState([]);
  const [search, setSearch] = useState('');
  const [selectedLoanId, setSelectedLoanId] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    getCompletedLoans().then((response) => setLoans(response.data.results || []))
      .catch(() => setError('Unable to load completed loans.'));
  }, []);

  const filteredLoans = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return loans;
    return loans.filter((loan) => [loan.customer_id, loan.customer_name, loan.customer_phone, loan.reference_no]
      .some((value) => String(value || '').toLowerCase().includes(query)));
  }, [loans, search]);

  const totalPaid = filteredLoans.reduce((sum, loan) => sum + Number(loan.total_paid || 0), 0);

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div><h2 className="mb-1">Completed loans</h2><p className="text-muted mb-0">Customers whose installments are fully paid, with receipt history.</p></div>
        <Link to="/payments" className="btn btn-outline-primary">Open payments</Link>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="row g-3 mb-4">
        <div className="col-sm-6 col-xl-3"><div className="card stat-tile stat-green h-100"><div className="card-body"><small className="text-muted">Completed loans</small><h3 className="mt-2 mb-0">{filteredLoans.length}</h3></div></div></div>
        <div className="col-sm-6 col-xl-3"><div className="card stat-tile stat-teal h-100"><div className="card-body"><small className="text-muted">Total paid on these loans</small><h3 className="mt-2 mb-0">{money(totalPaid)}</h3></div></div></div>
      </div>

      <section className="card"><div className="card-body">
        <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
          <div><h5 className="mb-1">Fully repaid customers</h5><p className="small text-muted mb-0">Select a loan row to view its payment receipts.</p></div>
          <input className="form-control completed-loans-search" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search customer, ID, phone or loan" aria-label="Search completed loans" />
        </div>
        <div className="table-responsive"><table className="table table-hover align-middle mb-0"><thead><tr><th>Customer ID</th><th>Customer</th><th>Loan</th><th>Frequency</th><th>Completed</th><th>Installments</th><th>Principal</th><th>Total paid</th><th>Receipts</th></tr></thead><tbody>
          {filteredLoans.length ? filteredLoans.map((loan) => <React.Fragment key={loan.loan_id}>
            <tr onClick={() => setSelectedLoanId(selectedLoanId === loan.loan_id ? null : loan.loan_id)} aria-expanded={selectedLoanId === loan.loan_id} style={{ cursor: 'pointer' }}>
              <td className="text-nowrap">{loan.customer_id}</td><td><strong>{loan.customer_name}</strong><small className="d-block text-muted">{loan.customer_phone || 'No phone'}</small></td><td>{loan.reference_no}</td><td className="text-capitalize">{loan.frequency}</td><td className="text-nowrap">{loan.completed_date ? new Date(loan.completed_date).toLocaleDateString() : '—'}</td><td>{loan.installment_count}</td><td>{money(loan.principal_amount)}</td><td className="fw-semibold">{money(loan.total_paid)}</td><td>{loan.receipt_count}</td>
            </tr>
            {selectedLoanId === loan.loan_id && <tr><td colSpan="9"><div className="completed-payment-detail"><h6 className="mb-3">Payment history · {loan.reference_no}</h6><div className="table-responsive"><table className="table table-sm mb-0"><thead><tr><th>Date</th><th>Receipt</th><th>Installment</th><th>Collector</th><th>Principal</th><th>Interest</th><th>Other</th><th>Total</th></tr></thead><tbody>
              {loan.payments.map((payment) => <tr key={payment.id}><td>{new Date(payment.payment_date).toLocaleDateString()}</td><td>{payment.receipt_no || '—'}</td><td>{payment.installment_number ? `#${payment.installment_number}` : '—'}</td><td>{payment.collector}</td><td>{money(payment.principal)}</td><td>{money(payment.interest)}</td><td>{money(payment.other)}</td><td className="fw-semibold">{money(payment.total)}</td></tr>)}
            </tbody></table></div></div></td></tr>}
          </React.Fragment>) : <tr><td colSpan="9" className="text-center text-muted py-5">{search ? 'No completed loans match this search.' : 'No fully paid loans yet.'}</td></tr>}
        </tbody></table></div>
      </div></section>
    </div>
  );
}