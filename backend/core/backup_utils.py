import csv
import hashlib
import io
import json
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape

from django.contrib.auth import get_user_model
from django.core import serializers
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, transaction
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import (
    AuditLog,
    CashReconciliation,
    CollectionAssignment,
    CollectionFollowUp,
    Customer,
    Employee,
    Expense,
    Installment,
    Loan,
    Payment,
    SystemSettings,
)


MAX_BACKUP_BYTES = 100 * 1024 * 1024
FIXTURE_MODELS = {
    'auth.user',
    'core.employee',
    'core.customer',
    'core.loan',
    'core.installment',
    'core.payment',
    'core.collectionassignment',
    'core.cashreconciliation',
    'core.collectionfollowup',
    'core.expense',
    'core.auditlog',
    'core.systemsettings',
}

USER_FIXTURE_FIELDS = [
    'username', 'first_name', 'last_name', 'email', 'password',
    'is_staff', 'is_active', 'is_superuser', 'date_joined',
]


def _date_range(queryset, field, start_date, end_date):
    return queryset.filter(**{f'{field}__date__range': (start_date, end_date)})


def _backup_data(scope, start_date=None, end_date=None):
    if scope == 'all':
        customers = list(Customer.objects.all().order_by('pk'))
        loans = list(Loan.objects.all().order_by('pk'))
        installments = list(Installment.objects.all().order_by('pk'))
        payments = list(Payment.objects.all().order_by('pk'))
        assignments = list(CollectionAssignment.objects.all().order_by('pk'))
        reconciliations = list(CashReconciliation.objects.all().order_by('pk'))
        follow_ups = list(CollectionFollowUp.objects.all().order_by('pk'))
        expenses = list(Expense.objects.all().order_by('pk'))
        audit_logs = list(AuditLog.objects.all().order_by('pk'))
        employees = list(Employee.objects.all().order_by('pk'))
    else:
        payments = list(_date_range(Payment.objects.all(), 'payment_date', start_date, end_date).order_by('pk'))
        assignments = list(CollectionAssignment.objects.filter(date__range=(start_date, end_date)).order_by('pk'))
        reconciliations = list(CashReconciliation.objects.filter(date__range=(start_date, end_date)).order_by('pk'))
        follow_ups = list(_date_range(CollectionFollowUp.objects.all(), 'contacted_at', start_date, end_date).order_by('pk'))
        expenses = list(Expense.objects.filter(date__range=(start_date, end_date)).order_by('pk'))
        audit_logs = list(_date_range(AuditLog.objects.all(), 'timestamp', start_date, end_date).order_by('pk'))
        loan_ids = set(Loan.objects.filter(created_at__date__range=(start_date, end_date)).values_list('pk', flat=True))
        loan_ids.update(payment.loan_id for payment in payments)
        loan_ids.update(assignment.loan_id for assignment in assignments)
        loan_ids.update(follow_up.loan_id for follow_up in follow_ups)
        loan_ids.update(Installment.objects.filter(due_date__range=(start_date, end_date)).values_list('loan_id', flat=True))
        loans = list(Loan.objects.filter(pk__in=loan_ids).order_by('pk'))
        customer_ids = {loan.customer_id for loan in loans}
        customer_ids.update(Customer.objects.filter(created_at__date__range=(start_date, end_date)).values_list('pk', flat=True))
        customer_ids.update(payment.customer_id for payment in payments)
        customers = list(Customer.objects.filter(pk__in=customer_ids).order_by('pk'))
        installments = list(
            Installment.objects.filter(due_date__range=(start_date, end_date)).order_by('pk') |
            Installment.objects.filter(loan_id__in=loan_ids).order_by('pk')
        )
        employee_ids = {loan.created_by_id for loan in loans if loan.created_by_id}
        employee_ids.update(payment.collector_id for payment in payments if payment.collector_id)
        employee_ids.update(assignment.collector_id for assignment in assignments)
        employee_ids.update(row.collector_id for row in reconciliations)
        employee_ids.update(row.employee_id for row in follow_ups if row.employee_id)
        employee_ids.update(row.recorded_by_id for row in expenses if row.recorded_by_id)
        employees = list(Employee.objects.filter(pk__in=employee_ids).order_by('pk'))

    if scope == 'all':
        employees = list(Employee.objects.all().order_by('pk'))

    user_ids = {employee.user_id for employee in employees}
    user_ids.update(log.user_id for log in audit_logs if log.user_id)
    users = list(get_user_model().objects.filter(pk__in=user_ids).order_by('pk'))
    system_settings = list(SystemSettings.objects.all().order_by('pk'))

    fixture = []
    fixture.extend(json.loads(serializers.serialize('json', users, fields=USER_FIXTURE_FIELDS)))
    model_rows = [
        employees, customers, loans, installments, payments, assignments,
        reconciliations, follow_ups, expenses, audit_logs, system_settings,
    ]
    for rows in model_rows:
        fixture.extend(json.loads(serializers.serialize('json', rows)))

    datasets = {
        'Users': users,
        'Employees': employees,
        'Customers': customers,
        'Loans': loans,
        'Installments': installments,
        'Payments': payments,
        'Assignments': assignments,
        'Cash closes': reconciliations,
        'Follow-ups': follow_ups,
        'Expenses': expenses,
        'Audit log': audit_logs,
        'System settings': system_settings,
    }
    return fixture, datasets


