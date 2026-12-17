import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { createPayment, getCollectors, getCustomers, getLoans, getPayments, getProfile, updatePayment } from '../api';

export default function PaymentsPage() {
  const [loans, setLoans] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [collectors, setCollectors] = useState([]);
  const [paymentRecords, setPaymentRecords] = useState([]);
  const [profile, setProfile] = useState({ role: 'admin' });
  const [form, setForm] = useState({ loan: '', customer: '', collector: '', installment: '', amount_principal: '', amount_interest: '', amount_other: '0.00', notes: '' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [receipt, setReceipt] = useState(null);
  const [editingPaymentId, setEditingPaymentId] = useState(null);
  const [paymentSearch, setPaymentSearch] = useState('');
  const [shouldAutoPrint, setShouldAutoPrint] = useState(false);
  const navigate = useNavigate();

  const customerLoans = form.customer
    ? loans.filter((loan) => String(loan.customer) === String(form.customer))
    : [];

  useEffect(() => {
    if (!receipt || !shouldAutoPrint) return undefined;
    const timer = window.setTimeout(() => {
      setShouldAutoPrint(false);
      window.print();
    }, 700);
    return () => window.clearTimeout(timer);
  }, [receipt, shouldAutoPrint]);

  const selectInstallment = (loan, installmentId) => {
    const installment = loan?.installments?.find((item) => String(item.id) === String(installmentId));
    setForm((current) => ({
      ...current,
      installment: installmentId,
      amount_principal: installment ? String(Number(installment.principal_due) - Number(installment.paid_principal)) : '',
      amount_interest: installment ? String(Number(installment.interest_due) - Number(installment.paid_interest)) : '',
    }));
  };

  useEffect(() => {
    getProfile().then((profileResponse) => Promise.all([
      getLoans(),
      profileResponse.data.role === 'collector' ? Promise.resolve({ data: [] }) : getCollectors(),
      getCustomers(),
      getPayments(),
    ]).then(([loanResponse, collectorResponse, customerResponse, paymentsResponse]) => {
      const loanList = loanResponse.data;
      setLoans(loanList);
      setProfile(profileResponse.data);
      setCollectors(collectorResponse.data);
      setCustomers(customerResponse.data);
      setPaymentRecords(paymentsResponse.data);

      const params = new URLSearchParams(window.location.search);
      const requestedLoan = loanList.find((loan) => String(loan.id) === params.get('loan'));
      const requestedInstallment = params.get('installment');
      if (requestedLoan) {
        setForm((current) => ({
          ...current,
          loan: String(requestedLoan.id),
          customer: String(requestedLoan.customer),
          collector: profileResponse.data.employee_id ? String(profileResponse.data.employee_id) : '',
        }));
        if (requestedInstallment) selectInstallment(requestedLoan, requestedInstallment);
      }
    })).catch(() => setError('Could not load payment details.'));
  }, []);

  const totalPayment = Number(form.amount_principal || 0) + Number(form.amount_interest || 0) + Number(form.amount_other || 0);

  const save = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    setSuccessMessage('');
    setIsSaving(true);
    const payment = { ...form };
    if (!payment.collector) delete payment.collector;
    const isCorrection = Boolean(editingPaymentId);
    let response;
    try {
      response = isCorrection
        ? await updatePayment(editingPaymentId, payment)
        : await createPayment(payment);
    } catch (requestError) {
      const data = requestError.response?.data;
      const validationMessages = data && typeof data === 'object'
        ? Object.entries(data).map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`).join('; ')
        : '';
      setError(requestError.response
        ? validationMessages || 'The server rejected the payment. Review the entered values and try again.'
        : 'Payment confirmation was interrupted. Check the payment list before retrying to avoid recording it twice.');
      setIsSaving(false);
      return;
    }

    const paymentData = response.data;
    if (!paymentData?.id) {
      setNotice('Payment was accepted, but no receipt record was returned. Check payment history before retrying.');
      setIsSaving(false);
      return;
    }

    let updatedLoans = loans;
    let balanceRefreshFailed = false;
    try {
      const loanResponse = await getLoans();
      updatedLoans = loanResponse.data;
      setLoans(updatedLoans);
    } catch {
      balanceRefreshFailed = true;
      setNotice('Payment was saved, but installment balances could not refresh. Reload before recording another payment.');
    }

    const updatedLoan = updatedLoans.find((loan) => String(loan.id) === String(paymentData.loan)) || selectedLoan;
    const updatedInstallment = updatedLoan?.installments?.find((item) => String(item.id) === String(paymentData.installment));
    const completedCount = updatedLoan?.installments?.filter((item) => item.status === 'paid').length;
    const remainingCount = updatedLoan?.installments?.filter((item) => ['due', 'overdue', 'partial'].includes(item.status)).length;
    const collector = collectors.find((item) => String(item.id) === String(paymentData.collector));
    setReceipt({
      ...paymentData,
      is_correction: isCorrection,
      customer_name: customers.find((item) => String(item.id) === String(paymentData.customer))?.name || updatedLoan?.customer_name || 'Customer',
      loan_reference: updatedLoan?.reference_no || 'Loan',
      installment_number: updatedInstallment?.installment_number || paymentData.installment,
      installment_status: updatedInstallment?.status,
      installment_balance: updatedInstallment?.total_due,
      completed_installments: completedCount,
      remaining_installments: remainingCount,
      total_installments: updatedLoan?.installments?.length,
      collector_name: profile.role === 'collector' ? profile.username : collector?.user?.username || 'Unassigned',
    });
      setSuccessMessage(updatedInstallment?.status === 'paid'
        ? `Payment ${isCorrection ? 'correction saved' : 'successful'}. Installment #${updatedInstallment.installment_number} is complete. ${completedCount} of ${updatedLoan.installments.length} installments paid; ${remainingCount} remain.`
      : balanceRefreshFailed
          ? `Payment ${isCorrection ? 'correction saved' : 'successful'}. Your receipt is ready; reload to refresh the installment balance.`
          : `Payment ${isCorrection ? 'correction saved' : 'successful'}. Your receipt is ready to print.`);
      setEditingPaymentId(null);
      getPayments().then((paymentsResponse) => setPaymentRecords(paymentsResponse.data)).catch(() => {});
    setShouldAutoPrint(true);
    setIsSaving(false);
  };

  const beginCorrection = (payment) => {
    setEditingPaymentId(payment.id);
    setReceipt(null);
    setShouldAutoPrint(false);
    setError('');
    setNotice('');
    setSuccessMessage('');
    setForm({
      loan: String(payment.loan),
      customer: String(payment.customer),
      collector: payment.collector ? String(payment.collector) : '',
      installment: payment.installment ? String(payment.installment) : '',
      amount_principal: String(payment.amount_principal),
      amount_interest: String(payment.amount_interest),
      amount_other: String(payment.amount_other),
      notes: payment.notes || '',
    });
  };

  const cancelCorrection = () => {
    setEditingPaymentId(null);
    setForm({ loan: '', customer: '', collector: '', installment: '', amount_principal: '', amount_interest: '', amount_other: '0.00', notes: '' });
    setError('');
  };

  const matchingPayments = paymentRecords.filter((payment) => {
    const query = paymentSearch.trim().toLowerCase();
    if (!query) return true;
    const loan = loans.find((item) => String(item.id) === String(payment.loan));
    const customer = customers.find((item) => String(item.id) === String(payment.customer));
    return [payment.receipt_no, loan?.reference_no, customer?.name, payment.payment_date]
      .some((value) => String(value || '').toLowerCase().includes(query));
  });

  const selectedLoan = loans.find((loan) => String(loan.id) === String(form.loan));
  const selectedInstallment = selectedLoan?.installments?.find((item) => String(item.id) === String(form.installment));
  const editingPayment = paymentRecords.find((payment) => String(payment.id) === String(editingPaymentId));
  const principalBalance = selectedInstallment ? Math.max(0, Number(selectedInstallment.principal_due) - Number(selectedInstallment.paid_principal)) : undefined;
  const interestBalance = selectedInstallment ? Math.max(0, Number(selectedInstallment.interest_due) - Number(selectedInstallment.paid_interest)) : undefined;
  const principalLimit = principalBalance == null ? undefined : principalBalance + Number(editingPayment?.amount_principal || 0);
  const interestLimit = interestBalance == null ? undefined : interestBalance + Number(editingPayment?.amount_interest || 0);

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Payments</h2>
          <p className="text-muted mb-0">Record collections and update due balances.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>
      <div className="card shadow-sm border-0">
        <div className="card-body">
          {receipt && <>
            <style>{`@media print { body * { visibility: hidden !important; } .receipt-print, .receipt-print * { visibility: visible !important; } .receipt-print { position: absolute; inset: 0; width: 100%; padding: 24px; } .receipt-actions { display: none !important; } }`}</style>
            <div className="receipt-print border rounded p-4 mb-4">
              <div className="d-flex justify-content-between align-items-start border-bottom pb-3 mb-3">
                <div><h4 className="mb-1">{receipt.is_correction ? 'Corrected payment receipt' : 'Payment receipt'}</h4><div className="text-muted">{receipt.receipt_no}</div></div>
                <strong>LoanFlow Pro</strong>
              </div>
              {receipt.installment_status && <div className={`alert ${receipt.installment_status === 'paid' ? 'alert-success' : 'alert-info'}`}>
                {receipt.installment_status === 'paid'
                  ? `Installment #${receipt.installment_number} completed. ${receipt.completed_installments} of ${receipt.total_installments} installments paid; ${receipt.remaining_installments} remain.`
                  : `Payment recorded. Remaining on installment: LKR ${Number(receipt.installment_balance || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}. ${receipt.remaining_installments} installments remain.`}
              </div>}
              <div className="row g-3 mb-4">
                <div className="col-sm-6"><small className="text-muted d-block">Customer</small><strong>{receipt.customer_name}</strong></div>
                <div className="col-sm-6"><small className="text-muted d-block">Loan reference</small><strong>{receipt.loan_reference}</strong></div>
                <div className="col-sm-6"><small className="text-muted d-block">Installment</small><strong>{receipt.installment_number ? `#${receipt.installment_number}` : '—'}</strong></div>
                <div className="col-sm-6"><small className="text-muted d-block">Collected by</small><strong>{receipt.collector_name}</strong></div>
                <div className="col-sm-6"><small className="text-muted d-block">Payment date</small><strong>{new Date(receipt.payment_date).toLocaleString()}</strong></div>
              </div>
              <table className="table"><tbody>
                <tr><td>Principal</td><td className="text-end">LKR {Number(receipt.amount_principal).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td></tr>
                <tr><td>Interest</td><td className="text-end">LKR {Number(receipt.amount_interest).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td></tr>
                <tr><td>Other</td><td className="text-end">LKR {Number(receipt.amount_other).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td></tr>
                <tr className="fw-bold"><td>Total received</td><td className="text-end">LKR {(Number(receipt.amount_principal) + Number(receipt.amount_interest) + Number(receipt.amount_other)).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td></tr>
              </tbody></table>
              {receipt.notes && <p className="small mb-0">Notes: {receipt.notes}</p>}
              <div className="receipt-actions d-flex gap-2 mt-3"><button type="button" className="btn btn-primary" onClick={() => window.print()}>Print receipt</button><button type="button" className="btn btn-outline-secondary" onClick={() => { setReceipt(null); setError(''); setNotice(''); setSuccessMessage(''); setShouldAutoPrint(false); cancelCorrection(); }}>Record another</button></div>
            </div>
          </>}
          {error && <div className="alert alert-danger">{error}</div>}
          {successMessage && <div className="alert alert-success" role="status">{successMessage}</div>}
          {notice && <div className="alert alert-warning">{notice}</div>}
          {!receipt && <>
          {editingPaymentId && <div className="alert alert-info d-flex flex-wrap justify-content-between align-items-center gap-2"><span>Correcting receipt {paymentRecords.find((payment) => payment.id === editingPaymentId)?.receipt_no || `#${editingPaymentId}`}. Loan, customer, collector, installment, and receipt number stay unchanged.</span><button type="button" className="btn btn-sm btn-outline-secondary" onClick={cancelCorrection}>Cancel correction</button></div>}
          <form onSubmit={save}>
            <div className="row g-3">
              <div className="col-md-4"><label className="form-label">Customer</label><select className="form-select" value={form.customer} required disabled={Boolean(editingPaymentId)} onChange={(e) => setForm({ ...form, customer: e.target.value, loan: '', installment: '', amount_principal: '', amount_interest: '', amount_other: '0.00' })}><option value="">Select customer</option>{customers.map((customer) => <option key={customer.id} value={customer.id}>{customer.name}</option>)}</select></div>
              <div className="col-md-4"><label className="form-label">Loan</label><select className="form-select" value={form.loan} required disabled={Boolean(editingPaymentId) || !form.customer} onChange={(e) => { const loan = customerLoans.find((item) => String(item.id) === e.target.value); setForm({ ...form, loan: e.target.value, installment: '', amount_principal: '', amount_interest: '', amount_other: '0.00' }); }}><option value="">Select loan</option>{customerLoans.map((loan) => <option key={loan.id} value={loan.id}>{loan.reference_no} · {loan.frequency}</option>)}</select></div>
              <div className="col-md-4"><label className="form-label">Collector</label>{profile.role === 'collector' ? <input className="form-control" value={profile.username} readOnly /> : <select className="form-select" value={form.collector} disabled={Boolean(editingPaymentId)} onChange={(e) => setForm({ ...form, collector: e.target.value })}><option value="">Select collector</option>{collectors.map((collector) => <option key={collector.id} value={collector.id}>{collector.user.username}</option>)}</select>}</div>
              <div className="col-md-4"><label className="form-label">Installment</label><select className="form-select" value={form.installment} required disabled={Boolean(editingPaymentId)} onChange={(e) => selectInstallment(selectedLoan, e.target.value)}><option value="">Select installment</option>{(selectedLoan?.installments || []).filter((item) => ['due', 'overdue', 'partial'].includes(item.status) || String(item.id) === String(form.installment)).map((item) => <option key={item.id} value={item.id}>#{item.installment_number} · {item.due_date} · LKR {Number(item.total_due).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</option>)}</select></div>
              <div className="col-md-4"><label className="form-label">Principal Paid (LKR)</label><input type="number" min="0" max={editingPaymentId ? principalLimit : principalBalance} step="0.01" className="form-control" value={form.amount_principal} onChange={(e) => setForm({...form, amount_principal: e.target.value})} required /><small className="form-text text-muted">{editingPaymentId ? 'Maximum corrected amount' : 'Remaining principal'}: {principalBalance == null ? 'Select an installment' : `LKR ${(editingPaymentId ? principalLimit : principalBalance).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}</small></div>
              <div className="col-md-4"><label className="form-label">Interest Paid (LKR)</label><input type="number" min="0" max={editingPaymentId ? interestLimit : interestBalance} step="0.01" className="form-control" value={form.amount_interest} onChange={(e) => setForm({...form, amount_interest: e.target.value})} required /><small className="form-text text-muted">{editingPaymentId ? 'Maximum corrected amount' : 'Remaining interest'}: {interestBalance == null ? 'Select an installment' : `LKR ${(editingPaymentId ? interestLimit : interestBalance).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}</small></div>
              {editingPaymentId && <div className="col-md-4"><label className="form-label">Other paid (LKR)</label><input type="number" min="0" step="0.01" className="form-control" value={form.amount_other} onChange={(e) => setForm({ ...form, amount_other: e.target.value })} /></div>}
              <div className="col-12"><label className="form-label">Notes</label><textarea className="form-control" value={form.notes} onChange={(e) => setForm({...form, notes: e.target.value})} /></div>
            </div>
            <div className="row mt-3">
              <div className="col-md-12">
                <div className="alert alert-secondary">Total payment amount: LKR {totalPayment.toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
              </div>
            </div>
            <button className="btn btn-primary mt-3" disabled={isSaving}>{isSaving ? 'Saving...' : editingPaymentId ? 'Save correction' : 'Record Payment'}</button>
          </form>

          {!editingPaymentId && <section className="payment-history-section mt-4"><div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3"><div><h5 className="mb-1">Payment history</h5><p className="small text-muted mb-0">Select a receipt to correct its amounts or notes.</p></div><input className="form-control payment-history-search" type="search" value={paymentSearch} onChange={(event) => setPaymentSearch(event.target.value)} placeholder="Search receipt, customer or loan" aria-label="Search payment history" /></div><div className="table-responsive"><table className="table table-hover align-middle mb-0"><thead><tr><th>Date</th><th>Receipt</th><th>Customer</th><th>Loan</th><th>Principal</th><th>Interest</th><th>Total</th><th></th></tr></thead><tbody>
            {matchingPayments.length ? matchingPayments.map((payment) => {
              const loan = loans.find((item) => String(item.id) === String(payment.loan));
              const customer = customers.find((item) => String(item.id) === String(payment.customer));
              const total = Number(payment.amount_principal) + Number(payment.amount_interest) + Number(payment.amount_other);
              return <tr key={payment.id}><td>{new Date(payment.payment_date).toLocaleDateString()}</td><td>{payment.receipt_no || `#${payment.id}`}</td><td>{customer?.name || '—'}</td><td>{loan?.reference_no || '—'}</td><td>{`LKR ${Number(payment.amount_principal).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}</td><td>{`LKR ${Number(payment.amount_interest).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}</td><td className="fw-semibold">{`LKR ${total.toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}</td><td><button type="button" className="btn btn-sm btn-outline-primary" onClick={() => beginCorrection(payment)}>Correct</button></td></tr>;
            }) : <tr><td colSpan="8" className="text-center text-muted">No payment records match this search.</td></tr>}
          </tbody></table></div></section>}
          </>}
        </div>
      </div>
    </div>
  );
}