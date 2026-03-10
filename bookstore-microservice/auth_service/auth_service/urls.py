from django.contrib import admin
from django.urls import path
from app.views import RegisterView, LoginView, ValidateTokenView, HealthView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/register/', RegisterView.as_view()),
    path('api/auth/login/', LoginView.as_view()),
    path('api/auth/validate/', ValidateTokenView.as_view()),
    path('health/', HealthView.as_view()),
]
