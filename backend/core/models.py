import uuid
from datetime import date, datetime
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP
from dateutil.relativedelta import relativedelta


EMPLOYEE_PAGE_CHOICES = (
    ('dashboard', 'Dashboard'),
    ('customers', 'Customers'),
    ('loans', 'Loans'),
    ('daily-loans', 'Daily loans'),
    ('weekly-loans', 'Weekly loans'),
    ('monthly-loans', 'Monthly loans'),
    ('assignments', 'Daily collections'),
    ('payments', 'Payments'),
    ('completed-payments', 'Completed loans'),
    ('loan-calculator', 'Loan calculator'),
    ('cash-in-hand', 'Cash close'),
    ('loan-list', 'Loan list'),
    ('reports', 'Reports'),
    ('people', 'People'),
)


def default_employee_pages():
    return [page for page, _ in EMPLOYEE_PAGE_CHOICES]


class Employee(models.Model):
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('manager', 'Manager'),
        ('collector', 'Collector'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    phone = models.CharField(max_length=32, blank=True, null=True)
    daily_collection_target = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    page_permissions = models.JSONField(default=default_employee_pages)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Customer(models.Model):
    customer_id = models.CharField(max_length=32, unique=True, null=True, blank=True, editable=False)
    name = models.CharField(max_length=200)
    nic = models.CharField(max_length=50, blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True, null=True)
    whatsapp_number = models.CharField(max_length=50, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    occupation = models.CharField(max_length=160, blank=True, null=True)
    workplace_information = models.TextField(blank=True, null=True)
    photo = models.ImageField(upload_to='customers/photos/', blank=True, null=True)
    nic_image = models.ImageField(upload_to='customers/nic/', blank=True, null=True)
    identity_document = models.FileField(upload_to='customers/identity-documents/', blank=True, null=True)
    guarantor_full_name = models.CharField(max_length=200, blank=True, null=True)
    guarantor_nic = models.CharField(max_length=50, blank=True, null=True)
    guarantor_contact_number = models.CharField(max_length=50, blank=True, null=True)
    guarantor_relationship = models.CharField(max_length=100, blank=True, null=True)
    guarantor_address = models.TextField(blank=True, null=True)
    guarantor_identity_document = models.FileField(upload_to='customers/guarantors/', blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.customer_id:
            self.customer_id = f'CUS-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}'
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.customer_id or self.pk} - {self.name}'


class Loan(models.Model):
    FREQUENCY_CHOICES = (
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
    )
    STATUS_CHOICES = (
        ('pending_approval', 'Pending Approval'),
        ('active', 'Active'),
        ('closed', 'Closed'),
        ('settled', 'Settled'),
    )
    reference_no = models.CharField(max_length=100, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='loans')
    principal_amount = models.DecimalField(max_digits=12, decimal_places=2)
    interest_rate_percent = models.DecimalField(max_digits=5, decimal_places=2)
    total_installments = models.IntegerField()
    start_date = models.DateField()
    frequency = models.CharField(max_length=10, choices=FREQUENCY_CHOICES)
    term_end_date = models.DateField(blank=True, null=True)
    created_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True)
    approved_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_loans')
    approved_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.reference_no} - {self.customer.name}"

    def generate_reference_number(self):
        while True:
            ref = f"LN-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
            if not Loan.objects.filter(reference_no=ref).exists():
                return ref

    def save(self, *args, **kwargs):
        if not self.reference_no:
            self.reference_no = self.generate_reference_number()
        super().save(*args, **kwargs)

    def generate_installments(self, replace_existing=False):
        """Generate installments for this loan using a flat-per-period interest.

        principal is split evenly across installments. Interest per installment is
        calculated as principal * (interest_rate_percent / 100).
        """
        if replace_existing:
            self.installments.all().delete()

        principal = Decimal(self.principal_amount)
        rate = Decimal(self.interest_rate_percent) / Decimal('100')
        total = self.total_installments if self.total_installments else 0
        if total <= 0:
            return []

        # A flat-interest loan has one principal and one interest total.
        # Divide both totals evenly, giving any cent remainder to the final installment.
        principal_per = (principal / Decimal(total)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        total_interest = (principal * rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        interest_per = (total_interest / Decimal(total)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        if isinstance(self.start_date, datetime):
            due_date = self.start_date.date()
        elif isinstance(self.start_date, date):
            due_date = self.start_date
        else:
            due_date = date.fromisoformat(str(self.start_date))

        installments = []
        for i in range(1, total + 1):
            principal_due = principal_per if i < total else principal - (principal_per * Decimal(total - 1))
            interest_due = interest_per if i < total else total_interest - (interest_per * Decimal(total - 1))
            inst = Installment.objects.create(
                loan=self,
                due_date=due_date,
                installment_number=i,
                principal_due=principal_due.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                interest_due=interest_due.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
            )
            installments.append(inst)

            # increment date according to frequency
            if self.frequency == 'daily':
                due_date = due_date + relativedelta(days=1)
            elif self.frequency == 'weekly':
                due_date = due_date + relativedelta(weeks=1)
            else:  # monthly
                due_date = due_date + relativedelta(months=1)

        return installments


class Installment(models.Model):
    STATUS = (
        ('due', 'Due'),
        ('partial', 'Partial'),
        ('paid', 'Paid'),
        ('overdue', 'Overdue'),
    )
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name='installments')
    due_date = models.DateField()
    installment_number = models.IntegerField()
    principal_due = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    interest_due = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_principal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_interest = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS, default='due')

    @property
    def total_due(self):
        return (self.principal_due + self.interest_due) - (self.paid_principal + self.paid_interest)

    def __str__(self):
        return f"{self.loan.reference_no} - Inst #{self.installment_number}"


class Payment(models.Model):
    installment = models.ForeignKey(Installment, on_delete=models.SET_NULL, blank=True, null=True, related_name='payments')
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name='payments')
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    collector = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True)
    amount_principal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_interest = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_other = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True, null=True)
    receipt_no = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return f"Payment {self.id} - {self.loan.reference_no} - {self.payment_date.date()}"


