from decimal import Decimal
from datetime import timedelta
import json
import tempfile
import zipfile
from io import BytesIO
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core import serializers
from django.core.files.storage import default_storage
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from .models import CollectionAssignment, CollectionFollowUp, Customer, Employee, Expense, Loan, Installment, Payment


class AuthAndCustomizationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='admin', password='adminpass')
        self.employee = Employee.objects.create(user=self.user, role='admin', phone='0770000000')

    def test_profile_endpoint_returns_employee_role(self):
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.get('/api/profile/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'admin')
        self.assertEqual(response.data['role'], 'admin')

    def test_system_settings_endpoint_can_create_and_update(self):
        client = APIClient()
        client.force_authenticate(self.user)

        create_response = client.post('/api/system-settings/', {
            'company_name': 'LoanFlow Pro',
            'primary_color': '#2563eb',
            'accent_color': '#f59e0b',
            'welcome_message': 'Welcome back'
        }, format='json')

        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(create_response.data['company_name'], 'LoanFlow Pro')

        update_response = client.post('/api/system-settings/', {
            'company_name': 'LoanFlow Pro Updated',
            'primary_color': '#0f766e',
            'accent_color': '#7c3aed',
            'welcome_message': 'Collectors ready'
        }, format='json')

        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(update_response.data['company_name'], 'LoanFlow Pro Updated')


class CustomerProfileTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='customer-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        self.customer = Customer.objects.create(
            name='Amara Perera',
            nic='901234567V',
            phone='0771234567',
            whatsapp_number='94771234567',
            occupation='Accountant',
            workplace_information='Central Office',
            guarantor_full_name='Nimal Perera',
        )
        self.loan = Loan.objects.create(
            reference_no='CUSTOMER-LOAN-1',
            customer=self.customer,
            principal_amount=Decimal('1000.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=2,
            start_date=timezone.localdate() - timedelta(days=3),
            frequency='daily',
            created_by=self.admin,
        )
        self.installments = self.loan.generate_installments()
        self.installments[0].status = 'partial'
        self.installments[0].paid_principal = Decimal('100.00')
        self.installments[0].save()
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_customer_id_is_generated_and_search_matches_nic_phone_and_name(self):
        self.assertRegex(self.customer.customer_id, r'^CUS-\d{8}-[A-F0-9]{8}$')

        for query in ['Amara', '901234567V', '0771234567', self.customer.customer_id]:
            with self.subTest(query=query):
                response = self.client.get('/api/customers/', {'search': query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([row['id'] for row in response.data], [self.customer.id])

    def test_customer_financial_summary_returns_loans_payments_balance_and_overdue(self):
        Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            installment=self.installments[0],
            amount_principal=Decimal('100.00'),
            amount_interest=Decimal('0.00'),
        )

        response = self.client.get(f'/api/customers/{self.customer.id}/financial-summary/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['active_loans']), 1)
        self.assertEqual(len(response.data['payments']), 1)
        self.assertEqual(Decimal(str(response.data['principal_outstanding'])), Decimal('900.00'))
        self.assertEqual(response.data['overdue_installments'], 2)
        self.assertEqual(Decimal(str(response.data['overdue_amount'])), Decimal('1000.00'))

    def test_customer_documents_upload_through_multipart_api(self):
        temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_media.cleanup)
        media_override = override_settings(MEDIA_ROOT=temporary_media.name)
        media_override.enable()
        self.addCleanup(media_override.disable)
        image_buffer = BytesIO()
        Image.new('RGB', (2, 2), color='white').save(image_buffer, format='PNG')

        response = self.client.post('/api/customers/', {
            'name': 'Uploaded Profile',
            'nic': '801010101V',
            'photo': SimpleUploadedFile('photo.png', image_buffer.getvalue(), content_type='image/png'),
            'nic_image': SimpleUploadedFile('nic.png', image_buffer.getvalue(), content_type='image/png'),
            'identity_document': SimpleUploadedFile('identity.pdf', b'identity document', content_type='application/pdf'),
        }, format='multipart')

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['customer_id'])
        self.assertTrue(response.data['photo'])
        self.assertTrue(response.data['nic_image'])
        self.assertTrue(response.data['identity_document'])
        self.assertTrue(default_storage.exists(f"customers/photos/{response.data['photo'].split('/')[-1]}"))


class CustomerDeactivationTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='customer-status-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        manager_user = User.objects.create_user(username='customer-status-manager', password='password123')
        self.manager = Employee.objects.create(user=manager_user, role='manager')
        self.customer = Customer.objects.create(name='Status Customer')
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_admin_can_deactivate_and_reactivate_customer(self):
        deactivate_response = self.client.post(f'/api/customers/{self.customer.id}/deactivate/')
        self.assertEqual(deactivate_response.status_code, 200)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

        self.client.force_authenticate(self.manager.user)
        self.assertEqual(self.client.get('/api/customers/').data, [])
        self.assertEqual(self.client.post(f'/api/customers/{self.customer.id}/reactivate/').status_code, 403)

        self.client.force_authenticate(self.admin.user)
        reactivate_response = self.client.post(f'/api/customers/{self.customer.id}/reactivate/')
        self.assertEqual(reactivate_response.status_code, 200)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.is_active)

    def test_customer_with_loan_history_cannot_be_permanently_removed(self):
        Loan.objects.create(
            reference_no='CUSTOMER-DELETE-GUARD',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date=timezone.localdate(),
            frequency='daily',
        )

        response = self.client.delete(f'/api/customers/{self.customer.id}/')

        self.assertEqual(response.status_code, 400)
        self.assertTrue(Customer.objects.filter(pk=self.customer.id).exists())


class DashboardSummaryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='admin', password='adminpass')
        self.employee = Employee.objects.create(user=self.user, role='admin')
        self.customer = Customer.objects.create(name='Jane Doe', phone='0771234567')
        self.loan = Loan.objects.create(
            reference_no='L-1001',
            customer=self.customer,
            principal_amount=Decimal('100000.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=2,
            start_date='2026-01-01',
            frequency='monthly',
            created_by=self.employee,
        )
        self.loan.generate_installments()
        self.installment = self.loan.installments.first()

    def test_dashboard_summary_returns_counts_and_amounts(self):
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.get('/api/dashboard/summary/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('customers', response.data)
        self.assertIn('active_loans', response.data)
        self.assertIn('due_installments', response.data)
        self.assertIn('total_outstanding', response.data)

    def test_dashboard_financial_metrics_match_loans_payments_and_expenses(self):
        collector_user = User.objects.create_user(username='dashboard-collector', password='password123')
        collector = Employee.objects.create(user=collector_user, role='collector')
        today_installment = Installment.objects.create(
            loan=self.loan,
            due_date=timezone.localdate(),
            installment_number=3,
            principal_due=Decimal('75.00'),
            interest_due=Decimal('25.00'),
        )
        Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            collector=collector,
            installment=today_installment,
            amount_principal=Decimal('15.00'),
            amount_interest=Decimal('5.00'),
        )
        today_installment.paid_principal = Decimal('15.00')
        today_installment.paid_interest = Decimal('5.00')
        today_installment.status = 'partial'
        today_installment.save()
        Expense.objects.create(
            date=timezone.localdate(),
            category='transport',
            description='Field visit fuel',
            amount=Decimal('1250.00'),
            recorded_by=self.employee,
        )
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.get('/api/dashboard/summary/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['total_loan_amount_issued'], 100000.0)
        self.assertEqual(response.data['total_principal_outstanding'], 100060.0)
        self.assertEqual(response.data['total_interest_earned'], 10025.0)
        self.assertEqual(response.data['total_interest_collected'], 5.0)
        self.assertEqual(response.data['today_expected_collections'], 80.0)
        self.assertEqual(response.data['today_actual_collections'], 20.0)
        self.assertEqual(response.data['total_overdue_installments'], 2)
        self.assertEqual(response.data['active_collectors'], 1)
        self.assertEqual(response.data['total_company_expenses'], 1250.0)

    def test_loan_reference_number_is_generated_when_missing(self):
        loan = Loan.objects.create(
            customer=self.customer,
            principal_amount=Decimal('250000.00'),
            interest_rate_percent=Decimal('12.00'),
            total_installments=4,
            start_date='2026-02-01',
            frequency='monthly',
            created_by=self.employee,
        )

        self.assertTrue(loan.reference_no)
        self.assertTrue(loan.reference_no.startswith('LN-'))


class ExpenseApiTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='expense-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        manager_user = User.objects.create_user(username='expense-manager', password='password123')
        self.manager = Employee.objects.create(user=manager_user, role='manager')
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_admin_can_record_expense_and_dashboard_total_updates(self):
        response = self.client.post('/api/expenses/', {
            'date': timezone.localdate().isoformat(),
            'category': 'utilities',
            'description': 'Office electricity',
            'amount': '3250.00',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['recorded_by'], self.admin.id)
        summary = self.client.get('/api/dashboard/summary/')
        self.assertEqual(summary.data['total_company_expenses'], 3250.0)

    def test_manager_cannot_read_or_record_company_expenses(self):
        self.client.force_authenticate(self.manager.user)

        self.assertEqual(self.client.get('/api/expenses/').status_code, 200)
        self.assertEqual(self.client.post('/api/expenses/', {
            'date': timezone.localdate().isoformat(),
            'category': 'rent',
            'description': 'Office rent',
            'amount': '100.00',
        }, format='json').status_code, 403)

class PaymentIntegrityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='admin', password='adminpass')
        Employee.objects.create(user=self.user, role='admin')
        self.customer = Customer.objects.create(name='Payment Test Customer')
        self.loan = Loan.objects.create(
            reference_no='PAY-1001',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date='2026-01-01',
            frequency='monthly',
        )
        self.installment = self.loan.generate_installments()[0]
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def payment_payload(self, **overrides):
        payload = {
            'loan': self.loan.id,
            'customer': self.customer.id,
            'installment': self.installment.id,
            'amount_principal': '25.00',
            'amount_interest': '10.00',
            'amount_other': '0.00',
        }
        payload.update(overrides)
        return payload

    def test_valid_partial_payment_updates_balance_and_creates_receipt(self):
        response = self.client.post('/api/payments/', self.payment_payload(), format='json')

        self.assertEqual(response.status_code, 201)
        self.assertRegex(response.data['receipt_no'], r'^RCT-\d{8}-\d{6}$')
        self.assertEqual(Payment.objects.count(), 1)
        self.installment.refresh_from_db()
        self.assertEqual(self.installment.paid_principal, Decimal('25.00'))
        self.assertEqual(self.installment.paid_interest, Decimal('10.00'))
        self.assertEqual(self.installment.status, 'partial')

    def test_overpayment_is_rejected_without_creating_receipt_or_changing_balance(self):
        response = self.client.post(
            '/api/payments/',
            self.payment_payload(amount_principal='101.00', amount_interest='0.00'),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Payment.objects.count(), 0)
        self.installment.refresh_from_db()
        self.assertEqual(self.installment.paid_principal, Decimal('0.00'))

    def test_negative_payment_is_rejected(self):
        response = self.client.post(
            '/api/payments/',
            self.payment_payload(amount_principal='-1.00'),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Payment.objects.count(), 0)

    def test_customer_must_match_loan(self):
        other_customer = Customer.objects.create(name='Wrong Customer')
        response = self.client.post(
            '/api/payments/',
            self.payment_payload(customer=other_customer.id),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Payment.objects.count(), 0)

    def test_admin_can_correct_payment_and_installment_balance_is_recalculated(self):
        create_response = self.client.post('/api/payments/', self.payment_payload(), format='json')
        receipt_no = create_response.data['receipt_no']

        response = self.client.patch(f"/api/payments/{create_response.data['id']}/", {
            'amount_principal': '10.00',
            'amount_interest': '5.00',
            'notes': 'Corrected collection entry',
        }, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['receipt_no'], receipt_no)
        self.assertEqual(response.data['loan'], self.loan.id)
        self.assertEqual(Decimal(response.data['amount_principal']), Decimal('10.00'))
        self.installment.refresh_from_db()
        self.assertEqual(self.installment.paid_principal, Decimal('10.00'))
        self.assertEqual(self.installment.paid_interest, Decimal('5.00'))
        self.assertEqual(self.installment.status, 'partial')

    def test_over_limit_correction_is_rejected_without_changing_payment_or_balance(self):
        create_response = self.client.post('/api/payments/', self.payment_payload(), format='json')
        payment_id = create_response.data['id']

        response = self.client.patch(f'/api/payments/{payment_id}/', {'amount_principal': '101.00'}, format='json')

        self.assertEqual(response.status_code, 400)
        payment = Payment.objects.get(pk=payment_id)
        self.assertEqual(payment.amount_principal, Decimal('25.00'))
        self.installment.refresh_from_db()
        self.assertEqual(self.installment.paid_principal, Decimal('25.00'))

    def test_collector_can_only_view_and_correct_own_payment_records(self):
        collector_user = User.objects.create_user(username='payment-owner', password='password123')
        collector = Employee.objects.create(user=collector_user, role='collector')
        owned_payment = Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            installment=self.installment,
            collector=collector,
            amount_principal=Decimal('10.00'),
            amount_interest=Decimal('5.00'),
        )
        other_payment = Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            installment=self.installment,
            amount_principal=Decimal('5.00'),
            amount_interest=Decimal('2.00'),
        )
        collector_client = APIClient()
        collector_client.force_authenticate(collector_user)

        self.assertEqual([row['id'] for row in collector_client.get('/api/payments/').data], [owned_payment.id])
        owned_response = collector_client.patch(f'/api/payments/{owned_payment.id}/', {'notes': 'Corrected note'}, format='json')
        other_response = collector_client.patch(f'/api/payments/{other_payment.id}/', {'notes': 'Should not change'}, format='json')
        self.assertEqual(owned_response.status_code, 200)
        self.assertEqual(other_response.status_code, 404)


class CompletedLoansTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='completed-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        self.customer = Customer.objects.create(name='Completed Borrower', phone='0771112233')
        self.completed_loan = Loan.objects.create(
            reference_no='COMPLETED-001',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date=timezone.localdate(),
            frequency='daily',
            created_by=self.admin,
        )
        self.completed_installment = self.completed_loan.generate_installments()[0]
        self.open_loan = Loan.objects.create(
            reference_no='OPEN-001',
            customer=self.customer,
            principal_amount=Decimal('200.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=2,
            start_date=timezone.localdate(),
            frequency='weekly',
            created_by=self.admin,
        )
        self.open_loan.generate_installments()
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_only_fully_paid_loans_appear_with_receipt_history(self):
        payment_response = self.client.post('/api/payments/', {
            'loan': self.completed_loan.id,
            'customer': self.customer.id,
            'installment': self.completed_installment.id,
            'amount_principal': '100.00',
            'amount_interest': '10.00',
        }, format='json')
        self.assertEqual(payment_response.status_code, 201)

        response = self.client.get('/api/completed-loans/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        completed = response.data['results'][0]
        self.assertEqual(completed['reference_no'], self.completed_loan.reference_no)
        self.assertEqual(completed['customer_name'], self.customer.name)
        self.assertEqual(Decimal(str(completed['total_paid'])), Decimal('110.00'))
        self.assertEqual(len(completed['payments']), 1)
        self.assertEqual(response.data['results'][0]['receipt_count'], 1)

    def test_collector_requires_completed_loans_page_permission(self):
        collector_user = User.objects.create_user(username='completed-collector', password='password123')
        Employee.objects.create(user=collector_user, role='collector', page_permissions=['payments'])
        self.client.force_authenticate(collector_user)
        self.assertEqual(self.client.get('/api/completed-loans/').status_code, 403)

        employee = Employee.objects.get(user=collector_user)
        employee.page_permissions = ['payments', 'completed-payments']
        employee.save(update_fields=['page_permissions'])
        self.assertEqual(self.client.get('/api/completed-loans/').status_code, 200)


class CollectionReminderAndReportTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='report-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        collector_user = User.objects.create_user(username='collector-one', password='password123')
        self.collector = Employee.objects.create(user=collector_user, role='collector')
        self.customer = Customer.objects.create(
            name='Collection Customer',
            phone='0771234567',
            address='Main Street',
        )
        self.loan = Loan.objects.create(
            reference_no='COLLECT-1001',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=2,
            start_date=timezone.localdate(),
            frequency='weekly',
            created_by=self.admin,
        )
        self.installment = self.loan.generate_installments()[0]
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_loan_includes_next_collection_reminder(self):
        response = self.client.get('/api/loans/')

        self.assertEqual(response.status_code, 200)
        loan_data = response.data[0]
        self.assertEqual(loan_data['next_collection_date'], self.installment.due_date)
        self.assertEqual(Decimal(str(loan_data['next_collection_amount'])), self.installment.total_due)

    def test_daily_assignment_report_includes_customer_and_due_amount(self):
        CollectionAssignment.objects.create(
            collector=self.collector,
            date=timezone.localdate(),
            loan=self.loan,
            installment=self.installment,
        )

        response = self.client.get('/api/assignments/', {'date': timezone.localdate().isoformat()})

        self.assertEqual(response.status_code, 200)
        assignment_data = response.data[0]
        self.assertEqual(assignment_data['customer_name'], self.customer.name)
        self.assertEqual(assignment_data['customer_phone'], self.customer.phone)
        self.assertEqual(assignment_data['installment_due_date'], self.installment.due_date)
        self.assertEqual(Decimal(str(assignment_data['amount_due'])), self.installment.total_due)

    def test_daily_collections_include_due_installments_without_assignments(self):
        self.client.force_authenticate(self.collector.user)

        response = self.client.get('/api/collections/due/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 1)
        collection = response.data['results'][0]
        self.assertEqual(collection['customer_name'], self.customer.name)
        self.assertEqual(collection['loan_reference'], self.loan.reference_no)
        self.assertEqual(Decimal(str(collection['amount_due'])), self.installment.total_due)

    def test_collector_report_honors_existing_daily_assignment(self):
        other_user = User.objects.create_user(username='collector-two', password='password123')
        other_collector = Employee.objects.create(user=other_user, role='collector')
        CollectionAssignment.objects.create(
            collector=other_collector,
            date=timezone.localdate(),
            loan=self.loan,
            installment=self.installment,
        )

        self.client.force_authenticate(self.collector.user)
        collector_response = self.client.get('/api/collections/due/')
        self.assertEqual(collector_response.data['results'], [])

        self.client.force_authenticate(self.admin.user)
        admin_response = self.client.get('/api/collections/due/')
        self.assertEqual(len(admin_response.data['results']), 1)
        self.assertEqual(admin_response.data['results'][0]['assigned_collector_name'], other_user.username)

    def test_schedule_calculates_daily_weekly_and_monthly_dates(self):
        expected_dates = {
            'daily': ['2026-01-31', '2026-02-01'],
            'weekly': ['2026-01-31', '2026-02-07'],
            'monthly': ['2026-01-31', '2026-02-28'],
        }

        for frequency, dates in expected_dates.items():
            with self.subTest(frequency=frequency):
                loan = Loan.objects.create(
                    reference_no=f'SCHEDULE-{frequency}',
                    customer=self.customer,
                    principal_amount=Decimal('100.00'),
                    interest_rate_percent=Decimal('10.00'),
                    total_installments=2,
                    start_date='2026-01-31',
                    frequency=frequency,
                    created_by=self.admin,
                )

                installments = loan.generate_installments()

                self.assertEqual([item.due_date.isoformat() for item in installments], dates)

    def test_flat_interest_is_divided_across_installments(self):
        loan = Loan.objects.create(
            reference_no='FLAT-INTEREST-100',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=4,
            start_date='2026-01-31',
            frequency='monthly',
            created_by=self.admin,
        )

        installments = loan.generate_installments()

        self.assertEqual(sum((item.principal_due for item in installments), Decimal('0.00')), Decimal('100.00'))
        self.assertEqual(sum((item.interest_due for item in installments), Decimal('0.00')), Decimal('10.00'))
        self.assertTrue(all(item.principal_due == Decimal('25.00') for item in installments))
        self.assertTrue(all(item.interest_due == Decimal('2.50') for item in installments))

    def test_collector_can_collect_due_installment_from_daily_report(self):
        self.client.force_authenticate(self.collector.user)

        response = self.client.post('/api/payments/', {
            'loan': self.loan.id,
            'customer': self.customer.id,
            'installment': self.installment.id,
            'amount_principal': str(self.installment.principal_due),
            'amount_interest': str(self.installment.interest_due),
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Payment.objects.get(pk=response.data['id']).collector, self.collector)
        self.installment.refresh_from_db()
        self.assertEqual(self.installment.status, 'paid')


class LoanApprovalTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='loan-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        manager_user = User.objects.create_user(username='loan-manager', password='password123')
        self.manager = Employee.objects.create(user=manager_user, role='manager')
        self.customer = Customer.objects.create(name='Approval Customer')
        self.client = APIClient()

    def test_manager_loan_requires_admin_approval(self):
        self.client.force_authenticate(self.manager.user)
        response = self.client.post('/api/loans/', {
            'customer': self.customer.id,
            'principal_amount': '1000.00',
            'interest_rate_percent': '10.00',
            'total_installments': 2,
            'start_date': timezone.localdate().isoformat(),
            'frequency': 'weekly',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'pending_approval')
        loan_id = response.data['id']

        self.client.force_authenticate(self.manager.user)
        status_response = self.client.patch(f'/api/loans/{loan_id}/', {'status': 'active'}, format='json')
        self.assertEqual(status_response.status_code, 403)
        forbidden_response = self.client.post(f'/api/loans/{loan_id}/approve/')
        self.assertEqual(forbidden_response.status_code, 403)

        self.client.force_authenticate(self.admin.user)
        approval_response = self.client.post(f'/api/loans/{loan_id}/approve/')
        self.assertEqual(approval_response.status_code, 200)
        self.assertEqual(approval_response.data['status'], 'active')
        loan = Loan.objects.get(pk=loan_id)
        self.assertEqual(loan.approved_by, self.admin)
        self.assertIsNotNone(loan.approved_at)


class LoanRemovalTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='loan-delete-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        manager_user = User.objects.create_user(username='loan-delete-manager', password='password123')
        self.manager = Employee.objects.create(user=manager_user, role='manager')
        self.customer = Customer.objects.create(name='Loan Removal Customer')
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def create_loan(self, reference_no):
        loan = Loan.objects.create(
            reference_no=reference_no,
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date=timezone.localdate(),
            frequency='daily',
            created_by=self.admin,
        )
        return loan, loan.generate_installments()[0]

    def test_selected_delete_removes_related_records_but_keeps_customer_and_other_loans(self):
        selected_loan, installment = self.create_loan('DELETE-SELECTED-1')
        other_loan, _ = self.create_loan('DELETE-KEEP-1')
        collector_user = User.objects.create_user(username='delete-route-collector', password='password123')
        collector = Employee.objects.create(user=collector_user, role='collector')
        Payment.objects.create(loan=selected_loan, customer=self.customer, installment=installment, amount_principal='10.00', amount_interest='1.00')
        CollectionAssignment.objects.create(collector=collector, date=timezone.localdate(), loan=selected_loan, installment=installment)
        CollectionFollowUp.objects.create(loan=selected_loan, installment=installment, employee=self.admin, outcome='contacted')

        response = self.client.post('/api/loans/bulk-delete/', {'ids': [selected_loan.id]}, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['deleted_loans'], 1)
        self.assertEqual(response.data['deleted_payments'], 1)
        self.assertEqual(response.data['deleted_assignments'], 1)
        self.assertEqual(response.data['deleted_follow_ups'], 1)
        self.assertFalse(Loan.objects.filter(pk=selected_loan.pk).exists())
        self.assertTrue(Loan.objects.filter(pk=other_loan.pk).exists())
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk).exists())

    def test_reset_all_deletes_every_loan_and_non_admin_is_forbidden(self):
        self.create_loan('DELETE-ALL-1')
        self.create_loan('DELETE-ALL-2')
        self.client.force_authenticate(self.manager.user)
        forbidden = self.client.post('/api/loans/bulk-delete/', {'all': True}, format='json')
        self.assertEqual(forbidden.status_code, 403)

        self.client.force_authenticate(self.admin.user)
        response = self.client.post('/api/loans/bulk-delete/', {'all': True}, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['all'])
        self.assertEqual(response.data['deleted_loans'], 2)
        self.assertEqual(Loan.objects.count(), 0)
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk).exists())


class PortfolioReportTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='report-owner', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        collector_user = User.objects.create_user(username='report-collector', password='password123')
        self.collector = Employee.objects.create(user=collector_user, role='collector')
        self.customer = Customer.objects.create(name='Report Borrower', phone='0771234567')
        self.loan = Loan.objects.create(
            reference_no='REPORT-1001',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=2,
            start_date=timezone.localdate() - timedelta(days=9),
            frequency='weekly',
            created_by=self.admin,
        )
        self.installment = self.loan.generate_installments()[0]
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_portfolio_report_returns_payment_ledger_and_aging_bucket(self):
        Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            collector=self.collector,
            installment=self.installment,
            amount_principal=Decimal('10.00'),
            amount_interest=Decimal('2.00'),
        )

        response = self.client.get('/api/reports/portfolio/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['payment_count'], 1)
        self.assertEqual(Decimal(str(response.data['payment_total'])), Decimal('12.00'))
        self.assertEqual(response.data['payments'][0]['collector'], self.collector.user.username)
        self.assertEqual(response.data['overdue_items'][0]['days_overdue'], 9)
        bucket = next(item for item in response.data['overdue_buckets'] if item['label'] == '8-30 days')
        self.assertEqual(bucket['count'], 1)

    def test_collection_follow_up_is_audited_and_listed_in_report(self):
        response = self.client.post('/api/collection-follow-ups/', {
            'loan': self.loan.id,
            'installment': self.installment.id,
            'outcome': 'promise_to_pay',
            'next_contact_date': timezone.localdate().isoformat(),
            'notes': 'Customer expects to pay tomorrow.',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['employee'], self.admin.id)
        report_response = self.client.get('/api/reports/portfolio/')
        self.assertEqual(report_response.data['follow_ups'][0]['outcome'], 'Promise to pay')
        self.assertEqual(report_response.data['follow_ups'][0]['loan_reference'], self.loan.reference_no)


class CollectorPerformanceTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='performance-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        collector_user = User.objects.create_user(username='route-collector', password='password123')
        self.collector = Employee.objects.create(
            user=collector_user,
            role='collector',
            daily_collection_target=Decimal('500.00'),
        )
        self.customer = Customer.objects.create(name='Route Customer')
        self.loan = Loan.objects.create(
            reference_no='ROUTE-1001',
            customer=self.customer,
            principal_amount=Decimal('200.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=2,
            start_date=timezone.localdate() - timedelta(days=1),
            frequency='daily',
        )
        self.first_installment, self.today_installment = self.loan.generate_installments()
        self.first_installment.paid_principal = Decimal('40.00')
        self.first_installment.paid_interest = Decimal('5.00')
        self.first_installment.status = 'partial'
        self.first_installment.save()
        Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            collector=self.collector,
            installment=self.first_installment,
            amount_principal=Decimal('40.00'),
            amount_interest=Decimal('5.00'),
        )
        CollectionAssignment.objects.create(
            collector=self.collector,
            date=timezone.localdate() - timedelta(days=1),
            loan=self.loan,
            installment=self.first_installment,
            status='pending',
        )
        CollectionAssignment.objects.create(
            collector=self.collector,
            date=timezone.localdate(),
            loan=self.loan,
            installment=self.today_installment,
            status='collected',
        )
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_collector_performance_summarizes_payments_routes_and_overdue(self):
        today = timezone.localdate()
        response = self.client.get('/api/reports/collector-performance/', {
            'collector_id': self.collector.id,
            'start_date': (today - timedelta(days=1)).isoformat(),
            'end_date': today.isoformat(),
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['collector']['id'], self.collector.id)
        self.assertEqual(response.data['payment_count'], 1)
        self.assertEqual(Decimal(str(response.data['total_collected'])), Decimal('45.00'))
        self.assertEqual(response.data['assignments'], {'pending': 1, 'collected': 1, 'skipped': 0})
        self.assertEqual(response.data['overdue_count'], 1)
        self.assertEqual(Decimal(str(response.data['overdue_amount'])), Decimal('65.00'))
        self.assertEqual(len(response.data['daily_activity']), 2)

    def test_collector_cannot_view_team_performance_endpoint(self):
        self.client.force_authenticate(self.collector.user)

        response = self.client.get('/api/reports/collector-performance/', {'collector_id': self.collector.id})

        self.assertEqual(response.status_code, 403)


class CashReconciliationTests(TestCase):
    def setUp(self):
        collector_user = User.objects.create_user(username='cash-collector', password='password123')
        self.collector = Employee.objects.create(user=collector_user, role='collector')
        self.customer = Customer.objects.create(name='Cash Close Customer')
        self.loan = Loan.objects.create(
            reference_no='CASH-1001',
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date=timezone.localdate(),
            frequency='daily',
        )
        self.installment = self.loan.generate_installments()[0]
        Payment.objects.create(
            loan=self.loan,
            customer=self.customer,
            collector=self.collector,
            installment=self.installment,
            amount_principal=Decimal('50.00'),
            amount_interest=Decimal('10.00'),
        )
        self.client = APIClient()
        self.client.force_authenticate(collector_user)

    def test_collector_submits_cash_close_and_variance_is_calculated(self):
        submit_response = self.client.post('/api/cash-reconciliation/', {
            'declared_amount': '65.00',
            'notes': 'One cash shortage to review',
        }, format='json')

        self.assertEqual(submit_response.status_code, 201)
        summary_response = self.client.get('/api/cash-reconciliation/')
        self.assertEqual(summary_response.status_code, 200)
        collector_row = summary_response.data['results'][0]
        self.assertEqual(Decimal(str(collector_row['recorded_collections'])), Decimal('60.00'))
        self.assertEqual(Decimal(str(collector_row['declared_amount'])), Decimal('65.00'))
        self.assertEqual(Decimal(str(collector_row['variance'])), Decimal('5.00'))


class StaffAccountAccessTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='account-admin', password='password123')
        Employee.objects.create(user=admin_user, role='admin')
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_admin_can_create_update_and_deactivate_collector_login(self):
        create_response = self.client.post('/api/employees/', {
            'username': 'mobile-collector',
            'password': 'firstpass123',
            'role': 'collector',
            'phone': '0770001234',
            'daily_collection_target': '5000.00',
            'is_active': True,
        }, format='json')

        self.assertEqual(create_response.status_code, 201)
        employee_id = create_response.data['id']
        login_response = self.client.post('/api/token/', {
            'username': 'mobile-collector',
            'password': 'firstpass123',
        }, format='json')
        self.assertEqual(login_response.status_code, 200)

        update_response = self.client.patch(f'/api/employees/{employee_id}/', {
            'password': 'changedpass123',
        }, format='json')
        self.assertEqual(update_response.status_code, 200)
        reset_login_response = self.client.post('/api/token/', {
            'username': 'mobile-collector',
            'password': 'changedpass123',
        }, format='json')
        self.assertEqual(reset_login_response.status_code, 200)

        deactivate_response = self.client.patch(f'/api/employees/{employee_id}/', {
            'is_active': False,
        }, format='json')
        self.assertEqual(deactivate_response.status_code, 200)
        inactive_login_response = self.client.post('/api/token/', {
            'username': 'mobile-collector',
            'password': 'changedpass123',
        }, format='json')
        self.assertEqual(inactive_login_response.status_code, 401)

    def test_collector_with_assignments_cannot_be_permanently_removed(self):
        collector_user = User.objects.create_user(username='collector-with-history', password='password123')
        collector = Employee.objects.create(user=collector_user, role='collector')
        customer = Customer.objects.create(name='Collector History Customer')
        loan = Loan.objects.create(
            reference_no='COLLECTOR-DELETE-GUARD',
            customer=customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date=timezone.localdate(),
            frequency='daily',
        )
        installment = loan.generate_installments()[0]
        CollectionAssignment.objects.create(
            collector=collector,
            date=timezone.localdate(),
            loan=loan,
            installment=installment,
        )

        response = self.client.delete(f'/api/employees/{collector.id}/')

        self.assertEqual(response.status_code, 400)
        self.assertTrue(Employee.objects.filter(pk=collector.id).exists())
        self.assertTrue(User.objects.filter(pk=collector_user.id).exists())

    def test_collector_without_history_can_be_permanently_removed(self):
        collector_user = User.objects.create_user(username='collector-no-history', password='password123')
        collector = Employee.objects.create(user=collector_user, role='collector')

        response = self.client.delete(f'/api/employees/{collector.id}/')

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Employee.objects.filter(pk=collector.id).exists())
        self.assertFalse(User.objects.filter(pk=collector_user.id).exists())

    def test_regular_authenticated_user_cannot_record_payment(self):
        customer = Customer.objects.create(name='Restricted Payment Customer')
        loan = Loan.objects.create(
            reference_no='RESTRICTED-PAYMENT-1',
            customer=customer,
            principal_amount=Decimal('100.00'),
            interest_rate_percent=Decimal('10.00'),
            total_installments=1,
            start_date=timezone.localdate(),
            frequency='daily',
        )
        installment = loan.generate_installments()[0]
        regular_user = User.objects.create_user(username='regular-user', password='password123')
        self.client.force_authenticate(regular_user)

        response = self.client.post('/api/payments/', {
            'loan': loan.id,
            'customer': customer.id,
            'installment': installment.id,
            'amount_principal': '10.00',
            'amount_interest': '1.00',
        }, format='json')

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Payment.objects.count(), 0)


class EmployeePagePermissionTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='permissions-admin', password='password123')
        self.admin = Employee.objects.create(user=admin_user, role='admin')
        collector_user = User.objects.create_user(username='limited-collector', password='password123')
        self.collector = Employee.objects.create(
            user=collector_user,
            role='collector',
            page_permissions=['dashboard', 'payments'],
        )
        self.client = APIClient()
        self.client.force_authenticate(collector_user)

    def test_collector_can_use_granted_pages_and_is_denied_ungranted_api_pages(self):
        self.assertEqual(self.client.get('/api/profile/').status_code, 200)
        self.assertEqual(self.client.get('/api/dashboard/summary/').status_code, 200)
        self.assertEqual(self.client.get('/api/payments/').status_code, 200)
        self.assertEqual(self.client.get('/api/customers/').status_code, 200)
        self.assertEqual(self.client.get('/api/reports/portfolio/').status_code, 403)
        self.assertEqual(self.client.get('/api/employees/').status_code, 403)
        self.assertEqual(self.client.get('/api/audit-logs/').status_code, 403)
        self.assertEqual(self.client.post('/api/system-settings/', {'company_name': 'Restricted'}, format='json').status_code, 403)

    def test_collector_cannot_change_their_own_permissions(self):
        response = self.client.patch(
            f'/api/employees/{self.collector.id}/',
            {'page_permissions': ['dashboard', 'reports']},
            format='json',
        )

        self.assertEqual(response.status_code, 403)
        self.collector.refresh_from_db()
        self.assertEqual(self.collector.page_permissions, ['dashboard', 'payments'])

    def test_loan_list_permission_grants_loan_reads_only(self):
        self.collector.page_permissions = ['loan-list']
        self.collector.save(update_fields=['page_permissions'])

        self.assertEqual(self.client.get('/api/loans/').status_code, 200)
        self.assertEqual(self.client.get('/api/customers/').status_code, 403)

    def test_admin_can_save_collector_page_permissions(self):
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin.user)

        response = admin_client.patch(
            f'/api/employees/{self.collector.id}/',
            {'page_permissions': ['dashboard', 'assignments']},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.collector.refresh_from_db()
        self.assertEqual(self.collector.page_permissions, ['dashboard', 'assignments'])


class AdminBackupTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_user(username='backup-admin', password='password123')
        Employee.objects.create(user=admin_user, role='admin')
        self.client = APIClient()
        self.client.force_authenticate(admin_user)

    def test_range_backup_zip_contains_json_excel_pdf_and_csv(self):
        Customer.objects.create(name='Backup Range Customer', phone='0771234567')

        response = self.client.get('/api/admin-backups/export/', {
            'scope': 'range',
            'start_date': timezone.localdate().isoformat(),
            'end_date': timezone.localdate().isoformat(),
            'file_format': 'zip',
        })

        self.assertEqual(response.status_code, 200, getattr(response, 'data', response.content[:500]))
        with zipfile.ZipFile(BytesIO(response.content)) as archive:
            names = archive.namelist()
            self.assertIn('backup.json', names)
            self.assertIn('backup.xlsx', names)
            self.assertIn('summary.pdf', names)
            self.assertIn('csv/customers.csv', names)
            self.assertIn('csv/expenses.csv', names)
            manifest = json.loads(archive.read('manifest.json'))
            self.assertEqual(manifest['scope'], 'range')
            self.assertIn('Expenses', manifest['record_counts'])

        restore_response = self.client.post(
            '/api/admin-backups/restore/',
            {'backup_file': SimpleUploadedFile('range-backup.zip', response.content, content_type='application/zip')},
            format='multipart',
        )
        self.assertEqual(restore_response.status_code, 200)

    def test_admin_can_download_json_excel_and_pdf_formats(self):
        expected_types = {
            'json': 'application/json',
            'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'pdf': 'application/pdf',
        }
        for file_format, content_type in expected_types.items():
            with self.subTest(file_format=file_format):
                response = self.client.get('/api/admin-backups/export/', {'file_format': file_format})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], content_type)

    def test_restore_inserts_missing_fixture_records_and_skips_existing(self):
        existing = Customer.objects.create(name='Keep Existing Record')
        missing = Customer.objects.create(name='Restore This Record')
        fixture = serializers.serialize('json', [existing, missing]).encode('utf-8')
        missing_id = missing.pk
        missing.delete()
        existing.name = 'Changed After Backup'
        existing.save()
        upload = SimpleUploadedFile('backup.json', fixture, content_type='application/json')

        response = self.client.post('/api/admin-backups/restore/', {'backup_file': upload}, format='multipart')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['inserted'], 1)
        self.assertEqual(response.data['skipped'], 1)
        self.assertTrue(Customer.objects.filter(pk=missing_id, name='Restore This Record').exists())
        existing.refresh_from_db()
        self.assertEqual(existing.name, 'Changed After Backup')

    def test_backup_endpoints_are_admin_only(self):
        collector_user = User.objects.create_user(username='backup-collector', password='password123')
        Employee.objects.create(user=collector_user, role='collector')
        self.client.force_authenticate(collector_user)

        export_response = self.client.get('/api/admin-backups/export/')
        restore_response = self.client.post('/api/admin-backups/restore/', {}, format='multipart')

        self.assertEqual(export_response.status_code, 403)
        self.assertEqual(restore_response.status_code, 403)

    def test_restore_rejects_invalid_archive(self):
        upload = SimpleUploadedFile('broken.zip', b'not a zip file', content_type='application/zip')

        response = self.client.post('/api/admin-backups/restore/', {'backup_file': upload}, format='multipart')

        self.assertEqual(response.status_code, 400)
        self.assertIn('invalid', response.data['backup_file'].lower())

    def test_zip_backup_restores_customer_document_files(self):
        temporary_media = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_media.cleanup)
        media_override = override_settings(MEDIA_ROOT=temporary_media.name)
        media_override.enable()
        self.addCleanup(media_override.disable)
        customer = Customer.objects.create(name='Document Backup Customer')
        customer.identity_document.save('identity.pdf', ContentFile(b'test customer identity file'), save=True)
        stored_path = customer.identity_document.name

        backup_response = self.client.get('/api/admin-backups/export/', {'file_format': 'zip'})

        self.assertEqual(backup_response.status_code, 200)
        with zipfile.ZipFile(BytesIO(backup_response.content)) as archive:
            self.assertIn(f'media/{stored_path}', archive.namelist())
        default_storage.delete(stored_path)
        upload = SimpleUploadedFile('customer-backup.zip', backup_response.content, content_type='application/zip')

        restore_response = self.client.post('/api/admin-backups/restore/', {'backup_file': upload}, format='multipart')

        self.assertEqual(restore_response.status_code, 200)
        self.assertEqual(restore_response.data['media_restored'], 1)
        self.assertTrue(default_storage.exists(stored_path))
