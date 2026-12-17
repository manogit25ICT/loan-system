from django.db import migrations


ALLOWED_COLLECTOR_PAGES = {
    'dashboard',
    'customers',
    'loans',
    'daily-loans',
    'weekly-loans',
    'monthly-loans',
    'assignments',
    'payments',
    'loan-calculator',
    'cash-in-hand',
    'loan-list',
    'reports',
    'people',
}


def remove_admin_pages_from_collectors(apps, schema_editor):
    Employee = apps.get_model('core', 'Employee')
    for employee in Employee.objects.filter(role='collector').iterator():
        permissions = employee.page_permissions or []
        employee.page_permissions = [page for page in permissions if page in ALLOWED_COLLECTOR_PAGES]
        employee.save(update_fields=['page_permissions'])


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0008_employee_page_permissions'),
    ]

    operations = [
        migrations.RunPython(remove_admin_pages_from_collectors, migrations.RunPython.noop),
    ]