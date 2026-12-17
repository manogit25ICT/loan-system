from rest_framework import routers
from django.urls import path, include
from .views import (
    CustomerViewSet, LoanViewSet, InstallmentViewSet, PaymentViewSet,
    AssignmentViewSet, DailyCollectionsView, CompletedLoansView, EmployeeViewSet,
    AuditLogViewSet, CollectorPerformanceView, CashReconciliationView,
    CollectionFollowUpViewSet, ExpenseViewSet, PortfolioReportView,
    AdminBackupExportView, AdminBackupRestoreView, DashboardSummaryView,
    ProfileView, SystemSettingsView, DevTokenView
)

router = routers.DefaultRouter()
router.register(r'customers', CustomerViewSet)
router.register(r'loans', LoanViewSet)
router.register(r'installments', InstallmentViewSet)
router.register(r'payments', PaymentViewSet)
router.register(r'assignments', AssignmentViewSet)
router.register(r'employees', EmployeeViewSet)
router.register(r'audit-logs', AuditLogViewSet)
router.register(r'collection-follow-ups', CollectionFollowUpViewSet)
router.register(r'expenses', ExpenseViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/summary/', DashboardSummaryView.as_view(), name='dashboard-summary'),
    path('collections/due/', DailyCollectionsView.as_view(), name='daily-collections'),
    path('completed-loans/', CompletedLoansView.as_view(), name='completed-loans'),
    path('reports/portfolio/', PortfolioReportView.as_view(), name='portfolio-report'),
    path('reports/collector-performance/', CollectorPerformanceView.as_view(), name='collector-performance-report'),
    path('cash-reconciliation/', CashReconciliationView.as_view(), name='cash-reconciliation'),
    path('admin-backups/export/', AdminBackupExportView.as_view(), name='admin-backup-export'),
    path('admin-backups/restore/', AdminBackupRestoreView.as_view(), name='admin-backup-restore'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('system-settings/', SystemSettingsView.as_view(), name='system-settings'),
    path('dev-token/', DevTokenView.as_view(), name='dev-token'),
]
