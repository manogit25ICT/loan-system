import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';

const money = (value) => `LKR ${Number(value || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function LoanCalculatorPage() {
  const [loanAmount, setLoanAmount] = useState(500000);
  const [interestRate, setInterestRate] = useState(18);
  const [installments, setInstallments] = useState(12);
  const [loanType, setLoanType] = useState('monthly');

  const result = useMemo(() => {
    const principal = Number(loanAmount || 0);
    const rate = Number(interestRate || 0);
    const count = Number(installments || 0);
    const totalInterest = principal * (rate / 100);
    const totalCollected = principal + totalInterest;
    const perInstallment = count > 0 ? totalCollected / count : 0;

    const schedule = Array.from({ length: count }, (_, index) => {
      const installmentNo = index + 1;
      const principalPortion = count > 0
        ? (index + 1 === count ? principal - (principal / count) * (count - 1) : principal / count)
        : 0;
      const interestPortion = count > 0
        ? (index + 1 === count ? totalInterest - (totalInterest / count) * (count - 1) : totalInterest / count)
        : 0;
      const installmentAmount = principalPortion + interestPortion;

      return {
        installmentNo,
        principalPortion,
        interestPortion,
        installmentAmount,
      };
    });

    return {
      totalInterest,
      totalCollected,
      perInstallment,
      schedule,
    };
  }, [loanAmount, interestRate, installments, loanType]);

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h2 className="mb-1">Loan Calculator</h2>
          <p className="text-muted mb-0">Estimate total collections and profit for daily, weekly, or monthly loan plans.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <div className="row g-4">
        <div className="col-lg-5">
          <div className="card border-0 shadow-sm">
            <div className="card-body p-4">
              <h5 className="mb-3">Loan Setup</h5>

              <div className="mb-3">
                <label className="form-label">Loan Amount</label>
                <input type="number" className="form-control" value={loanAmount} onChange={(e) => setLoanAmount(Number(e.target.value))} />
              </div>

              <div className="mb-3">
                <label className="form-label">Interest Rate (%)</label>
                <input type="number" className="form-control" value={interestRate} onChange={(e) => setInterestRate(Number(e.target.value))} />
              </div>

              <div className="mb-3">
                <label className="form-label">Number of Installments</label>
                <input type="number" className="form-control" value={installments} onChange={(e) => setInstallments(Number(e.target.value))} min="1" />
              </div>

              <div className="mb-3">
                <label className="form-label">Loan Type</label>
                <select className="form-select" value={loanType} onChange={(e) => setLoanType(e.target.value)}>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="row g-3 mb-3">
            <div className="col-md-4">
              <div className="card border-0 shadow-sm h-100">
                <div className="card-body">
                  <small className="text-muted text-uppercase">Principal</small>
                  <h4 className="mt-2 mb-0">{money(loanAmount)}</h4>
                </div>
              </div>
            </div>
            <div className="col-md-4">
              <div className="card border-0 shadow-sm h-100">
                <div className="card-body">
                  <small className="text-muted text-uppercase">Interest</small>
                  <h4 className="mt-2 mb-0">{money(result.totalInterest)}</h4>
                </div>
              </div>
            </div>
            <div className="col-md-4">
              <div className="card border-0 shadow-sm h-100">
                <div className="card-body">
                  <small className="text-muted text-uppercase">Total Collected</small>
                  <h4 className="mt-2 mb-0">{money(result.totalCollected)}</h4>
                </div>
              </div>
            </div>
          </div>

          <div className="card border-0 shadow-sm">
            <div className="card-body">
              <div className="d-flex justify-content-between align-items-center mb-3">
                <h5 className="mb-0">Summary</h5>
                <span className="badge bg-primary rounded-pill">{loanType.toUpperCase()}</span>
              </div>

              <div className="row g-3 mb-3">
                <div className="col-md-6">
                  <div className="border rounded p-3 bg-light">
                    <div className="text-muted small">Profit / Interest</div>
                    <h5 className="mb-0 mt-1">{money(result.totalInterest)}</h5>
                  </div>
                </div>
                <div className="col-md-6">
                  <div className="border rounded p-3 bg-light">
                    <div className="text-muted small">Per Installment</div>
                    <h5 className="mb-0 mt-1">{money(result.perInstallment)}</h5>
                  </div>
                </div>
              </div>

              <div className="small text-muted mb-2">
                Total collection at the end of the loan: <strong>{money(result.totalCollected)}</strong>
              </div>

              <div className="table-responsive">
                <table className="table table-hover align-middle mb-0">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Principal</th>
                      <th>Interest</th>
                      <th>Installment</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.schedule.map((item) => (
                      <tr key={item.installmentNo}>
                        <td>{item.installmentNo}</td>
                        <td>{money(item.principalPortion)}</td>
                        <td>{money(item.interestPortion)}</td>
                        <td>{money(item.installmentAmount)}</td>
                      </tr>
                    ))}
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
