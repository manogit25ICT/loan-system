# Loan Collection System

Professional Django + React loan, payment, collection, reporting, backup, and staff-management system.

## Local quick-start

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python create_admin.py
python manage.py runserver 0.0.0.0:8000
```

In another terminal:

```powershell
cd frontend
npm install
npm start
```

The local frontend uses `http://localhost:3000` and the local API uses `http://localhost:8000/api`.

## Railway deployment

1. Push this repository to GitHub.
2. In Railway, select **New Project → Deploy from GitHub repo**.
3. Add a PostgreSQL database and connect `DATABASE_URL` to the Django service.
4. Set these variables:

```text
DJANGO_SECRET_KEY=<long-random-secret>
DEBUG=false
ALLOWED_HOSTS=.railway.app,.up.railway.app
CSRF_TRUSTED_ORIGINS=https://<your-service>.up.railway.app
DJANGO_ADMIN_USERNAME=admin
DJANGO_ADMIN_PASSWORD=<strong-admin-password>
DJANGO_ADMIN_EMAIL=admin@example.com
MEDIA_ROOT=/data/media
```

5. Add a Railway volume mounted at `/data` for uploaded customer documents.
6. Deploy. The Dockerfile builds React and serves it from Django on the same Railway HTTPS URL.

A current Railway example is `https://<service>.up.railway.app` after deployment.
