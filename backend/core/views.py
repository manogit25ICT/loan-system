import io
from rest_framework import viewsets, status, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.http import HttpResponse
from .models import Customer, Loan, Installment, Payment, Employee, CollectionAssignment, CashReconciliation, CollectionFollowUp, Expense, AuditLog, SystemSettings, default_employee_pages
from django.db.models import Sum, F, OuterRef, Q, Subquery, Count, Max
from django.db import transaction
from django.db.models.functions import Coalesce
from .serializers import (
    CustomerSerializer, LoanSerializer, InstallmentSerializer, PaymentSerializer,
    CollectionAssignmentSerializer, CollectionFollowUpSerializer, DailyCollectionSerializer, EmployeeSerializer, ExpenseSerializer,
    ProfileSerializer, AuditLogSerializer, SystemSettingsSerializer
)
from django.contrib.auth.models import User
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import status as drf_status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from .backup_utils import MAX_BACKUP_BYTES, create_backup, restore_backup


def get_employee_role(user):
    employee = Employee.objects.filter(user=user).first()
    if employee:
        return employee.role
    return 'admin' if user.is_superuser else 'user'


def require_role(user, allowed_roles):
    role = get_employee_role(user)
    if user.is_superuser:
        return True
    return role in allowed_roles


def log_audit(user, action, model=None, model_id=None, details=None):
    AuditLog.objects.create(
        user=user,
        action=action,
        model=model,
        model_id=str(model_id) if model_id is not None else None,
        details=details,
    )


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related('user').order_by('-timestamp')
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser or get_employee_role(self.request.user) == 'admin':
            return qs
        return qs.filter(user=self.request.user)


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all().order_by('-created_at')
    serializer_class = CustomerSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        if not require_role(self.request.user, ['admin']):
            queryset = queryset.filter(is_active=True)
        query = self.request.query_params.get('search', '').strip()
        if query:
            queryset = queryset.filter(
                Q(customer_id__icontains=query) |
                Q(name__icontains=query) |
                Q(nic__icontains=query) |
                Q(phone__icontains=query) |
                Q(whatsapp_number__icontains=query)
            )
        return queryset

    @action(detail=True, methods=['get'], url_path='financial-summary')
    def financial_summary(self, request, pk=None):
        customer = self.get_object()
        loans = Loan.objects.filter(customer=customer).order_by('-created_at')
        installments = Installment.objects.filter(loan__customer=customer).exclude(status='paid')
        outstanding = installments.aggregate(
            principal=Coalesce(Sum('principal_due') - Sum('paid_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('interest_due') - Sum('paid_interest'), Decimal('0.00')),
        )
        overdue = installments.filter(due_date__lt=timezone.localdate())
        overdue_totals = overdue.aggregate(
            principal=Coalesce(Sum('principal_due') - Sum('paid_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('interest_due') - Sum('paid_interest'), Decimal('0.00')),
        )
        return Response({
            'active_loans': LoanSerializer(loans.filter(status='active'), many=True).data,
            'previous_loans': LoanSerializer(loans.exclude(status__in=['active', 'pending_approval']), many=True).data,
            'pending_loans': LoanSerializer(loans.filter(status='pending_approval'), many=True).data,
            'payments': PaymentSerializer(
                Payment.objects.filter(customer=customer).select_related('loan', 'installment', 'collector__user').order_by('-payment_date'),
                many=True,
            ).data,
            'principal_outstanding': outstanding['principal'] or Decimal('0.00'),
            'interest_outstanding': outstanding['interest'] or Decimal('0.00'),
            'overdue_installments': overdue.count(),
            'overdue_amount': (overdue_totals['principal'] or Decimal('0.00')) + (overdue_totals['interest'] or Decimal('0.00')),
        })

    def create(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('Only admin or manager can add customers.')
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            obj = Customer.objects.get(pk=response.data['id'])
            log_audit(
                request.user,
                'create_customer',
                'Customer',
                obj.pk,
                f"Created customer {obj.name} ({obj.nic or 'N/A'})"
            )
        return response

    def update(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('Only admin or manager can edit customers.')
        instance = self.get_object()
        before = f"{instance.name} | NIC: {instance.nic or 'N/A'} | Phone: {instance.phone or 'N/A'}"
        response = super().update(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            obj = self.get_object()
            log_audit(
                request.user,
                'update_customer',
                'Customer',
                obj.pk,
                f"Updated customer details for {obj.name}. Before: {before}. After: {obj.name} | NIC: {obj.nic or 'N/A'} | Phone: {obj.phone or 'N/A'}"
            )
        return response

    def destroy(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can delete customers.')
        instance = self.get_object()
        if Loan.objects.filter(customer=instance).exists() or Payment.objects.filter(customer=instance).exists():
            return Response({'detail': 'This customer has loan or payment history. Deactivate the profile instead to preserve financial records.'}, status=status.HTTP_400_BAD_REQUEST)
        log_audit(request.user, 'delete_customer', 'Customer', instance.pk, f"Deleted customer {instance.name} ({instance.nic or 'N/A'})")
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can deactivate customers.')
        customer = self.get_object()
        customer.is_active = False
        customer.save(update_fields=['is_active'])
        log_audit(request.user, 'deactivate_customer', 'Customer', customer.pk, f'Deactivated customer {customer.customer_id}')
        return Response(self.get_serializer(customer).data)

    @action(detail=True, methods=['post'])
    def reactivate(self, request, pk=None):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can reactivate customers.')
        customer = self.get_object()
        customer.is_active = True
        customer.save(update_fields=['is_active'])
        log_audit(request.user, 'reactivate_customer', 'Customer', customer.pk, f'Reactivated customer {customer.customer_id}')
        return Response(self.get_serializer(customer).data)


class LoanViewSet(viewsets.ModelViewSet):
    queryset = Loan.objects.all().order_by('-created_at')
    serializer_class = LoanSerializer

    @action(detail=True, methods=['get'])
    def installments(self, request, pk=None):
        loan = self.get_object()
        qs = loan.installments.all()
        serializer = InstallmentSerializer(qs, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('Only admin or manager can create loans.')
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            obj = Loan.objects.get(pk=response.data['id'])
            log_audit(request.user, 'create_loan', 'Loan', obj.pk, f"Created loan {obj.reference_no} for {obj.customer.name}")
        return response

    def perform_create(self, serializer):
        employee = Employee.objects.filter(user=self.request.user).first()
        status_value = 'pending_approval' if employee and employee.role == 'manager' else 'active'
        serializer.save(created_by=employee, status=status_value)

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only an admin can approve loans.')
        loan = self.get_object()
        if loan.status != 'pending_approval':
            return Response({'detail': 'Only pending loans can be approved.'}, status=status.HTTP_400_BAD_REQUEST)

        loan.status = 'active'
        loan.approved_by = Employee.objects.filter(user=request.user).first()
        loan.approved_at = timezone.now()
        loan.save(update_fields=['status', 'approved_by', 'approved_at'])
        log_audit(request.user, 'approve_loan', 'Loan', loan.pk, f'Approved loan {loan.reference_no}')
        return Response(self.get_serializer(loan).data)

    def update(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('Only admin or manager can update loans.')
        if not require_role(request.user, ['admin']) and 'status' in request.data:
            raise PermissionDenied('Only an admin can change a loan status.')
        instance = self.get_object()
        response = super().update(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            obj = self.get_object()
            log_audit(request.user, 'update_loan', 'Loan', obj.pk, f"Updated loan {obj.reference_no} status={obj.status}")
        return response

    def destroy(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can delete loans.')
        instance = self.get_object()
        log_audit(request.user, 'delete_loan', 'Loan', instance.pk, f"Deleted loan {instance.reference_no} for {instance.customer.name}")
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=['post'], url_path='bulk-delete')
    def bulk_delete(self, request):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admins can remove loans.')

        delete_all = request.data.get('all') is True
        loan_ids = request.data.get('ids', [])
        if delete_all:
            loans = Loan.objects.all()
        else:
            if not isinstance(loan_ids, list) or not loan_ids:
                return Response({'detail': 'Select one or more loans, or choose reset all.'}, status=status.HTTP_400_BAD_REQUEST)
            loans = Loan.objects.filter(pk__in=loan_ids)
            if loans.count() != len(set(loan_ids)):
                return Response({'detail': 'One or more selected loans no longer exist. Refresh and try again.'}, status=status.HTTP_400_BAD_REQUEST)

        loan_count = loans.count()
        if not loan_count:
            return Response({'detail': 'There are no loans to remove.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            payment_count = Payment.objects.filter(loan__in=loans).count()
            installment_count = Installment.objects.filter(loan__in=loans).count()
            assignment_count = CollectionAssignment.objects.filter(loan__in=loans).count()
            follow_up_count = CollectionFollowUp.objects.filter(loan__in=loans).count()
            deleted_ids = list(loans.values_list('pk', flat=True))
            loans.delete()
            log_audit(
                request.user,
                'reset_all_loans' if delete_all else 'bulk_delete_loans',
                'Loan',
                None,
                f"Removed {loan_count} loans and related records: {payment_count} payments, {installment_count} installments, {assignment_count} assignments, {follow_up_count} follow-ups. All loans: {delete_all}.",
            )

        return Response({
            'deleted_loans': loan_count,
            'deleted_payments': payment_count,
            'deleted_installments': installment_count,
            'deleted_assignments': assignment_count,
            'deleted_follow_ups': follow_up_count,
            'all': delete_all,
            'deleted_ids': deleted_ids,
        })

    @action(detail=True, methods=['get'])
    def installments(self, request, pk=None):
        loan = self.get_object()
        qs = loan.installments.all()
        serializer = InstallmentSerializer(qs, many=True)
        return Response(serializer.data)


class InstallmentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Installment.objects.all().order_by('due_date')
    serializer_class = InstallmentSerializer


class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.all().order_by('-payment_date')
    serializer_class = PaymentSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        employee = Employee.objects.filter(user=self.request.user, role='collector', is_active=True).first()
        if employee:
            return queryset.filter(collector=employee)
        return queryset

    def create(self, request, *args, **kwargs):
        employee = Employee.objects.filter(user=request.user, is_active=True).first()
        if not request.user.is_superuser and (not employee or employee.role not in ['admin', 'manager', 'collector']):
            raise PermissionDenied('An active staff login is required to record payments.')
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            loan = serializer.validated_data['loan']
            inst = serializer.validated_data.get('installment')
            if inst:
                inst = Installment.objects.select_for_update().get(pk=inst.pk)
            else:
                inst = loan.installments.select_for_update().filter(
                    status__in=['due', 'overdue', 'partial']
                ).order_by('due_date', 'installment_number').first()

            amount_principal = serializer.validated_data.get('amount_principal', Decimal('0.00'))
            amount_interest = serializer.validated_data.get('amount_interest', Decimal('0.00'))
            if amount_principal or amount_interest:
                if not inst:
                    raise serializers.ValidationError('This loan has no outstanding installment to receive this payment.')
                if inst.loan_id != loan.id:
                    raise serializers.ValidationError({'installment': 'Installment must belong to the selected loan.'})
                principal_balance = inst.principal_due - inst.paid_principal
                interest_balance = inst.interest_due - inst.paid_interest
                if amount_principal > principal_balance:
                    raise serializers.ValidationError({'amount_principal': f'Amount exceeds the installment principal balance of {principal_balance}.'})
                if amount_interest > interest_balance:
                    raise serializers.ValidationError({'amount_interest': f'Amount exceeds the installment interest balance of {interest_balance}.'})

            collector = Employee.objects.filter(
                user=request.user,
                role='collector',
                is_active=True,
            ).first()
            payment = serializer.save(
                installment=inst,
                collector=collector or serializer.validated_data.get('collector'),
            )
            if not payment.receipt_no:
                payment.receipt_no = f"RCT-{timezone.localdate():%Y%m%d}-{payment.pk:06d}"
                payment.save(update_fields=['receipt_no'])
            if inst and (amount_principal or amount_interest):
                inst.paid_interest += amount_interest
                inst.paid_principal += amount_principal
                if inst.total_due <= 0:
                    inst.status = 'paid'
                    inst.paid_at = timezone.now()
                else:
                    inst.status = 'partial'
                inst.save()

            if not loan.installments.filter(status__in=['due', 'overdue', 'partial']).exists():
                loan.status = 'settled'
                loan.save()

            payment_total = payment.amount_principal + payment.amount_interest + payment.amount_other
            log_audit(request.user, 'create_payment', 'Payment', payment.pk, f"Recorded payment {payment.id} for loan {loan.reference_no} total {payment_total}")
            response_serializer = self.get_serializer(payment)
            response_data = response_serializer.data
            headers = self.get_success_headers(response_data)

        return Response(response_data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        employee = Employee.objects.filter(user=request.user, is_active=True).first()
        if not request.user.is_superuser and (not employee or employee.role not in ['admin', 'manager', 'collector']):
            raise PermissionDenied('An active staff login is required to correct payments.')

        payment = self.get_object()
        serializer = self.get_serializer(payment, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            current = Payment.objects.select_for_update().get(pk=payment.pk)
            serializer.instance = current
            old_principal = current.amount_principal
            old_interest = current.amount_interest
            new_principal = serializer.validated_data.get('amount_principal', old_principal)
            new_interest = serializer.validated_data.get('amount_interest', old_interest)
            installment = None

            if current.installment_id:
                installment = Installment.objects.select_for_update().get(pk=current.installment_id)
                principal_limit = installment.principal_due - installment.paid_principal + old_principal
                interest_limit = installment.interest_due - installment.paid_interest + old_interest
                if new_principal > principal_limit:
                    raise serializers.ValidationError({'amount_principal': f'Corrected amount exceeds the remaining principal limit of {principal_limit}.'})
                if new_interest > interest_limit:
                    raise serializers.ValidationError({'amount_interest': f'Corrected amount exceeds the remaining interest limit of {interest_limit}.'})
            elif new_principal or new_interest:
                raise serializers.ValidationError({'installment': 'This payment is not linked to an installment, so principal and interest cannot be corrected.'})

            corrected = serializer.save()
            if installment:
                installment.paid_principal += new_principal - old_principal
                installment.paid_interest += new_interest - old_interest
                if installment.total_due <= 0:
                    installment.status = 'paid'
                    installment.paid_at = installment.paid_at or timezone.now()
                else:
                    installment.status = 'partial' if installment.paid_principal or installment.paid_interest else 'due'
                    installment.paid_at = None
                installment.save(update_fields=['paid_principal', 'paid_interest', 'status', 'paid_at'])

                loan = corrected.loan
                has_open_installments = loan.installments.filter(status__in=['due', 'overdue', 'partial']).exists()
                if not has_open_installments:
                    loan.status = 'settled'
                    loan.save(update_fields=['status'])
                elif loan.status == 'settled':
                    loan.status = 'active'
                    loan.save(update_fields=['status'])

            log_audit(
                request.user,
                'correct_payment',
                'Payment',
                corrected.pk,
                f"Corrected receipt {corrected.receipt_no}: principal {old_principal} to {new_principal}, interest {old_interest} to {new_interest}",
            )
            response_data = self.get_serializer(corrected).data
            headers = self.get_success_headers(response_data)
        return Response(response_data, status=status.HTTP_200_OK, headers=headers)


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.select_related('user').order_by('user__username')
    serializer_class = EmployeeSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser or get_employee_role(self.request.user) == 'admin':
            return queryset
        return queryset.filter(is_active=True)

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            from .serializers import EmployeeCreateSerializer
            return EmployeeCreateSerializer
        return EmployeeSerializer

    def create(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can create collector accounts.')
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            obj = Employee.objects.get(pk=response.data['id'])
            log_audit(request.user, 'create_employee', 'Employee', obj.pk, f"Created employee account {obj.user.username} ({obj.role})")
        return response

    def update(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can update collector accounts.')
        instance = self.get_object()
        response = super().update(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            obj = self.get_object()
            log_audit(request.user, 'update_employee', 'Employee', obj.pk, f"Updated employee account {obj.user.username} ({obj.role})")
        return response

    def destroy(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only admin can delete collector accounts.')
        instance = self.get_object()
        has_history = (
            Payment.objects.filter(collector=instance).exists() or
            CollectionAssignment.objects.filter(collector=instance).exists() or
            CashReconciliation.objects.filter(collector=instance).exists() or
            Expense.objects.filter(recorded_by=instance).exists()
        )
        if has_history:
            return Response({'detail': 'This collector has payment or collection history. Deactivate the login instead to preserve records.'}, status=status.HTTP_400_BAD_REQUEST)
        log_audit(request.user, 'delete_employee', 'Employee', instance.pk, f"Deleted employee account {instance.user.username} ({instance.role})")
        instance.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssignmentViewSet(viewsets.ModelViewSet):
    queryset = CollectionAssignment.objects.all().order_by('-date')
    serializer_class = CollectionAssignmentSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        employee = Employee.objects.filter(user=self.request.user).first()

        if employee and employee.role == 'collector':
            qs = qs.filter(collector=employee)
        elif self.request.query_params.get('collector_id'):
            qs = qs.filter(collector_id=self.request.query_params.get('collector_id'))

        date = self.request.query_params.get('date')
        if date:
            qs = qs.filter(date=date)

        return qs

    def create(self, request, *args, **kwargs):
        employee = Employee.objects.filter(user=request.user).first()
        if employee and employee.role != 'admin':
            return Response({'detail': 'Only admin users can create assignments.'}, status=status.HTTP_403_FORBIDDEN)
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            obj = CollectionAssignment.objects.get(pk=response.data['id'])
            log_audit(request.user, 'create_assignment', 'CollectionAssignment', obj.pk, f"Created assignment for {obj.loan.reference_no} to {obj.collector.user.username}")
        return response

    def perform_update(self, serializer):
        status_value = serializer.validated_data.get('status')
        instance = serializer.instance
        before_status = instance.status if instance else 'unknown'
        if status_value == 'collected':
            serializer.save(collected_at=timezone.now())
        elif status_value in ['pending', 'skipped']:
            serializer.save(collected_at=None)
        else:
            serializer.save()
        updated_instance = serializer.instance
        if updated_instance:
            log_audit(
                self.request.user,
                'update_assignment',
                'CollectionAssignment',
                updated_instance.pk,
                f"Assignment status changed from {before_status} to {updated_instance.status} for {updated_instance.loan.reference_no}"
            )


class DailyCollectionsView(APIView):
    def get(self, request):
        date_param = request.query_params.get('date')
        report_date = parse_date(date_param) if date_param else timezone.localdate()
        if report_date is None:
            return Response({'date': 'Use YYYY-MM-DD format.'}, status=status.HTTP_400_BAD_REQUEST)

        assignments = CollectionAssignment.objects.filter(date=report_date).filter(
            Q(installment_id=OuterRef('pk')) |
            Q(installment__isnull=True, loan_id=OuterRef('loan_id'))
        ).order_by('id')
        installments = Installment.objects.select_related('loan__customer').filter(
            loan__status='active',
            due_date__lte=report_date,
            status__in=['due', 'overdue', 'partial'],
        ).annotate(
            assigned_collector_id=Subquery(assignments.values('collector_id')[:1]),
            assigned_collector_name=Subquery(assignments.values('collector__user__username')[:1]),
        ).order_by('due_date', 'loan__customer__name', 'installment_number')

        employee = Employee.objects.filter(user=request.user, role='collector', is_active=True).first()
        if not employee and not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('An employee account is required to view daily collections.')
        if employee:
            installments = installments.filter(
                Q(assigned_collector_id=employee.id) | Q(assigned_collector_id__isnull=True)
            )

        serializer = DailyCollectionSerializer(
            installments,
            many=True,
            context={'report_date': report_date},
        )
        return Response({'date': report_date, 'results': serializer.data})


class CompletedLoansView(APIView):
    def get(self, request):
        loans = Loan.objects.filter(
            status__in=['active', 'closed', 'settled'],
            total_installments__gt=0,
        ).select_related('customer').annotate(
            open_installment_count=Count(
                'installments',
                filter=Q(installments__status__in=['due', 'overdue', 'partial']),
            ),
            completion_date=Max('installments__paid_at'),
        ).filter(open_installment_count=0).order_by('-completion_date', '-created_at')

        results = []
        for loan in loans:
            payments = loan.payments.select_related('collector__user', 'installment').order_by('-payment_date')
            totals = payments.aggregate(
                principal=Coalesce(Sum('amount_principal'), Decimal('0.00')),
                interest=Coalesce(Sum('amount_interest'), Decimal('0.00')),
                other=Coalesce(Sum('amount_other'), Decimal('0.00')),
            )
            payment_rows = []
            for payment in payments:
                payment_rows.append({
                    'id': payment.pk,
                    'receipt_no': payment.receipt_no or '',
                    'payment_date': payment.payment_date,
                    'installment_number': payment.installment.installment_number if payment.installment else None,
                    'collector': payment.collector.user.username if payment.collector else 'Unassigned',
                    'principal': payment.amount_principal,
                    'interest': payment.amount_interest,
                    'other': payment.amount_other,
                    'total': payment.amount_principal + payment.amount_interest + payment.amount_other,
                })
            results.append({
                'loan_id': loan.pk,
                'customer_id': loan.customer.customer_id,
                'customer_name': loan.customer.name,
                'customer_phone': loan.customer.phone or '',
                'reference_no': loan.reference_no,
                'frequency': loan.frequency,
                'completed_date': loan.completion_date,
                'installment_count': loan.total_installments,
                'principal_amount': loan.principal_amount,
                'principal_paid': totals['principal'],
                'interest_paid': totals['interest'],
                'other_paid': totals['other'],
                'total_paid': (totals['principal'] or Decimal('0.00')) + (totals['interest'] or Decimal('0.00')) + (totals['other'] or Decimal('0.00')),
                'receipt_count': len(payment_rows),
                'payments': payment_rows,
            })
        return Response({'count': len(results), 'results': results})


class PortfolioReportView(APIView):
    def get(self, request):
        today = timezone.localdate()
        start_date = parse_date(request.query_params.get('start_date', ''))
        end_date = parse_date(request.query_params.get('end_date', '')) or today
        if request.query_params.get('start_date') and start_date is None:
            return Response({'start_date': 'Use YYYY-MM-DD format.'}, status=status.HTTP_400_BAD_REQUEST)
        start_date = start_date or end_date.replace(day=1)

        employee = Employee.objects.filter(user=request.user, role='collector', is_active=True).first()
        if not employee and not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('An employee account is required to view portfolio reports.')
        payments = Payment.objects.select_related(
            'loan', 'customer', 'collector__user', 'installment'
        ).filter(payment_date__date__range=(start_date, end_date))
        if employee:
            payments = payments.filter(collector=employee)

        follow_ups = CollectionFollowUp.objects.select_related(
            'loan__customer', 'installment', 'employee__user'
        ).filter(contacted_at__date__range=(start_date, end_date))
        if employee:
            follow_ups = follow_ups.filter(employee=employee)

        payment_rows = []
        collector_totals = {}
        payment_total = Decimal('0.00')
        for payment in payments.order_by('-payment_date'):
            total = payment.amount_principal + payment.amount_interest + payment.amount_other
            payment_total += total
            collector_name = payment.collector.user.username if payment.collector else 'Unassigned'
            collector_totals[collector_name] = collector_totals.get(collector_name, Decimal('0.00')) + total
            payment_rows.append({
                'receipt_no': payment.receipt_no or '',
                'payment_date': timezone.localtime(payment.payment_date).date(),
                'customer': payment.customer.name,
                'customer_phone': payment.customer.phone or '',
                'loan_reference': payment.loan.reference_no,
                'installment_number': payment.installment.installment_number if payment.installment else None,
                'collector': collector_name,
                'principal': payment.amount_principal,
                'interest': payment.amount_interest,
                'other': payment.amount_other,
                'total': total,
            })

        bucket_ranges = [
            ('Due today', 0, 0),
            ('1-7 days', 1, 7),
            ('8-30 days', 8, 30),
            ('31-60 days', 31, 60),
            ('61+ days', 61, None),
        ]
        buckets = {label: {'count': 0, 'amount': Decimal('0.00')} for label, _, _ in bucket_ranges}
        overdue_rows = []
        open_installments = Installment.objects.select_related('loan__customer').filter(
            loan__status='active',
            due_date__lte=end_date,
            status__in=['due', 'overdue', 'partial'],
        ).order_by('due_date', 'loan__customer__name')
        if employee:
            assigned_ids = CollectionAssignment.objects.filter(
                date=end_date, collector=employee
            ).values_list('installment_id', flat=True)
            unassigned_ids = CollectionAssignment.objects.filter(
                date=end_date, installment__isnull=True
            ).values_list('loan_id', flat=True)
            assigned_loans = CollectionAssignment.objects.filter(
                date=end_date, collector=employee, installment__isnull=True
            ).values_list('loan_id', flat=True)
            excluded_ids = CollectionAssignment.objects.filter(
                date=end_date
            ).exclude(collector=employee).values_list('installment_id', flat=True)
            open_installments = open_installments.filter(
                Q(pk__in=assigned_ids) | Q(loan_id__in=assigned_loans) |
                (~Q(pk__in=excluded_ids) & ~Q(loan_id__in=unassigned_ids))
            )

        for installment in open_installments:
            age_days = max((end_date - installment.due_date).days, 0)
            for label, minimum, maximum in bucket_ranges:
                if age_days >= minimum and (maximum is None or age_days <= maximum):
                    buckets[label]['count'] += 1
                    buckets[label]['amount'] += installment.total_due
                    break
            overdue_rows.append({
                'loan_id': installment.loan_id,
                'installment_id': installment.pk,
                'customer': installment.loan.customer.name,
                'phone': installment.loan.customer.phone or '',
                'loan_reference': installment.loan.reference_no,
                'frequency': installment.loan.frequency,
                'due_date': installment.due_date,
                'days_overdue': age_days,
                'installment_number': installment.installment_number,
                'amount_due': installment.total_due,
            })

        return Response({
            'start_date': start_date,
            'end_date': end_date,
            'payment_count': len(payment_rows),
            'payment_total': payment_total,
            'payments': payment_rows,
            'follow_ups': [{
                'id': follow_up.pk,
                'customer': follow_up.loan.customer.name,
                'loan_reference': follow_up.loan.reference_no,
                'installment_number': follow_up.installment.installment_number if follow_up.installment else None,
                'employee': follow_up.employee.user.username if follow_up.employee else 'Unassigned',
                'contacted_at': follow_up.contacted_at,
                'outcome': follow_up.get_outcome_display(),
                'next_contact_date': follow_up.next_contact_date,
                'notes': follow_up.notes,
            } for follow_up in follow_ups.order_by('-contacted_at')],
            'collector_totals': [
                {'collector': collector, 'total': total}
                for collector, total in sorted(collector_totals.items())
            ],
            'overdue_buckets': [
                {'label': label, **values} for label, values in buckets.items()
            ],
            'overdue_count': len(overdue_rows),
            'overdue_total': sum((row['amount_due'] for row in overdue_rows), Decimal('0.00')),
            'overdue_items': overdue_rows,
        })


class CollectorPerformanceView(APIView):
    def get(self, request):
        if not require_role(request.user, ['admin', 'manager']):
            raise PermissionDenied('Only admins and managers can view collector performance.')

        collector_id = request.query_params.get('collector_id')
        try:
            collector = Employee.objects.select_related('user').get(pk=collector_id, role='collector')
        except (Employee.DoesNotExist, TypeError, ValueError):
            return Response({'collector_id': 'Choose a valid collector.'}, status=status.HTTP_400_BAD_REQUEST)

        today = timezone.localdate()
        end_date = parse_date(request.query_params.get('end_date', '')) or today
        start_date = parse_date(request.query_params.get('start_date', '')) or end_date - timedelta(days=6)
        if start_date > end_date:
            return Response({'date_range': 'Start date must be on or before end date.'}, status=status.HTTP_400_BAD_REQUEST)
        if (end_date - start_date).days > 365:
            return Response({'date_range': 'Choose a date range of 366 days or less.'}, status=status.HTTP_400_BAD_REQUEST)

        payment_query = Payment.objects.filter(
            collector=collector,
            payment_date__date__range=(start_date, end_date),
        ).select_related('customer', 'loan', 'installment').order_by('payment_date')
        payments = list(payment_query)
        daily = {}
        for day_offset in range((end_date - start_date).days + 1):
            day = start_date + timedelta(days=day_offset)
            daily[day] = {'principal': Decimal('0.00'), 'interest': Decimal('0.00'), 'other': Decimal('0.00'), 'count': 0}

        payment_rows = []
        totals = {'principal': Decimal('0.00'), 'interest': Decimal('0.00'), 'other': Decimal('0.00')}
        for payment in payments:
            payment_day = timezone.localtime(payment.payment_date).date()
            day_totals = daily[payment_day]
            for component in ['principal', 'interest', 'other']:
                amount = getattr(payment, f'amount_{component}')
                totals[component] += amount
                day_totals[component] += amount
            day_totals['count'] += 1
            payment_rows.append({
                'id': payment.pk,
                'receipt_no': payment.receipt_no or '',
                'payment_date': payment.payment_date,
                'customer': payment.customer.name,
                'loan_reference': payment.loan.reference_no,
                'installment_number': payment.installment.installment_number if payment.installment else None,
                'principal': payment.amount_principal,
                'interest': payment.amount_interest,
                'other': payment.amount_other,
                'total': payment.amount_principal + payment.amount_interest + payment.amount_other,
            })

        assignments = list(
            CollectionAssignment.objects.filter(
                collector=collector,
                date__range=(start_date, end_date),
            ).select_related('loan__customer', 'installment').order_by('date', 'loan__customer__name')
        )
        assignment_rows = []
        assignment_counts = {'pending': 0, 'collected': 0, 'skipped': 0}
        for assignment in assignments:
            assignment_counts[assignment.status] = assignment_counts.get(assignment.status, 0) + 1
            installment = assignment.installment or assignment.loan.installments.filter(
                status__in=['due', 'overdue', 'partial']
            ).order_by('due_date', 'installment_number').first()
            assignment_rows.append({
                'id': assignment.pk,
                'date': assignment.date,
                'customer': assignment.loan.customer.name,
                'phone': assignment.loan.customer.phone or '',
                'loan_reference': assignment.loan.reference_no,
                'installment_number': installment.installment_number if installment else None,
                'amount_due': installment.total_due if installment else None,
                'status': assignment.status,
            })

        assigned_installment_ids = CollectionAssignment.objects.filter(
            collector=collector,
            date__lte=end_date,
            installment__isnull=False,
        ).values_list('installment_id', flat=True)
        assigned_loan_ids = CollectionAssignment.objects.filter(
            collector=collector,
            date__lte=end_date,
            installment__isnull=True,
        ).values_list('loan_id', flat=True)
        overdue = Installment.objects.filter(
            loan__status='active',
            due_date__lt=end_date,
            status__in=['due', 'overdue', 'partial'],
        ).filter(Q(pk__in=assigned_installment_ids) | Q(loan_id__in=assigned_loan_ids))
        overdue_totals = overdue.aggregate(
            principal=Coalesce(Sum('principal_due') - Sum('paid_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('interest_due') - Sum('paid_interest'), Decimal('0.00')),
        )

        return Response({
            'collector': {'id': collector.id, 'username': collector.user.username, 'phone': collector.phone or ''},
            'start_date': start_date,
            'end_date': end_date,
            'daily_target': collector.daily_collection_target,
            'payment_count': len(payment_rows),
            'total_collected': sum(totals.values(), Decimal('0.00')),
            'principal_collected': totals['principal'],
            'interest_collected': totals['interest'],
            'other_collected': totals['other'],
            'assignments': assignment_counts,
            'visit_count': len(assignments),
            'overdue_count': overdue.count(),
            'overdue_amount': (overdue_totals['principal'] or Decimal('0.00')) + (overdue_totals['interest'] or Decimal('0.00')),
            'daily_activity': [{
                'date': day,
                'target': collector.daily_collection_target,
                'principal': day_totals['principal'],
                'interest': day_totals['interest'],
                'other': day_totals['other'],
                'actual': day_totals['principal'] + day_totals['interest'] + day_totals['other'],
                'payment_count': day_totals['count'],
            } for day, day_totals in daily.items()],
            'payments': payment_rows,
            'visits': assignment_rows,
        })


class CashReconciliationView(APIView):
    def get(self, request):
        date_value = request.query_params.get('date')
        report_date = parse_date(date_value) if date_value else timezone.localdate()
        if report_date is None:
            return Response({'date': 'Use YYYY-MM-DD format.'}, status=status.HTTP_400_BAD_REQUEST)

        employee = Employee.objects.filter(user=request.user, is_active=True).first()
        if not employee or employee.role not in ['admin', 'manager', 'collector']:
            raise PermissionDenied('An employee account is required to view cash reconciliation.')
        collectors = Employee.objects.filter(role='collector', is_active=True).select_related('user').order_by('user__username')
        if employee.role == 'collector':
            collectors = collectors.filter(pk=employee.pk)

        rows = []
        for collector in collectors:
            actual = Payment.objects.filter(
                collector=collector,
                payment_date__date=report_date,
            ).aggregate(total=Coalesce(
                Sum('amount_principal') + Sum('amount_interest') + Sum('amount_other'),
                Decimal('0.00'),
            ))['total'] or Decimal('0.00')
            reconciliation = CashReconciliation.objects.filter(collector=collector, date=report_date).first()
            declared = reconciliation.declared_amount if reconciliation else None
            rows.append({
                'collector_id': collector.id,
                'collector': collector.user.username,
                'payment_count': Payment.objects.filter(collector=collector, payment_date__date=report_date).count(),
                'recorded_collections': actual,
                'declared_amount': declared,
                'variance': declared - actual if declared is not None else None,
                'notes': reconciliation.notes if reconciliation else '',
                'submitted_at': reconciliation.submitted_at if reconciliation else None,
            })
        return Response({'date': report_date, 'results': rows})

    def post(self, request):
        collector = Employee.objects.filter(user=request.user, role='collector', is_active=True).first()
        if not collector:
            raise PermissionDenied('Only collectors can submit a cash reconciliation.')

        date_value = request.data.get('date') or timezone.localdate().isoformat()
        report_date = parse_date(date_value)
        if report_date is None:
            return Response({'date': 'Use YYYY-MM-DD format.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            declared_amount = Decimal(str(request.data.get('declared_amount', '')))
        except Exception:
            return Response({'declared_amount': 'Enter a valid amount.'}, status=status.HTTP_400_BAD_REQUEST)
        if declared_amount < 0:
            return Response({'declared_amount': 'Amount cannot be negative.'}, status=status.HTTP_400_BAD_REQUEST)

        reconciliation, created = CashReconciliation.objects.update_or_create(
            collector=collector,
            date=report_date,
            defaults={
                'declared_amount': declared_amount,
                'notes': request.data.get('notes', ''),
            },
        )
        log_audit(
            request.user,
            'submit_cash_reconciliation',
            'CashReconciliation',
            reconciliation.pk,
            f"Submitted cash close for {report_date}: {declared_amount}",
        )
        return Response({'id': reconciliation.pk, 'created': created, 'date': report_date, 'declared_amount': reconciliation.declared_amount}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class CollectionFollowUpViewSet(viewsets.ModelViewSet):
    serializer_class = CollectionFollowUpSerializer
    queryset = CollectionFollowUp.objects.select_related('loan__customer', 'installment', 'employee__user')

    def get_queryset(self):
        queryset = super().get_queryset()
        employee = Employee.objects.filter(user=self.request.user, is_active=True).first()
        if employee and employee.role == 'collector':
            queryset = queryset.filter(employee=employee)
        elif not employee or employee.role not in ['admin', 'manager']:
            queryset = queryset.none()
        return queryset

    def perform_create(self, serializer):
        employee = Employee.objects.filter(user=self.request.user, is_active=True).first()
        if not employee or employee.role not in ['admin', 'manager', 'collector']:
            raise PermissionDenied('An employee account is required to record collection follow-ups.')
        follow_up = serializer.save(employee=employee)
        log_audit(
            self.request.user,
            'record_collection_follow_up',
            'CollectionFollowUp',
            follow_up.pk,
            f"Recorded {follow_up.outcome} follow-up for loan {follow_up.loan.reference_no}",
        )


class ExpenseViewSet(viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    queryset = Expense.objects.select_related('recorded_by__user').all()

    def get_queryset(self):
        if require_role(self.request.user, ['admin']):
            return super().get_queryset()
        return Expense.objects.none()

    def create(self, request, *args, **kwargs):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only an admin can record company expenses.')
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        employee = Employee.objects.filter(user=self.request.user).first()
        expense = serializer.save(recorded_by=employee)
        log_audit(self.request.user, 'record_company_expense', 'Expense', expense.pk, f'Recorded {expense.category} expense of {expense.amount}')


class AdminBackupExportView(APIView):
    def get(self, request):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only an admin can create system backups.')

        scope = request.query_params.get('scope', 'all')
        if scope not in ['all', 'range']:
            return Response({'scope': 'Choose all or range.'}, status=status.HTTP_400_BAD_REQUEST)
        start_date = end_date = None
        if scope == 'range':
            start_date = parse_date(request.query_params.get('start_date', ''))
            end_date = parse_date(request.query_params.get('end_date', ''))
            if not start_date or not end_date:
                return Response({'date_range': 'Choose a valid start and end date.'}, status=status.HTTP_400_BAD_REQUEST)
            if start_date > end_date:
                return Response({'date_range': 'Start date must be on or before end date.'}, status=status.HTTP_400_BAD_REQUEST)

        export_format = request.query_params.get('file_format', 'zip').lower()
        if export_format not in ['zip', 'json', 'xlsx', 'pdf']:
            return Response({'format': 'Choose zip, json, xlsx, or pdf.'}, status=status.HTTP_400_BAD_REQUEST)

        manifest, fixture, workbook, pdf, archive = create_backup(scope, start_date, end_date)
        log_audit(request.user, 'create_system_backup', 'SystemBackup', None, f"Created {scope} {export_format} backup with {sum(manifest['record_counts'].values())} records")
        content, content_type, extension = {
            'zip': (archive, 'application/zip', 'zip'),
            'json': (fixture, 'application/json', 'json'),
            'xlsx': (workbook, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'xlsx'),
            'pdf': (pdf, 'application/pdf', 'pdf'),
        }[export_format]
        period = 'all-time' if scope == 'all' else f'{start_date}-to-{end_date}'
        filename = f'loan-system-{period}-backup.{extension}'
        response = HttpResponse(content, content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


class AdminBackupRestoreView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only an admin can restore system backups.')
        uploaded_file = request.FILES.get('backup_file')
        if not uploaded_file:
            return Response({'backup_file': 'Choose a ZIP archive or JSON fixture.'}, status=status.HTTP_400_BAD_REQUEST)
        if uploaded_file.size > MAX_BACKUP_BYTES:
            return Response({'backup_file': 'The backup file exceeds the 100 MB limit.'}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)

        try:
            result = restore_backup(uploaded_file)
        except ValueError as error:
            return Response({'backup_file': str(error)}, status=status.HTTP_400_BAD_REQUEST)

        log_audit(request.user, 'restore_system_backup', 'SystemBackup', None, f"Restored backup: inserted {result['inserted']}, skipped {result['skipped']} existing records")
        return Response(result, status=status.HTTP_200_OK)


class DashboardSummaryView(APIView):
    def get(self, request):
        today = timezone.localdate()
        customer_count = Customer.objects.count()
        active_loans = Loan.objects.filter(status='active').count()
        pending_approval_loans = Loan.objects.filter(status='pending_approval').count()
        outstanding_installments = Installment.objects.filter(
            loan__status='active',
            status__in=['due', 'overdue', 'partial'],
        )
        principal_outstanding = outstanding_installments.aggregate(
            total=Coalesce(Sum('principal_due') - Sum('paid_principal'), Decimal('0.00'))
        )['total'] or Decimal('0.00')
        interest_outstanding = outstanding_installments.aggregate(
            total=Coalesce(Sum('interest_due') - Sum('paid_interest'), Decimal('0.00'))
        )['total'] or Decimal('0.00')
        total_outstanding = principal_outstanding + interest_outstanding
        due_installments = outstanding_installments.filter(due_date__lte=today).count()
        total_overdue_installments = outstanding_installments.filter(due_date__lt=today).count()
        issued_amount = Loan.objects.exclude(status='pending_approval').aggregate(
            total=Coalesce(Sum('principal_amount'), Decimal('0.00'))
        )['total'] or Decimal('0.00')
        expected_totals = outstanding_installments.filter(due_date=today).aggregate(
            principal=Coalesce(Sum('principal_due') - Sum('paid_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('interest_due') - Sum('paid_interest'), Decimal('0.00')),
        )
        today_expected_collections = (expected_totals['principal'] or Decimal('0.00')) + (expected_totals['interest'] or Decimal('0.00'))
        interest_earned = Installment.objects.filter(
            loan__status__in=['active', 'closed', 'settled'],
        ).aggregate(total=Coalesce(Sum('interest_due'), Decimal('0.00')))['total'] or Decimal('0.00')
        active_collectors = Employee.objects.filter(role='collector', is_active=True, user__is_active=True).count()
        total_company_expenses = Expense.objects.aggregate(total=Coalesce(Sum('amount'), Decimal('0.00')))['total'] or Decimal('0.00')

        payments_totals = Payment.objects.aggregate(
            principal=Coalesce(Sum('amount_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('amount_interest'), Decimal('0.00')),
            other=Coalesce(Sum('amount_other'), Decimal('0.00'))
        )
        total_paid = (payments_totals['principal'] or Decimal('0.00')) + (payments_totals['interest'] or Decimal('0.00')) + (payments_totals['other'] or Decimal('0.00'))

        today_totals = Payment.objects.filter(payment_date__date=today).aggregate(
            principal=Coalesce(Sum('amount_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('amount_interest'), Decimal('0.00')),
            other=Coalesce(Sum('amount_other'), Decimal('0.00'))
        )
        today_collections = (today_totals['principal'] or Decimal('0.00')) + (today_totals['interest'] or Decimal('0.00')) + (today_totals['other'] or Decimal('0.00'))
        employee = Employee.objects.filter(user=request.user, is_active=True).first()
        personal_totals = Payment.objects.filter(
            collector=employee,
            payment_date__date=today,
        ).aggregate(
            principal=Coalesce(Sum('amount_principal'), Decimal('0.00')),
            interest=Coalesce(Sum('amount_interest'), Decimal('0.00')),
            other=Coalesce(Sum('amount_other'), Decimal('0.00')),
        ) if employee else {'principal': Decimal('0.00'), 'interest': Decimal('0.00'), 'other': Decimal('0.00')}
        personal_collections = (personal_totals['principal'] or Decimal('0.00')) + (personal_totals['interest'] or Decimal('0.00')) + (personal_totals['other'] or Decimal('0.00'))
        assignment_pending = CollectionAssignment.objects.filter(date=today, status='pending').count()
        assignment_collected = CollectionAssignment.objects.filter(date=today, status='collected').count()
        assignment_skipped = CollectionAssignment.objects.filter(date=today, status='skipped').count()

        return Response({
            'customers': customer_count,
            'active_loans': active_loans,
            'pending_approval_loans': pending_approval_loans,
            'due_installments': due_installments,
            'total_outstanding': float(total_outstanding.quantize(Decimal('0.01'))),
            'total_loan_amount_issued': float(issued_amount.quantize(Decimal('0.01'))),
            'total_principal_outstanding': float(principal_outstanding.quantize(Decimal('0.01'))),
            'total_interest_earned': float(interest_earned.quantize(Decimal('0.01'))),
            'total_interest_collected': float((payments_totals['interest'] or Decimal('0.00')).quantize(Decimal('0.01'))),
            'today_expected_collections': float(today_expected_collections.quantize(Decimal('0.01'))),
            'today_actual_collections': float(today_collections.quantize(Decimal('0.01'))),
            'total_overdue_installments': total_overdue_installments,
            'active_collectors': active_collectors,
            'total_company_expenses': float(total_company_expenses.quantize(Decimal('0.01'))) if require_role(request.user, ['admin', 'manager']) else None,
            'total_paid': float(total_paid.quantize(Decimal('0.01'))),
            'today_collections': float(today_collections.quantize(Decimal('0.01'))),
            'my_collections_today': float(personal_collections.quantize(Decimal('0.01'))),
            'daily_collection_target': float(employee.daily_collection_target) if employee and employee.role == 'collector' else 0,
            'assignment_pending': assignment_pending,
            'assignment_collected': assignment_collected,
            'assignment_skipped': assignment_skipped,
        })


class ProfileView(APIView):
    def get(self, request):
        user = request.user
        employee = Employee.objects.filter(user=user).first()
        role = employee.role if employee else 'admin' if user.is_superuser else 'user'
        serializer = ProfileSerializer({
            'username': user.username,
            'role': role,
            'email': user.email,
            'employee_id': employee.id if employee else None,
            'page_permissions': employee.page_permissions if employee else default_employee_pages() if user.is_superuser else [],
        })
        return Response(serializer.data)


class SystemSettingsView(APIView):
    def get(self, request):
        settings_obj = SystemSettings.get_settings()
        serializer = SystemSettingsSerializer(settings_obj)
        return Response(serializer.data)

    def post(self, request):
        if not require_role(request.user, ['admin']):
            raise PermissionDenied('Only an admin can change system settings.')
        created = not SystemSettings.objects.exists()
        settings_obj = SystemSettings.get_settings()
        serializer = SystemSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=drf_status.HTTP_201_CREATED if created else drf_status.HTTP_200_OK)


class DevTokenView(APIView):
    """Development-only endpoint to obtain a JWT for the admin user.

    Only works when Django DEBUG is True. Returns access and refresh tokens.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not settings.DEBUG:
            return Response({'detail': 'Not allowed'}, status=drf_status.HTTP_403_FORBIDDEN)
        if not request.user.is_superuser and get_employee_role(request.user) != 'admin':
            raise PermissionDenied('Only an admin can use the development token endpoint.')

        username = request.query_params.get('username', 'admin')
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({'detail': 'User not found'}, status=drf_status.HTTP_404_NOT_FOUND)

        refresh = RefreshToken.for_user(user)
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})
