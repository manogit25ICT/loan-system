import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getCustomers, getCollectors } from '../api';

export default function PeoplePage() {
  const [customers, setCustomers] = useState([]);
  const [collectors, setCollectors] = useState([]);

  useEffect(() => {
    getCustomers().then(res => setCustomers(res.data)).catch(() => {});
    getCollectors().then(res => setCollectors(res.data)).catch(() => {});
  }, []);

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">People</h2>
          <p className="text-muted mb-0">Borrowers, collectors, and staff profiles in one place.</p>
        </div>
        <Link to="/customers" className="btn btn-outline-secondary">Manage Borrowers</Link>
      </div>

      <div className="row g-3">
        <div className="col-lg-6">
          <div className="card shadow-sm border-0">
            <div className="card-body">
              <h5 className="mb-3">Borrower Directory</h5>
              <p className="text-muted">View and manage customer details, NICs, and contact data.</p>
              <ul className="list-group list-group-flush">
                {customers.slice(0, 8).map((customer) => (
                  <li key={customer.id} className="list-group-item">
                    <div className="fw-semibold">{customer.name}</div>
                    <small className="text-muted">{customer.phone || 'No phone'} · {customer.nic || 'No NIC'}</small>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
        <div className="col-lg-6">
          <div className="card shadow-sm border-0 p-4" style={{ background: '#f8fafc' }}>
            <h5 className="mb-3">Collector Team</h5>
            <p className="text-muted">Add team members and assign collectors to loans from the admin panel.</p>
            <ul className="list-group list-group-flush">
              {collectors.length ? collectors.map((collector) => (
                <li key={collector.id} className="list-group-item d-flex justify-content-between align-items-center">
                  <div>
                    <div className="fw-semibold">{collector.user.username}</div>
                    <small className="text-muted">{collector.role} · {collector.phone || 'No phone'}</small>
                  </div>
                  <span className="badge bg-secondary">Active</span>
                </li>
              )) : <li className="list-group-item">No collectors found.</li>}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