class CollectionAssignment(models.Model):
    STATUS = (
        ('pending', 'Pending'),
        ('collected', 'Collected'),
        ('skipped', 'Skipped'),
    )
    collector = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='assignments')
    date = models.DateField()
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE)
    installment = models.ForeignKey(Installment, on_delete=models.SET_NULL, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    collected_at = models.DateTimeField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.collector.user.username} - {self.loan.reference_no} on {self.date}"


class CashReconciliation(models.Model):
    collector = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='cash_reconciliations')
    date = models.DateField()
    declared_amount = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.TextField(blank=True, null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['collector', 'date'], name='unique_collector_cash_reconciliation_per_day')
        ]
        ordering = ['-date', 'collector__user__username']

    def __str__(self):
        return f"{self.collector.user.username} cash close on {self.date}"


class CollectionFollowUp(models.Model):
    OUTCOME_CHOICES = (
        ('contacted', 'Contacted'),
        ('promise_to_pay', 'Promise to pay'),
        ('no_answer', 'No answer'),
        ('visit_required', 'Visit required'),
        ('dispute', 'Dispute'),
    )
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name='follow_ups')
    installment = models.ForeignKey(Installment, on_delete=models.SET_NULL, null=True, blank=True, related_name='follow_ups')
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name='collection_follow_ups')
    contacted_at = models.DateTimeField(auto_now_add=True)
    outcome = models.CharField(max_length=24, choices=OUTCOME_CHOICES)
    next_contact_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-contacted_at']

    def __str__(self):
        return f"{self.loan.reference_no} follow-up: {self.outcome}"


class Expense(models.Model):
    CATEGORY_CHOICES = (
        ('salaries', 'Salaries'),
        ('transport', 'Transport'),
        ('rent', 'Rent'),
        ('utilities', 'Utilities'),
        ('supplies', 'Supplies'),
        ('marketing', 'Marketing'),
        ('other', 'Other'),
    )
    date = models.DateField(default=timezone.localdate)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    description = models.CharField(max_length=240)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    recorded_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name='recorded_expenses')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.get_category_display()} - {self.amount} on {self.date}"


class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=200)
    model = models.CharField(max_length=200, blank=True, null=True)
    model_id = models.CharField(max_length=200, blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.timestamp} - {self.user} - {self.action}"


class SystemSettings(models.Model):
    company_name = models.CharField(max_length=200, default='LoanFlow Pro')
    primary_color = models.CharField(max_length=20, default='#2563eb')
    accent_color = models.CharField(max_length=20, default='#f59e0b')
    welcome_message = models.CharField(max_length=250, default='Welcome back')
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
