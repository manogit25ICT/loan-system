import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { downloadSystemBackup, restoreSystemBackup } from '../api';

const localDateString = (date) => {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
};

export default function BackupPage() {
  const today = localDateString(new Date());
  const [scope, setScope] = useState('all');
  const [startDate, setStartDate] = useState(`${today.slice(0, 7)}-01`);
  const [endDate, setEndDate] = useState(today);
  const [fileFormat, setFileFormat] = useState('zip');
  const [backupFile, setBackupFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const downloadBackup = async () => {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const params = { scope, file_format: fileFormat };
      if (scope === 'range') {
        params.start_date = startDate;
        params.end_date = endDate;
      }
      const response = await downloadSystemBackup(params);
      const disposition = response.headers['content-disposition'] || '';
      const filename = disposition.match(/filename="?([^";]+)"?/i)?.[1] || `loan-system-backup.${fileFormat}`;
      const url = URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setMessage(`Backup downloaded: ${filename}`);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Could not create the backup.');
    } finally {
      setBusy(false);
    }
  };

  const restoreBackup = async (event) => {
    event.preventDefault();
    if (!backupFile) return;
    if (!window.confirm('Restore missing records from this backup? Existing records and account passwords will not be overwritten.')) return;

    setBusy(true);
    setError('');
    setMessage('');
    const formData = new FormData();
    formData.append('backup_file', backupFile);
    try {
      const response = await restoreSystemBackup(formData);
      const mediaResult = response.data.missing_media
        ? ` ${response.data.missing_media} referenced document(s) were not present in the upload.`
        : ` ${response.data.media_restored || 0} document(s) restored.`;
      setMessage(`Restore complete: ${response.data.inserted} records added, ${response.data.skipped} existing records left unchanged.${mediaResult}`);
      setBackupFile(null);
      event.currentTarget.reset();
    } catch (requestError) {
      const data = requestError.response?.data;
      setError(data?.backup_file || data?.detail || 'Could not restore this backup.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div>
          <h2 className="mb-1">Backup &amp; Restore</h2>
          <p className="text-muted mb-0">Create secure copies of loan data or restore missing records from a backup.</p>
        </div>
        <Link to="/dashboard" className="btn btn-outline-secondary">Back</Link>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      <div className="row g-4">
        <div className="col-xl-6">
          <section className="card h-100">
            <div className="card-body">
              <h5 className="mb-1">Create backup</h5>
              <p className="text-muted mb-4">Choose all records or a date range for dated collection activity and related records.</p>

              <div className="mb-3">
                <label className="form-label" htmlFor="backup-scope">Backup range</label>
                <select id="backup-scope" className="form-select" value={scope} onChange={(event) => setScope(event.target.value)}>
                  <option value="all">All time · full system backup</option>
                  <option value="range">Selected date range</option>
                </select>
              </div>

              {scope === 'range' && <div className="row g-3 mb-3">
                <div className="col-sm-6"><label className="form-label" htmlFor="backup-start">From</label><input id="backup-start" type="date" className="form-control" value={startDate} max={endDate} onChange={(event) => setStartDate(event.target.value)} required /></div>
                <div className="col-sm-6"><label className="form-label" htmlFor="backup-end">Through</label><input id="backup-end" type="date" className="form-control" value={endDate} min={startDate} onChange={(event) => setEndDate(event.target.value)} required /></div>
              </div>}

              <div className="mb-4">
                <label className="form-label" htmlFor="backup-format">Download format</label>
                <select id="backup-format" className="form-select" value={fileFormat} onChange={(event) => setFileFormat(event.target.value)}>
                  <option value="zip">ZIP archive · JSON restore + Excel, CSV, PDF</option>
                  <option value="json">Django JSON fixture · restore format</option>
                  <option value="xlsx">Excel workbook</option>
                  <option value="pdf">PDF summary</option>
                </select>
              </div>

              <button type="button" className="btn btn-primary" onClick={downloadBackup} disabled={busy || (scope === 'range' && (!startDate || !endDate || startDate > endDate))}>
                {busy ? 'Working...' : 'Create and download'}
              </button>
              <p className="small text-muted mt-3 mb-0">ZIP is recommended: it includes the standard Django JSON fixture, customer documents, Excel workbook, PDF summary, CSV tables, and a checksum manifest. Standalone JSON does not include uploaded files.</p>
            </div>
          </section>
        </div>

        <div className="col-xl-6">
          <section className="card h-100 backup-restore-panel">
            <div className="card-body">
              <h5 className="mb-1">Restore backup</h5>
              <p className="text-muted mb-4">Restore from a ZIP archive or standard Django JSON fixture. ZIP archives can restore customer documents; Excel, CSV, and PDF files are for review only.</p>
              <form onSubmit={restoreBackup}>
                <div className="mb-3">
                  <label className="form-label" htmlFor="backup-upload">Backup file</label>
                  <input id="backup-upload" className="form-control" type="file" accept=".zip,.json,application/zip,application/json" onChange={(event) => setBackupFile(event.target.files?.[0] || null)} required />
                  {backupFile && <small className="text-muted d-block mt-2">{backupFile.name} · {(backupFile.size / 1024 / 1024).toFixed(2)} MB</small>}
                </div>
                <button className="btn btn-warning" disabled={busy || !backupFile}>{busy ? 'Working...' : 'Validate and restore'}</button>
              </form>
              <div className="alert alert-info mt-4 mb-0 small">Restore adds missing records only. Existing records and login credentials are left unchanged. New accounts found in a backup are disabled and require admin setup before they can sign in.</div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}