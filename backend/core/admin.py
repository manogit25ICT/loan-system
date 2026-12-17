from django.contrib import admin
from .models import Employee, Customer, Loan, Installment, Payment, CollectionAssignment, AuditLog

@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone', 'is_active')


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'nic', 'phone', 'created_at')


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ('reference_no', 'customer', 'principal_amount', 'interest_rate_percent', 'status')


@admin.register(Installment)
class InstallmentAdmin(admin.ModelAdmin):
    list_display = ('loan', 'installment_number', 'due_date', 'status')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'loan', 'customer', 'collector', 'payment_date')


@admin.register(CollectionAssignment)
class CollectionAssignmentAdmin(admin.ModelAdmin):
    list_display = ('collector', 'date', 'loan', 'status')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action')