def _workbook_bytes(datasets):
    workbook = Workbook()
    workbook.remove(workbook.active)
    row_extractors = {
        'Users': (['Username', 'Email', 'First name', 'Last name', 'Active'], lambda row: [row.username, row.email, row.first_name, row.last_name, row.is_active]),
        'Employees': (['Username', 'Role', 'Phone', 'Daily target', 'Pages', 'Active'], lambda row: [row.user.username, row.role, row.phone or '', float(row.daily_collection_target), ', '.join(row.page_permissions or []), row.is_active]),
        'Customers': (['Name', 'Phone', 'NIC', 'Address', 'Created'], lambda row: [row.name, row.phone or '', row.nic or '', row.address or '', row.created_at]),
        'Loans': (['Reference', 'Customer', 'Principal', 'Interest rate', 'Frequency', 'Installments', 'Start date', 'Status'], lambda row: [row.reference_no, row.customer.name, float(row.principal_amount), float(row.interest_rate_percent), row.frequency, row.total_installments, row.start_date, row.status]),
        'Installments': (['Loan', 'Customer', 'Number', 'Due date', 'Principal due', 'Interest due', 'Principal paid', 'Interest paid', 'Status'], lambda row: [row.loan.reference_no, row.loan.customer.name, row.installment_number, row.due_date, float(row.principal_due), float(row.interest_due), float(row.paid_principal), float(row.paid_interest), row.status]),
        'Payments': (['Receipt', 'Date', 'Customer', 'Loan', 'Installment', 'Collector', 'Principal', 'Interest', 'Other', 'Total'], lambda row: [row.receipt_no or '', timezone.localtime(row.payment_date).date(), row.customer.name, row.loan.reference_no, row.installment.installment_number if row.installment else '', row.collector.user.username if row.collector else '', float(row.amount_principal), float(row.amount_interest), float(row.amount_other), float(row.amount_principal + row.amount_interest + row.amount_other)]),
        'Assignments': (['Date', 'Collector', 'Customer', 'Loan', 'Installment', 'Status', 'Notes'], lambda row: [row.date, row.collector.user.username, row.loan.customer.name, row.loan.reference_no, row.installment.installment_number if row.installment else '', row.status, row.notes or '']),
        'Cash closes': (['Date', 'Collector', 'Declared amount', 'Notes'], lambda row: [row.date, row.collector.user.username, float(row.declared_amount), row.notes or '']),
        'Follow-ups': (['Contacted', 'Customer', 'Loan', 'Employee', 'Outcome', 'Next contact', 'Notes'], lambda row: [timezone.localtime(row.contacted_at), row.loan.customer.name, row.loan.reference_no, row.employee.user.username if row.employee else '', row.get_outcome_display(), row.next_contact_date or '', row.notes]),
        'Expenses': (['Date', 'Category', 'Description', 'Amount', 'Recorded by'], lambda row: [row.date, row.get_category_display(), row.description, float(row.amount), row.recorded_by.user.username if row.recorded_by else '']),
        'Audit log': (['Timestamp', 'User', 'Action', 'Model', 'Record ID', 'Details'], lambda row: [timezone.localtime(row.timestamp), row.user.username if row.user else '', row.action, row.model or '', row.model_id or '', row.details or '']),
        'System settings': (['Company', 'Welcome message', 'Updated'], lambda row: [row.company_name, row.welcome_message, row.updated_at]),
    }
    for name, rows in datasets.items():
        headers, extract = row_extractors[name]
        sheet = workbook.create_sheet(name[:31])
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='174F53')
            cell.alignment = Alignment(vertical='center')
        for row in rows:
            sheet.append([_excel_value(value) for value in extract(row)])
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            width = min(max(max(len(str(cell.value or '')) for cell in column) + 2, 12), 42)
            sheet.column_dimensions[column[0].column_letter].width = width
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def _excel_value(value):
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value).replace(tzinfo=None)
    return value


