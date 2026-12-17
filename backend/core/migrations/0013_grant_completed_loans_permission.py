from django.db import migrations


def grant_completed_loans_to_payment_collectors(apps, schema_editor):
    Employee = apps.get_model('core', 'Employee')
    for employee in Employee.objects.filter(role='collector').iterator():
        permissions = list(employee.page_permissions or [])
        if 'payments' in permissions and 'completed-payments' not in permissions:
            permissions.append('completed-payments')
            employee.page_permissions = permissions
            employee.save(update_fields=['page_permissions'])


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0012_customer_is_active'),
    ]

    operations = [
        migrations.RunPython(grant_completed_loans_to_payment_collectors, migrations.RunPython.noop),
    ]