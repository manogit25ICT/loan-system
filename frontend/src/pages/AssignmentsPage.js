import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { createAssignment, getDailyCollections, getCollectors, getLoans, getProfile } from '../api';

const getLocalDate = () => {
  const date = new Date();
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 10);
};

export default function AssignmentsPage() {
  const [collections, setCollections] = useState([]);
  const [collectors, setCollectors] = useState([]);
  const [loans, setLoans] = useState([]);
  const [profile, setProfile] = useState({ role: 'admin' });
  const [form, setForm] = useState({ collector: '', loan: '', date: '', status: 'pending', notes: '' });
  const [filterDate, setFilterDate] = useState(getLocalDate);
  const [routeOrder, setRouteOrder] = useState('due');
  const [error, setError] = useState('');

  const load = () => {
    getDailyCollections({ date: filterDate }).then(res => {
      setCollections(res.data.results || []);
      setError('');
    }).catch(() => {
      setCollections([]);
      setError('Could not load the daily collection report.');
    });
    getCollectors().then(res => setCollectors(res.data)).catch(() => setCollectors([]));
    getLoans().then(res => setLoans(res.data)).catch(() => setLoans([]));
  };

  useEffect(() => {
    load();
  }, [filterDate]);

  useEffect(() => {
    getProfile().then((res) => setProfile(res.data)).catch(() => {});
  }, []);

  const saveAssignment = (e) => {
    e.preventDefault();
    createAssignment(form).then(() => {
      setForm({ collector: '', loan: '', date: '', status: 'pending', notes: '' });
      load();
    }).catch(() => setError('Could not assign this collection.'));
  };

  const expectedCollection = collections.reduce((total, collection) => total + Number(collection.amount_due || 0), 0);
  const routeCollections = [...collections].sort((first, second) => {
    if (routeOrder === 'address') return (first.customer_address || first.customer_name).localeCompare(second.customer_address || second.customer_name);
    return first.due_date.localeCompare(second.due_date) || first.customer_name.localeCompare(second.customer_name);
  });

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Daily Collection Report</h2>
          <p className="text-muted mb-0">Today's assigned customers, due amounts, and collection progress.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <div className="row g-4">
        <div className="col-lg-5">
          <div className="card shadow-sm border-0 h-100">
            <div className="card-body">
              <h5 className="mb-3">New Assignment</h5>
              {profile.role === 'admin' ? (
                <form onSubmit={saveAssignment}>
                  <div className="mb-3">
                    <label className="form-label">Collector</label>
                    <select className="form-select" value={form.collector} onChange={(e) => setForm({ ...form, collector: e.target.value })} required>
                      <option value="">Select collector</option>
                      {collectors.map((c) => <option key={c.id} value={c.id}>{c.user.username}</option>)}
                    </select>
                  </div>
                  <div className="mb-3">
                    <label className="form-label">Loan</label>
                    <select className="form-select" value={form.loan} onChange={(e) => setForm({ ...form, loan: e.target.value })} required>
                      <option value="">Select loan</option>
                      {loans.map((loan) => <option key={loan.id} value={loan.id}>{loan.reference_no}</option>)}
                    </select>
                  </div>
                  <div className="mb-3">
                    <label className="form-label">Date</label>
                    <input type="date" className="form-control" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} required />
                  </div>
                  <div className="mb-3">
                    <label className="form-label">Notes</label>
                    <textarea className="form-control" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
                  </div>
                  <button type="submit" className="btn btn-primary w-100">Save Assignment</button>
                </form>
              ) : (
                <div className="alert alert-secondary">Only admin users can create new assignments. Collectors can update assignment status below.</div>
              )}
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="card shadow-sm border-0">
            <div className="card-body">
              <div className="d-flex align-items-center justify-content-between mb-3">
                <div>
                  <div>
                    <h5 className="mb-1">Collections Due</h5>
                    <p className="text-muted mb-0">Scheduled and overdue installments for this date.</p>
                  </div>
                  <div className="d-flex flex-wrap gap-4 mt-3">
                    <div><small className="text-muted d-block">Customers</small><strong>{collections.length}</strong></div>
                    <div><small className="text-muted d-block">Total to collect</small><strong>LKR {expectedCollection.toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong></div>
                  </div>
                </div>
                <div className="d-flex gap-2">
                  <select className="form-select w-auto" aria-label="Route order" value={routeOrder} onChange={(e) => setRouteOrder(e.target.value)}><option value="due">Order by due date</option><option value="address">Order by address</option></select>
                  <input type="date" className="form-control w-auto" value={filterDate} onChange={(e) => setFilterDate(e.target.value)} />
                </div>
              </div>
              {error && <div className="alert alert-danger py-2">{error}</div>}
              <div className="d-lg-none">
                {routeCollections.length ? routeCollections.map((collection, routeIndex) => (
                  <article key={collection.id} className="mobile-collection-row py-3 border-bottom">
                    <div className="d-flex justify-content-between align-items-start gap-3">
                      <div><small className="text-muted">STOP {routeIndex + 1} · {collection.frequency}</small><h6 className="mb-1 mt-1">{collection.customer_name}</h6><div className="small text-muted">{collection.customer_phone || 'No phone'}</div></div>
                      <span className={`badge ${collection.collection_status === 'overdue' ? 'bg-danger' : collection.collection_status === 'partial' ? 'bg-warning text-dark' : 'bg-primary'}`}>{collection.collection_status}</span>
                    </div>
                    <div className="d-flex justify-content-between gap-3 mt-3"><div><small className="text-muted d-block">Loan / due</small><span>{collection.loan_reference} · {collection.due_date}</span></div><div className="text-end"><small className="text-muted d-block">Collect</small><strong>LKR {Number(collection.amount_due || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong></div></div>
                    {collection.customer_address && <a className="small d-inline-block mt-2" href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(collection.customer_address)}`} target="_blank" rel="noreferrer">Open customer location</a>}
                    <Link className="btn btn-success w-100 mt-3" to={`/payments?loan=${collection.loan_id}&installment=${collection.id}`}>Collect payment</Link>
                  </article>
                )) : <p className="text-center text-muted py-4 mb-0">No collections are due by this date.</p>}
              </div>
              <div className="table-responsive d-none d-lg-block">
                <table className="table table-hover align-middle">
                  <thead>
                    <tr>
                      <th>Collector</th>
                      <th>Customer / Contact</th>
                      <th>Loan</th>
                      <th>Frequency</th>
                      <th>Due / Installment</th>
                      <th>Principal</th>
                      <th>Interest</th>
                      <th>Total due</th>
                      <th>Status</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {routeCollections.length ? routeCollections.map((collection, routeIndex) => (
                      <tr key={collection.id}>
                        <td>{routeIndex + 1}</td>
                        <td>{collection.assigned_collector_name || 'Unassigned'}</td>
                        <td>
                          <div className="fw-semibold">{collection.customer_name || 'Unknown customer'}</div>
                          <small className="text-muted">{collection.customer_phone || 'No phone'}{collection.customer_address ? ` · ${collection.customer_address}` : ''}</small>
                          {collection.customer_address && <a className="small d-block" href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(collection.customer_address)}`} target="_blank" rel="noreferrer">Open map</a>}
                        </td>
                        <td>{collection.loan_reference}</td>
                        <td className="text-capitalize">{collection.frequency}</td>
                        <td>{collection.due_date} · #{collection.installment_number}</td>
                        <td>LKR {Number(collection.principal_remaining || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                        <td>LKR {Number(collection.interest_remaining || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                        <td className="fw-semibold">LKR {Number(collection.amount_due || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                        <td><span className={`badge ${collection.collection_status === 'overdue' ? 'bg-danger' : collection.collection_status === 'partial' ? 'bg-warning text-dark' : 'bg-primary'}`}>{collection.collection_status}</span></td>
                        <td><Link className="btn btn-sm btn-success" to={`/payments?loan=${collection.loan_id}&installment=${collection.id}`}>Collect</Link></td>
                      </tr>
                    )) : (
                      <tr><td colSpan="11" className="text-center">No collections are due by this date.</td></tr>
                    )}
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