def _csv_bytes(headers, rows):
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return output.getvalue().encode('utf-8-sig')


def _pdf_bytes(scope, start_date, end_date, datasets):
    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=16 * mm, leftMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='BackupTitle', parent=styles['Title'], alignment=TA_LEFT, textColor=colors.HexColor('#174F53')))
    story = [Paragraph('Loan System Backup Summary', styles['BackupTitle']), Spacer(1, 5 * mm)]
    styles.add(ParagraphStyle(name='BackupSection', parent=styles['Heading2'], textColor=colors.HexColor('#174F53'), spaceBefore=5 * mm))
    styles.add(ParagraphStyle(name='BackupCell', parent=styles['BodyText'], fontSize=7, leading=8))
    period = 'All time' if scope == 'all' else f'{start_date} through {end_date}'
    story.append(Paragraph(f'Backup period: {period}', styles['Normal']))
    story.append(Paragraph(f'Created: {timezone.localtime().strftime("%Y-%m-%d %H:%M:%S %Z")}', styles['Normal']))
    story.append(Spacer(1, 5 * mm))
    table_data = [['Dataset', 'Records']] + [[name, str(len(rows))] for name, rows in datasets.items()]
    table = Table(table_data, colWidths=[95 * mm, 35 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#174F53')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EDF4F3')]),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD8D8')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.extend([table, Spacer(1, 5 * mm), Paragraph('Record details for review. Use backup.json or the ZIP archive to restore data.', styles['Normal'])])

    def add_record_table(title, headers, rows):
        if not rows:
            return
        story.append(Paragraph(escape(title), styles['BackupSection']))
        cell_rows = [[Paragraph(escape(str(value)), styles['BackupCell']) for value in headers]]
        cell_rows.extend([[Paragraph(escape(str(value or '')), styles['BackupCell']) for value in row] for row in rows])
        widths = [document.width / len(headers)] * len(headers)
        record_table = Table(cell_rows, colWidths=widths, repeatRows=1, splitByRow=1)
        record_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#174F53')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EDF4F3')]),
            ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#CBD8D8')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(record_table)

    add_record_table('Customers', ['Name', 'Phone', 'NIC', 'Address'], [
        [row.name, row.phone or '', row.nic or '', row.address or ''] for row in datasets['Customers']
    ])
    add_record_table('Loans', ['Reference', 'Customer', 'Principal', 'Rate', 'Frequency', 'Installments', 'Start', 'Status'], [
        [row.reference_no, row.customer.name, row.principal_amount, f'{row.interest_rate_percent}%', row.frequency, row.total_installments, row.start_date, row.status]
        for row in datasets['Loans']
    ])
    add_record_table('Installments', ['Loan', 'Customer', 'No.', 'Due date', 'Principal due', 'Interest due', 'Principal paid', 'Interest paid', 'Status'], [
        [row.loan.reference_no, row.loan.customer.name, row.installment_number, row.due_date, row.principal_due, row.interest_due, row.paid_principal, row.paid_interest, row.status]
        for row in datasets['Installments']
    ])
    add_record_table('Payments', ['Receipt', 'Date', 'Customer', 'Loan', 'Installment', 'Collector', 'Principal', 'Interest', 'Other', 'Total'], [
        [row.receipt_no or '', timezone.localtime(row.payment_date).date(), row.customer.name, row.loan.reference_no, row.installment.installment_number if row.installment else '', row.collector.user.username if row.collector else '', row.amount_principal, row.amount_interest, row.amount_other, row.amount_principal + row.amount_interest + row.amount_other]
        for row in datasets['Payments']
    ])
    add_record_table('Assignments', ['Date', 'Collector', 'Customer', 'Loan', 'Installment', 'Status', 'Notes'], [
        [row.date, row.collector.user.username, row.loan.customer.name, row.loan.reference_no, row.installment.installment_number if row.installment else '', row.status, row.notes or '']
        for row in datasets['Assignments']
    ])
    add_record_table('Follow-ups', ['Contacted', 'Customer', 'Loan', 'Employee', 'Outcome', 'Next contact', 'Notes'], [
        [timezone.localtime(row.contacted_at), row.loan.customer.name, row.loan.reference_no, row.employee.user.username if row.employee else '', row.get_outcome_display(), row.next_contact_date or '', row.notes]
        for row in datasets['Follow-ups']
    ])
    add_record_table('Company expenses', ['Date', 'Category', 'Description', 'Amount', 'Recorded by'], [
        [row.date, row.get_category_display(), row.description, row.amount, row.recorded_by.user.username if row.recorded_by else '']
        for row in datasets['Expenses']
    ])
    document.build(story)
    return output.getvalue()


def create_backup(scope, start_date=None, end_date=None):
    fixture, datasets = _backup_data(scope, start_date, end_date)
    fixture_bytes = json.dumps(fixture, indent=2, default=str).encode('utf-8')
    media_files = {}
    media_hashes = []
    for row in fixture:
        fields = row.get('fields', {})
        for field in ['photo', 'nic_image', 'identity_document', 'guarantor_identity_document']:
            storage_path = fields.get(field)
            if not storage_path or storage_path in media_files:
                continue
            if not default_storage.exists(storage_path):
                continue
            with default_storage.open(storage_path, 'rb') as media_file:
                media_content = media_file.read(MAX_BACKUP_BYTES + 1)
            if len(media_content) > MAX_BACKUP_BYTES:
                raise ValueError(f'Customer document exceeds the backup size limit: {storage_path}')
            media_files[storage_path] = media_content
            media_hashes.append({
                'path': storage_path,
                'size': len(media_content),
                'sha256': hashlib.sha256(media_content).hexdigest(),
            })
    manifest = {
        'format': 'django-fixture-backup-v1',
        'created_at': timezone.now().isoformat(),
        'scope': scope,
        'start_date': start_date.isoformat() if start_date else None,
        'end_date': end_date.isoformat() if end_date else None,
        'fixture_sha256': hashlib.sha256(fixture_bytes).hexdigest(),
        'media_files': media_hashes,
        'record_counts': {name: len(rows) for name, rows in datasets.items()},
        'restore_policy': 'Insert missing records only; existing records and login credentials are never overwritten.',
    }
    workbook_bytes = _workbook_bytes(datasets)
    pdf_bytes = _pdf_bytes(scope, start_date, end_date, datasets)
    files = {
        'backup.json': fixture_bytes,
        'backup.xlsx': workbook_bytes,
        'summary.pdf': pdf_bytes,
    }
    files.update({f'media/{path}': content for path, content in media_files.items()})
    for name, content in datasets.items():
        files[f'csv/{name.lower().replace(" ", "_")}.csv'] = _dataset_csv(name, content)
    files['manifest.json'] = json.dumps(manifest, indent=2).encode('utf-8')
    files['README.txt'] = (
        'Loan System backup archive\n'
        'Restore from backup.json or upload this ZIP in Backup & Restore.\n'
        'Customer documents are stored under the media/ folder in this ZIP archive.\n'
        'Excel, PDF, and CSV files are human-readable exports and are not used for restoration.\n'
        'Restore inserts missing rows only and preserves existing passwords.\n'
    ).encode('utf-8')

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as zip_file:
        for name, content in files.items():
            zip_file.writestr(name, content)
    return manifest, fixture_bytes, workbook_bytes, pdf_bytes, archive.getvalue()


def _dataset_csv(name, rows):
    workbook = _workbook_bytes({name: rows})
    from openpyxl import load_workbook

    sheet = load_workbook(io.BytesIO(workbook), read_only=True, data_only=True).active
    values = list(sheet.iter_rows(values_only=True))
    return _csv_bytes(values[0], values[1:])


def restore_backup(uploaded_file):
    if uploaded_file.size > MAX_BACKUP_BYTES:
        raise ValueError('Backup file exceeds the 100 MB upload limit.')
    content = uploaded_file.read()
    filename = (uploaded_file.name or '').lower()
    media_payloads = {}
    if filename.endswith('.zip'):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                fixture_info = archive.getinfo('backup.json')
                manifest_info = archive.getinfo('manifest.json')
                if fixture_info.file_size > MAX_BACKUP_BYTES or manifest_info.file_size > 1024 * 1024:
                    raise ValueError('Backup archive contains an oversized file.')
                fixture_bytes = archive.read(fixture_info)
                manifest = json.loads(archive.read(manifest_info))
                media_manifest = manifest.get('media_files', []) if isinstance(manifest, dict) else []
                total_media_size = 0
                for media_info in media_manifest:
                    storage_path = media_info.get('path', '')
                    normalized_path = storage_path.replace('\\', '/')
                    path_parts = normalized_path.split('/')
                    if (
                        not normalized_path.startswith('customers/')
                        or normalized_path.startswith('/')
                        or ':' in normalized_path
                        or any(part in ['', '.', '..'] for part in path_parts)
                    ):
                        raise ValueError('Backup archive contains an unsafe document path.')
                    archive_name = f'media/{storage_path}'
                    entry = archive.getinfo(archive_name)
                    if entry.file_size > MAX_BACKUP_BYTES:
                        raise ValueError('A document in the backup exceeds the size limit.')
                    total_media_size += entry.file_size
                    if total_media_size > MAX_BACKUP_BYTES:
                        raise ValueError('Total customer documents in the backup exceed the size limit.')
                    media_content = archive.read(entry)
                    if len(media_content) != media_info.get('size') or hashlib.sha256(media_content).hexdigest() != media_info.get('sha256'):
                        raise ValueError(f'Customer document checksum verification failed: {storage_path}')
                    media_payloads[storage_path] = media_content
                if fixture_info.file_size + manifest_info.file_size + total_media_size > MAX_BACKUP_BYTES:
                    raise ValueError('Uncompressed backup contents exceed the size limit.')
        except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as error:
            raise ValueError('The ZIP backup is invalid or missing required files.') from error
        if len(fixture_bytes) > MAX_BACKUP_BYTES:
            raise ValueError('Backup fixture exceeds the 100 MB limit.')
        actual_hash = hashlib.sha256(fixture_bytes).hexdigest()
        if not isinstance(manifest, dict) or manifest.get('fixture_sha256') != actual_hash:
            raise ValueError('Backup checksum verification failed.')
    elif filename.endswith('.json'):
        fixture_bytes = content
    else:
        raise ValueError('Upload a .zip backup archive or a Django .json fixture.')

    try:
        fixture = json.loads(fixture_bytes)
        if not isinstance(fixture, list) or any(
            not isinstance(row, dict)
            or row.get('model') not in FIXTURE_MODELS
            or not isinstance(row.get('fields'), dict)
            for row in fixture
        ):
            raise ValueError('Fixture contains an unsupported data model.')
        objects = list(serializers.deserialize('json', fixture_bytes.decode('utf-8')))
    except (json.JSONDecodeError, UnicodeDecodeError, serializers.SerializerDoesNotExist, KeyError, TypeError) as error:
        raise ValueError('Backup fixture is not valid Django JSON.') from error

    User = get_user_model()
    inserted = 0
    skipped = 0
    allowed_objects = [entry for entry in objects if entry.object._meta.label_lower != 'auth.user']
    users = [entry for entry in objects if entry.object._meta.label_lower == 'auth.user']

    with transaction.atomic():
        media_restored = 0
        for storage_path, media_content in media_payloads.items():
            if not default_storage.exists(storage_path):
                default_storage.save(storage_path, ContentFile(media_content))
                media_restored += 1
        for entry in users:
            user = entry.object
            if User.objects.filter(pk=user.pk).exists():
                skipped += 1
                continue
            if User.objects.filter(username=user.username).exists():
                user.username = f'{user.username[:120]}-restored-{user.pk}'
            user.set_unusable_password()
            user.is_active = False
            user.is_staff = False
            user.is_superuser = False
            try:
                with transaction.atomic():
                    user.save(force_insert=True)
                inserted += 1
            except IntegrityError:
                skipped += 1

        for entry in allowed_objects:
            instance = entry.object
            model = instance.__class__
            if model._default_manager.filter(pk=instance.pk).exists():
                skipped += 1
                continue
            try:
                with transaction.atomic():
                    entry.save()
                inserted += 1
            except IntegrityError:
                skipped += 1

    fixture_media_paths = {
        row.get('fields', {}).get(field)
        for row in fixture
        for field in ['photo', 'nic_image', 'identity_document', 'guarantor_identity_document']
        if row.get('fields', {}).get(field)
    }
    missing_media = sum(
        1 for path in fixture_media_paths
        if path not in media_payloads and not default_storage.exists(path)
    )
    return {'inserted': inserted, 'skipped': skipped, 'media_restored': media_restored, 'missing_media': missing_media}