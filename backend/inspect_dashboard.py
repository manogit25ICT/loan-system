import os
import sys
import urllib.request

sys.path.insert(0, 'c:/Users/Administrator/Desktop/loan_system/backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'loan_system.settings')
import django

django.setup()
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import RefreshToken

user = User.objects.get(username='admin')
token = str(RefreshToken.for_user(user).access_token)
req = urllib.request.Request('http://127.0.0.1:8000/api/dashboard/summary/', headers={'Authorization': 'Bearer ' + token})
with urllib.request.urlopen(req) as r:
    print(r.status)
    print(r.read().decode())
