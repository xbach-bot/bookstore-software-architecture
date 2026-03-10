from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response


class RecommenderView(APIView):
    def get(self, request):
        # Placeholder: returns mock recommendations
        return Response({'recommendations': [], 'status': 'Recommender Service OK'})


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'recommender-ai-service', 'status': 'healthy'})


urlpatterns = [
    path('api/recommender/', RecommenderView.as_view()),
    path('health/',          HealthView.as_view()),
]
