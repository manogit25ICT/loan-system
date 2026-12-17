import axios from 'axios';

const isLocalHost = ['localhost', '127.0.0.1'].includes(window.location.hostname);
const apiBaseUrl = process.env.REACT_APP_API_URL || (isLocalHost ? `${window.location.protocol}//${window.location.hostname}:8000/api` : `${window.location.origin}/api`);

const api = axios.create({
  baseURL: apiBaseUrl,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access');
  config.headers = config.headers || {};
  if (token && token !== 'null' && token !== 'undefined') {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const detail = error.response?.data?.detail || '';
    if (status === 401 && (detail.includes('token_not_valid') || detail.includes('Given token not valid'))) {
      localStorage.removeItem('access');
      localStorage.removeItem('refresh');
      localStorage.removeItem('role');
      localStorage.removeItem('username');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export const getCustomers = (params) => api.get('/customers/', { params });
export const createCustomer = (data) => api.post('/customers/', data);
export const updateCustomer = (id, data) => api.patch(`/customers/${id}/`, data);
export const deactivateCustomer = (id) => api.post(`/customers/${id}/deactivate/`);
export const reactivateCustomer = (id) => api.post(`/customers/${id}/reactivate/`);
export const deleteCustomer = (id) => api.delete(`/customers/${id}/`);
export const getCustomerFinancialSummary = (id) => api.get(`/customers/${id}/financial-summary/`);
export const getLoans = () => api.get('/loans/');
export const createLoan = (data) => api.post('/loans/', data);
export const approveLoan = (id) => api.post(`/loans/${id}/approve/`);
export const removeLoans = (ids) => api.post('/loans/bulk-delete/', { ids });
export const resetAllLoans = () => api.post('/loans/bulk-delete/', { all: true });
export const getPayments = () => api.get('/payments/');
export const getCompletedLoans = () => api.get('/completed-loans/');
export const createPayment = (data) => api.post('/payments/', data);
export const getDashboardSummary = () => api.get('/dashboard/summary/');
export const createExpense = (data) => api.post('/expenses/', data);
export const updatePayment = (id, data) => api.patch(`/payments/${id}/`, data);
export const getProfile = () => api.get('/profile/');
export const getSystemSettings = () => api.get('/system-settings/');
export const saveSystemSettings = (data) => api.post('/system-settings/', data);
export const getAssignments = (params) => api.get('/assignments/', { params });
export const getDailyCollections = (params) => api.get('/collections/due/', { params });
export const getPortfolioReport = (params) => api.get('/reports/portfolio/', { params });
export const getCollectorPerformance = (params) => api.get('/reports/collector-performance/', { params });
export const getCashReconciliation = (params) => api.get('/cash-reconciliation/', { params });
export const submitCashReconciliation = (data) => api.post('/cash-reconciliation/', data);
export const createCollectionFollowUp = (data) => api.post('/collection-follow-ups/', data);
export const createAssignment = (data) => api.post('/assignments/', data);
export const updateAssignment = (id, data) => api.patch(`/assignments/${id}/`, data);
export const getCollectors = () => api.get('/employees/');
export const createCollector = (data) => api.post('/employees/', data);
export const updateCollector = (id, data) => api.patch(`/employees/${id}/`, data);
export const deleteCollector = (id) => api.delete(`/employees/${id}/`);
export const getAuditLogs = () => api.get('/audit-logs/');
export const downloadSystemBackup = (params) => api.get('/admin-backups/export/', { params, responseType: 'blob' });
export const restoreSystemBackup = (data) => api.post('/admin-backups/restore/', data);
export const getToken = (username, password) => axios.post(`${apiBaseUrl}/token/`, { username, password });
