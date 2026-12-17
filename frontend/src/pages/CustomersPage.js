import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { createCustomer, getCustomers } from '../api';

export default function CustomersPage() {
  const [customers, setCustomers] = useState([]);
  const [form, setForm] = useState({ name: '', nic: '', phone: '', address: '', notes: '' });

  const load = () => {
    getCustomers().then(res => setCustomers(res.data));
  };

  useEffect(() => { load(); }, []);

  const save = (e) => {
    e.preventDefault();
    createCustomer(form).then(() => {
      setForm({ name: '', nic: '', phone: '', address: '', notes: '' });
      load();
    });
  };

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Customers</h2>
          <p className="text-muted mb-0">Maintain a complete borrower record profile.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>
      <div className="row g-4">
        <div className="col-lg-4">
          <div className="card shadow-sm border-0">
            <div className="card-body">
              <h5>Add Customer</h5>
              <form onSubmit={save}>
                <input className="form-control mb-2" placeholder="Name" value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} required />
                <input className="form-control mb-2" placeholder="NIC" value={form.nic} onChange={(e) => setForm({...form, nic: e.target.value})} />
                <input className="form-control mb-2" placeholder="Phone" value={form.phone} onChange={(e) => setForm({...form, phone: e.target.value})} />
                <textarea className="form-control mb-2" placeholder="Address" value={form.address} onChange={(e) => setForm({...form, address: e.target.value})} />
                <textarea className="form-control mb-2" placeholder="Notes" value={form.notes} onChange={(e) => setForm({...form, notes: e.target.value})} />
                <button className="btn btn-primary w-100">Save Customer</button>
              </form>
            </div>
          </div>
        </div>
        <div className="col-lg-8">
          <div className="card shadow-sm border-0">
            <div className="card-body">
              <h5>Customer List</h5>
              <table className="table table-hover mt-3">
                <thead><tr><th>Name</th><th>Phone</th><th>NIC</th></tr></thead>
                <tbody>
                  {customers.map(c => <tr key={c.id}><td>{c.name}</td><td>{c.phone}</td><td>{c.nic}</td></tr>)}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}