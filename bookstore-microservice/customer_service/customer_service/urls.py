from django.contrib import admin
from django.urls import path
from app.views import CustomerRegister, CustomerLogin, HealthView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/customers/', CustomerRegister.as_view()),
    path('api/customers/login/', CustomerLogin.as_view()),
    path('health/', HealthView.as_view()),
]
