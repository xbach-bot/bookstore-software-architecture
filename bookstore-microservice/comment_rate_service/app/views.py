from rest_framework.views import APIView
from rest_framework.response import Response
from .models import Review
from .serializers import ReviewSerializer

class ReviewListCreate(APIView):
    def get(self, request):
        # Lọc review theo book_id nếu có
        book_id = request.query_params.get('book_id')
        if book_id:
            reviews = Review.objects.filter(book_id=book_id).order_by('-created_at')
        else:
            reviews = Review.objects.all()
        serializer = ReviewSerializer(reviews, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = ReviewSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)