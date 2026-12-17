from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Customer, Loan, Installment, Payment, Employee, CollectionAssignment, CollectionFollowUp, Expense, AuditLog, SystemSettings, EMPLOYEE_PAGE_CHOICES


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class EmployeeSerializer(serializers.ModelSerializer):
    user = UserSerializer()

    class Meta:
        model = Employee
        fields = ['id', 'user', 'role', 'phone', 'daily_collection_target', 'page_permissions', 'is_active']


class EmployeeCreateSerializer(serializers.ModelSerializer):
    username = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True, min_length=8, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    page_permissions = serializers.ListField(
        child=serializers.ChoiceField(choices=[page for page, _ in EMPLOYEE_PAGE_CHOICES]),
        required=False,
    )

    class Meta:
        model = Employee
        fields = ['id', 'username', 'password', 'email', 'first_name', 'last_name', 'role', 'phone', 'daily_collection_target', 'page_permissions', 'is_active']

    def create(self, validated_data):
        username = validated_data.pop('username')
        password = validated_data.pop('password', '')
        if not password:
            raise serializers.ValidationError({'password': 'A password is required for a new account.'})
        email = validated_data.pop('email', '')
        first_name = validated_data.pop('first_name', '')
        last_name = validated_data.pop('last_name', '')
        is_active = validated_data.get('is_active', True)

        user = User.objects.create(username=username, email=email, first_name=first_name, last_name=last_name, is_active=is_active)
        user.set_password(password)
        user.save()

        employee = Employee.objects.create(user=user, **validated_data)
        return employee

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        username = validated_data.pop('username', None)
        email = validated_data.pop('email', None)
        first_name = validated_data.pop('first_name', None)
        last_name = validated_data.pop('last_name', None)

        if username:
            instance.user.username = username
        if email is not None:
            instance.user.email = email
        if first_name is not None:
            instance.user.first_name = first_name
        if last_name is not None:
            instance.user.last_name = last_name
        if password:
            instance.user.set_password(password)
        if 'is_active' in validated_data:
            instance.user.is_active = validated_data['is_active']

        instance.user.save()
        return super().update(instance, validated_data)


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = '__all__'
        read_only_fields = ['customer_id', 'created_at', 'is_active']


class InstallmentSerializer(serializers.ModelSerializer):
    total_due = serializers.ReadOnlyField()

    class Meta:
        model = Installment
        fields = '__all__'


class LoanSerializer(serializers.ModelSerializer):
    installments = InstallmentSerializer(many=True, read_only=True)
    reference_no = serializers.CharField(required=False, allow_blank=True)
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    next_collection_date = serializers.SerializerMethodField()
    next_collection_amount = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = '__all__'
        read_only_fields = ['created_by', 'approved_by', 'approved_at']

    def _next_unpaid_installment(self, loan):
        return loan.installments.filter(
            status__in=['due', 'overdue', 'partial']
        ).order_by('due_date', 'installment_number').first()

    def get_next_collection_date(self, loan):
        installment = self._next_unpaid_installment(loan)
        return installment.due_date if installment else None

    def get_next_collection_amount(self, loan):
        installment = self._next_unpaid_installment(loan)
        return installment.total_due if installment else None

    def create(self, validated_data):
        # create loan and generate installments
        loan = Loan.objects.create(**validated_data)
        loan.generate_installments()
        return loan


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'

    def get_fields(self):
        fields = super().get_fields()
        view = self.context.get('view')
        if view and view.action in ['update', 'partial_update']:
            for name in ['loan', 'customer', 'collector', 'installment', 'receipt_no']:
                fields[name].read_only = True
        return fields

    def validate(self, attrs):
        loan = attrs.get('loan')
        customer = attrs.get('customer')
        installment = attrs.get('installment')
        amounts = [
            attrs.get('amount_principal', getattr(self.instance, 'amount_principal', 0)),
            attrs.get('amount_interest', getattr(self.instance, 'amount_interest', 0)),
            attrs.get('amount_other', getattr(self.instance, 'amount_other', 0)),
        ]

        if any(amount < 0 for amount in amounts):
            raise serializers.ValidationError('Payment amounts cannot be negative.')
        if sum(amounts) <= 0:
            raise serializers.ValidationError('Payment amount must be greater than zero.')
        if loan and customer and loan.customer_id != customer.id:
            raise serializers.ValidationError({'customer': 'Customer must match the selected loan.'})
        if installment and loan and installment.loan_id != loan.id:
            raise serializers.ValidationError({'installment': 'Installment must belong to the selected loan.'})

        return attrs


class LoanReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Loan
        fields = ['id', 'reference_no']


