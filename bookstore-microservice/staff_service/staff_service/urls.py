from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response


class StaffView(APIView):
    def get(self, request):
        return Response({'status': 'Staff Service OK'})


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'staff-service', 'status': 'healthy'})


urlpatterns = [
    path('api/staff/', StaffView.as_view()),
    path('health/',    HealthView.as_view()),
]
