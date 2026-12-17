from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from django.http import HttpResponse
from pathlib import Path


def index(request, path=''):
    # Serve the compiled frontend from the project root frontend/build folder.
    build_index = Path(__file__).resolve().parents[2] / 'frontend' / 'build' / 'index.html'
    if build_index.exists():
        return HttpResponse(build_index.read_text(), content_type='text/html')
    return HttpResponse('<h1>Loan System</h1><p>No frontend build found.</p>')


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('core.urls')),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('', index),
    path('<path:path>', index),
]