class CollectionAssignmentSerializer(serializers.ModelSerializer):
    collector_info = EmployeeSerializer(source='collector', read_only=True)
    loan_info = LoanReferenceSerializer(source='loan', read_only=True)
    customer_name = serializers.CharField(source='loan.customer.name', read_only=True)
    customer_phone = serializers.CharField(source='loan.customer.phone', read_only=True)
    customer_address = serializers.CharField(source='loan.customer.address', read_only=True)
    installment_due_date = serializers.SerializerMethodField()
    installment_number = serializers.SerializerMethodField()
    amount_due = serializers.SerializerMethodField()

    class Meta:
        model = CollectionAssignment
        fields = [
            'id', 'collector', 'collector_info', 'loan', 'loan_info',
            'installment', 'installment_due_date', 'installment_number',
            'amount_due', 'customer_name', 'customer_phone', 'customer_address',
            'date', 'status', 'collected_at', 'notes'
        ]

    def _report_installment(self, assignment):
        if assignment.installment_id:
            return assignment.installment
        return assignment.loan.installments.filter(
            status__in=['due', 'overdue', 'partial']
        ).order_by('due_date', 'installment_number').first()

    def get_installment_due_date(self, assignment):
        installment = self._report_installment(assignment)
        return installment.due_date if installment else None

    def get_installment_number(self, assignment):
        installment = self._report_installment(assignment)
        return installment.installment_number if installment else None

    def get_amount_due(self, assignment):
        installment = self._report_installment(assignment)
        return installment.total_due if installment else None


class DailyCollectionSerializer(serializers.ModelSerializer):
    loan_id = serializers.IntegerField(source='loan.id', read_only=True)
    loan_reference = serializers.CharField(source='loan.reference_no', read_only=True)
    frequency = serializers.CharField(source='loan.frequency', read_only=True)
    customer_id = serializers.IntegerField(source='loan.customer.id', read_only=True)
    customer_name = serializers.CharField(source='loan.customer.name', read_only=True)
    customer_phone = serializers.CharField(source='loan.customer.phone', read_only=True)
    customer_address = serializers.CharField(source='loan.customer.address', read_only=True)
    principal_remaining = serializers.SerializerMethodField()
    interest_remaining = serializers.SerializerMethodField()
    amount_due = serializers.ReadOnlyField(source='total_due')
    collection_status = serializers.SerializerMethodField()
    assigned_collector_name = serializers.CharField(read_only=True, allow_null=True)

    class Meta:
        model = Installment
        fields = [
            'id', 'loan_id', 'loan_reference', 'frequency', 'customer_id',
            'customer_name', 'customer_phone', 'customer_address', 'due_date',
            'installment_number', 'principal_remaining', 'interest_remaining',
            'amount_due', 'collection_status', 'assigned_collector_name'
        ]

    def get_principal_remaining(self, installment):
        return installment.principal_due - installment.paid_principal

    def get_interest_remaining(self, installment):
        return installment.interest_due - installment.paid_interest

    def get_collection_status(self, installment):
        if installment.due_date < self.context['report_date']:
            return 'overdue'
        return installment.status


class CollectionFollowUpSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='loan.customer.name', read_only=True)
    loan_reference = serializers.CharField(source='loan.reference_no', read_only=True)
    employee_name = serializers.CharField(source='employee.user.username', read_only=True)

    class Meta:
        model = CollectionFollowUp
        fields = [
            'id', 'loan', 'loan_reference', 'customer_name', 'installment',
            'employee', 'employee_name', 'contacted_at', 'outcome',
            'next_contact_date', 'notes'
        ]
        read_only_fields = ['employee', 'contacted_at']

    def validate(self, attrs):
        loan = attrs.get('loan', getattr(self.instance, 'loan', None))
        installment = attrs.get('installment', getattr(self.instance, 'installment', None))
        if installment and loan and installment.loan_id != loan.id:
            raise serializers.ValidationError({'installment': 'Installment must belong to the selected loan.'})
        return attrs


class ExpenseSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(source='recorded_by.user.username', read_only=True)

    class Meta:
        model = Expense
        fields = ['id', 'date', 'category', 'description', 'amount', 'recorded_by', 'recorded_by_name', 'created_at']
        read_only_fields = ['recorded_by', 'created_at']


class ProfileSerializer(serializers.Serializer):
    username = serializers.CharField()
    role = serializers.CharField()
    email = serializers.EmailField(allow_blank=True, required=False)
    employee_id = serializers.IntegerField(required=False, allow_null=True)
    page_permissions = serializers.ListField(child=serializers.CharField(), required=False)


class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ['id', 'user', 'username', 'action', 'model', 'model_id', 'details', 'timestamp']

    def get_username(self, obj):
        return obj.user.username if obj.user else 'System'


class SystemSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemSettings
        fields = '__all__'
