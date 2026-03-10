from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response

# In-memory book catalogue (supports full CRUD)
_BOOKS_DATA = [
    {"id": 1, "title": "Microservices Design",        "author": "Sam Newman",         "price": 185000, "stock": 10},
    {"id": 2, "title": "Django for Beginners",        "author": "William Vincent",    "price": 120000, "stock": 5},
    {"id": 3, "title": "Clean Architecture",          "author": "Robert Martin",      "price": 165000, "stock": 8},
    {"id": 4, "title": "Đắc Nhân Tâm",               "author": "Dale Carnegie",      "price": 68000,  "stock": 20},
    {"id": 5, "title": "Nhà Giả Kim",                "author": "Paulo Coelho",       "price": 79000,  "stock": 15},
    {"id": 6, "title": "Tư Duy Nhanh Và Chậm",       "author": "Daniel Kahneman",   "price": 135000, "stock": 12},
    {"id": 7, "title": "Sapiens: Lược Sử Loài Người","author": "Yuval Noah Harari", "price": 189000, "stock": 9},
    {"id": 8, "title": "Atomic Habits",              "author": "James Clear",        "price": 99000,  "stock": 18},
    {"id": 9, "title": "The Pragmatic Programmer",   "author": "David Thomas",       "price": 210000, "stock": 6},
]
# Use a dict keyed by id for O(1) lookup; keep insertion order (Python 3.7+)
BOOKS: dict = {b["id"]: b for b in _BOOKS_DATA}
_next_id = max(BOOKS.keys()) + 1


class BookList(APIView):
    """
    GET  /api/books/  — list all books
    POST /api/books/  — create a new book (staff only)
    Body: { title, author, price, stock }
    """
    def get(self, request):
        return Response(list(BOOKS.values()))

    def post(self, request):
        global _next_id
        title  = request.data.get('title', '').strip()
        author = request.data.get('author', '').strip()
        price  = request.data.get('price', 0)
        stock  = request.data.get('stock', 0)

        if not title or not author:
            return Response({'error': 'title and author are required'}, status=400)

        book = {'id': _next_id, 'title': title, 'author': author,
                'price': int(price), 'stock': int(stock)}
        BOOKS[_next_id] = book
        _next_id += 1
        return Response(book, status=201)


class BookDetail(APIView):
    """
    GET    /api/books/<pk>/  — book detail
    PUT    /api/books/<pk>/  — update book fields (staff only)
    DELETE /api/books/<pk>/  — remove book (staff only)
    """
    def get(self, request, pk):
        book = BOOKS.get(pk)
        if book:
            return Response(book)
        return Response({'error': 'Not found'}, status=404)

    def put(self, request, pk):
        book = BOOKS.get(pk)
        if not book:
            return Response({'error': 'Not found'}, status=404)
        # Update only provided fields
        for field in ('title', 'author', 'price', 'stock'):
            if field in request.data:
                val = request.data[field]
                book[field] = int(val) if field in ('price', 'stock') else str(val).strip()
        BOOKS[pk] = book
        return Response(book)

    def delete(self, request, pk):
        if pk not in BOOKS:
            return Response({'error': 'Not found'}, status=404)
        del BOOKS[pk]
        return Response({'status': 'deleted', 'id': pk})


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'book-service', 'status': 'healthy'})


urlpatterns = [
    path('api/books/',          BookList.as_view()),
    path('api/books/<int:pk>/', BookDetail.as_view()),
    path('health/',             HealthView.as_view()),
]
