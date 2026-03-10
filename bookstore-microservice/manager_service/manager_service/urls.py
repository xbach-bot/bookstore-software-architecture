from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response


class ManagerView(APIView):
    def get(self, request):
        return Response({'status': 'Manager Service OK'})


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'manager-service', 'status': 'healthy'})


urlpatterns = [
    path('api/manager/', ManagerView.as_view()),
    path('health/',      HealthView.as_view()),
]
