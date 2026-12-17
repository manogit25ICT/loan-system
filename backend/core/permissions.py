from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import BasePermission

from .models import Employee


class EmployeePagePermission(BasePermission):
    message = 'Your account does not have permission to access this page.'

    def has_permission(self, request, view):
        user = request.user
        if isinstance(user, AnonymousUser) or not user.is_authenticated:
            return False
        if user.is_superuser:
            return True

        employee = Employee.objects.filter(user=user, is_active=True).first()
        if not employee:
            return False
        if employee.role in ['admin', 'manager']:
            return True

        required_pages = self.required_pages(request.path, request.method)
        if required_pages is None:
            return False
        if not required_pages:
            return True
        if set(required_pages).intersection({'collectors', 'audit', 'settings'}):
            return False
        return bool(set(employee.page_permissions or []).intersection(required_pages))

    def required_pages(self, path, method):
        normalized_path = path.rstrip('/')
        is_read = method in ['GET', 'HEAD', 'OPTIONS']

        if normalized_path == '/api/profile':
            return []
        if normalized_path == '/api/system-settings':
            return [] if is_read else ['settings']
        if normalized_path.startswith('/api/customers'):
            return ['customers', 'people', 'loans', 'payments'] if is_read else ['customers']
        if normalized_path.startswith('/api/loans'):
            return ['loans', 'daily-loans', 'weekly-loans', 'monthly-loans', 'assignments', 'payments', 'reports', 'loan-list'] if is_read else ['loans']
        if normalized_path.startswith('/api/installments'):
            return ['loans', 'daily-loans', 'weekly-loans', 'monthly-loans', 'payments']
        if normalized_path.startswith('/api/employees'):
            return ['collectors', 'people'] if is_read else ['collectors']
        if normalized_path.startswith('/api/dashboard/summary'):
            return ['dashboard', 'reports', 'cash-in-hand']
        if normalized_path.startswith('/api/collections/due'):
            return ['dashboard', 'assignments']
        if normalized_path.startswith('/api/assignments'):
            return ['assignments']
        if normalized_path.startswith('/api/payments'):
            return ['payments']
        if normalized_path.startswith('/api/completed-loans'):
            return ['completed-payments']
        if normalized_path.startswith('/api/completed-loans'):
            return ['completed-payments']
        if normalized_path.startswith('/api/collection-follow-ups'):
            return ['reports']
        if normalized_path.startswith('/api/reports/portfolio'):
            return ['reports']
        if normalized_path.startswith('/api/cash-reconciliation'):
            return ['cash-in-hand']
        if normalized_path.startswith('/api/expenses'):
            return ['expenses']
        if normalized_path.startswith('/api/audit-logs'):
            return ['audit']
        return None