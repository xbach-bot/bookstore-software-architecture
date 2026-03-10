from django.contrib import admin
from django.urls import path
from app.views import ReviewListCreate
from rest_framework.views import APIView
from rest_framework.response import Response


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'comment-rate-service', 'status': 'healthy'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/reviews/', ReviewListCreate.as_view()),
    path('health/',      HealthView.as_view()),
]
