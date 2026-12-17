import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'loan_system.settings')
django.setup()

from django.contrib.auth.models import User

def ensure_admin():
    username = os.getenv('DJANGO_ADMIN_USERNAME', 'admin')
    password = os.getenv('DJANGO_ADMIN_PASSWORD', 'adminpass')
    email = os.getenv('DJANGO_ADMIN_EMAIL', 'admin@example.com')
    if not User.objects.filter(username=username).exists():
        User.objects.create_superuser(username, email, password)
        print(f'Created superuser {username}')
    else:
        print('Admin user already exists')

if __name__ == '__main__':
    ensure_admin()
