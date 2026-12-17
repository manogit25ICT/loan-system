import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from 'chart.js';
import { Bar } from 'react-chartjs-2';
import { getCollectorPerformance, getCollectors } from '../api';

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend);

const localDateString = (date) => {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
};

const money = (value) => `LKR ${Number(value || 0).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function CollectorPerformancePage() {
  const today = localDateString(new Date());
  const initialStart = localDateString(new Date(new Date().setDate(new Date().getDate() - 6)));
  const [collectors, setCollectors] = useState([]);
  const [collectorId, setCollectorId] = useState('');
  const [startDate, setStartDate] = useState(initialStart);
  const [endDate, setEndDate] = useState(today);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    getCollectors().then((response) => {
      const collectorList = response.data.filter((employee) => employee.role === 'collector');
      setCollectors(collectorList);
      if (collectorList.length) setCollectorId(String(collectorList[0].id));
    }).catch(() => setError('Unable to load collectors.'));
  }, []);

  useEffect(() => {
    if (!collectorId || !startDate || !endDate || startDate > endDate) return;
    setLoading(true);
    setError('');
    getCollectorPerformance({ collector_id: collectorId, start_date: startDate, end_date: endDate })
      .then((response) => setReport(response.data))
      .catch((requestError) => setError(requestError.response?.data?.detail || 'Unable to load collector performance.'))
      .finally(() => setLoading(false));
  }, [collectorId, startDate, endDate]);

  const todayActivity = report?.daily_activity?.find((item) => item.date === today);
  const targetPercent = report?.daily_target > 0 && todayActivity
    ? Math.min(100, Math.round((Number(todayActivity.actual) / Number(report.daily_target)) * 100))
    : 0;
  const chartData = {
    labels: (report?.daily_activity || []).map((item) => new Date(`${item.date}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })),
    datasets: [
      { label: 'Principal', data: (report?.daily_activity || []).map((item) => Number(item.principal)), backgroundColor: '#387f8b', stack: 'actual' },
      { label: 'Interest', data: (report?.daily_activity || []).map((item) => Number(item.interest)), backgroundColor: '#c06b34', stack: 'actual' },
      { label: 'Other', data: (report?.daily_activity || []).map((item) => Number(item.other)), backgroundColor: '#655f9f', stack: 'actual' },
      { label: 'Daily target', data: (report?.daily_activity || []).map((item) => Number(item.target)), backgroundColor: '#cbd8df', stack: 'target' },
    ],
  };
  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { position: 'bottom' },
      tooltip: { callbacks: { label: (context) => `${context.dataset.label}: ${money(context.raw)}` } },
    },
    scales: {
      x: { stacked: true },
      y: { stacked: true, beginAtZero: true, ticks: { callback: (value) => `LKR ${Number(value).toLocaleString('en-LK')}` } },
    },
  };

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div><h2 className="mb-1">Collector performance</h2><p className="text-muted mb-0">Review field activity and collection results for one collector.</p></div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      <section className="card collector-filter-panel mb-4"><div className="card-body">
        <div className="row g-3 align-items-end">
          <div className="col-md-4"><label className="form-label" htmlFor="performance-collector">Collector</label><select id="performance-collector" className="form-select" value={collectorId} onChange={(event) => setCollectorId(event.target.value)}><option value="">Select collector</option>{collectors.map((collector) => <option key={collector.id} value={collector.id}>{collector.user.username}{collector.is_active ? '' : ' (Inactive)'}</option>)}</select></div>
          <div className="col-sm-6 col-md-3"><label className="form-label" htmlFor="performance-start">From</label><input id="performance-start" type="date" className="form-control" value={startDate} max={endDate} onChange={(event) => setStartDate(event.target.value)} /></div>
          <div className="col-sm-6 col-md-3"><label className="form-label" htmlFor="performance-end">Through</label><input id="performance-end" type="date" className="form-control" value={endDate} min={startDate} onChange={(event) => setEndDate(event.target.value)} /></div>
          <div className="col-md-2 text-md-end"><span className={`badge ${report?.collector?.is_active === false ? 'bg-secondary' : 'bg-success'}`}>{report?.collector?.phone || 'Collector report'}</span></div>
        </div>
      </div></section>

      {error && <div className="alert alert-danger">{error}</div>}
      {loading && <div className="alert alert-info">Loading collector activity...</div>}
      {!loading && !collectors.length && <div className="alert alert-warning">No collector accounts are available.</div>}

      {report && <>
        <div className="row g-3 mb-4">
          <div className="col-sm-6 col-xl-3"><div className="card stat-tile stat-blue h-100"><div className="card-body"><small className="text-muted">Total collected</small><h3 className="mt-2 mb-0">{money(report.total_collected)}</h3><small className="text-muted">{report.payment_count} payments</small></div></div></div>
          <div className="col-sm-6 col-xl-3"><div className="card stat-tile stat-green h-100"><div className="card-body"><small className="text-muted">Completed visits</small><h3 className="mt-2 mb-0">{report.assignments.collected}</h3><small className="text-muted">of {report.visit_count} assigned visits</small></div></div></div>
          <div className="col-sm-6 col-xl-3"><div className="card stat-tile stat-orange h-100"><div className="card-body"><small className="text-muted">Pending / skipped</small><h3 className="mt-2 mb-0">{report.assignments.pending} / {report.assignments.skipped}</h3><small className="text-muted">Visit outcomes in range</small></div></div></div>
          <div className="col-sm-6 col-xl-3"><div className="card stat-tile stat-red h-100"><div className="card-body"><small className="text-muted">Assigned overdue</small><h3 className="mt-2 mb-0">{report.overdue_count}</h3><small className="text-muted">{money(report.overdue_amount)}</small></div></div></div>
        </div>

        {report.daily_target > 0 && <section className="card collector-target-card mb-4"><div className="card-body d-flex flex-wrap justify-content-between align-items-center gap-3">
          <div><h5 className="mb-1">Today’s target progress</h5><p className="text-muted mb-0">Daily target: {money(report.daily_target)} · Collected today: {money(todayActivity?.actual)}</p></div>
          <div className="collector-target-progress"><strong>{targetPercent}%</strong><div className="progress"><div className="progress-bar" style={{ width: `${targetPercent}%` }} /></div></div>
        </div></section>}

        <section className="card collector-chart-card mb-4"><div className="card-body"><h5 className="mb-1">Daily collection trend</h5><p className="small text-muted mb-3">Stacked payment components compared with the daily target.</p><div className="collector-performance-chart"><Bar data={chartData} options={chartOptions} /></div></div></section>

        <section className="card mb-4"><div className="card-body"><h5 className="mb-3">Payment activity</h5><div className="table-responsive"><table className="table table-hover align-middle mb-0"><thead><tr><th>Date</th><th>Receipt</th><th>Customer</th><th>Loan</th><th>Installment</th><th>Principal</th><th>Interest</th><th>Other</th><th>Total</th></tr></thead><tbody>
          {report.payments.length ? report.payments.map((payment) => <tr key={payment.id}><td>{new Date(payment.payment_date).toLocaleDateString()}</td><td>{payment.receipt_no || '—'}</td><td>{payment.customer}</td><td>{payment.loan_reference}</td><td>{payment.installment_number ? `#${payment.installment_number}` : '—'}</td><td>{money(payment.principal)}</td><td>{money(payment.interest)}</td><td>{money(payment.other)}</td><td className="fw-semibold">{money(payment.total)}</td></tr>) : <tr><td colSpan="9" className="text-center text-muted">No payments in this range.</td></tr>}
        </tbody></table></div></div></section>

        <section className="card"><div className="card-body"><h5 className="mb-3">Assigned visit history</h5><div className="table-responsive"><table className="table table-hover align-middle mb-0"><thead><tr><th>Date</th><th>Customer</th><th>Phone</th><th>Loan</th><th>Installment</th><th>Expected</th><th>Status</th></tr></thead><tbody>
          {report.visits.length ? report.visits.map((visit) => <tr key={visit.id}><td>{visit.date}</td><td>{visit.customer}</td><td>{visit.phone || '—'}</td><td>{visit.loan_reference}</td><td>{visit.installment_number ? `#${visit.installment_number}` : '—'}</td><td>{money(visit.amount_due)}</td><td><span className={`badge ${visit.status === 'collected' ? 'bg-success' : visit.status === 'skipped' ? 'bg-danger' : 'bg-warning text-dark'}`}>{visit.status}</span></td></tr>) : <tr><td colSpan="7" className="text-center text-muted">No assigned visits in this range.</td></tr>}
        </tbody></table></div></div></section>
      </>}
    </div>
  );
}