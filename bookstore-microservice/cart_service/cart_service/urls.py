from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response
import requests

CART_STORE: dict = {}  # { customer_id: [items] }


class CreateCart(APIView):
    def post(self, request):
        cus_id = request.data.get('customer_id')
        CART_STORE[cus_id] = []
        return Response({'status': 'Cart created'})


class AddItem(APIView):
    def post(self, request):
        book_id = request.data.get('book_id')
        cus_id  = request.data.get('customer_id')

        _use_docker = __import__('os').environ.get('USE_DOCKER_HOSTNAMES', 'false').lower() == 'true'
        _book_host = 'book-service:8000' if _use_docker else 'localhost:8002'
        try:
            res = requests.get(f'http://{_book_host}/api/books/{book_id}/', timeout=5)
        except Exception:
            return Response({'error': 'Book service unavailable'}, status=503)
        if res.status_code != 200:
            return Response({'error': 'Book not found'}, status=404)

        book_data = res.json()
        item = {
            'book_id':    book_id,
            'book_title': book_data.get('title', ''),
            'author':     book_data.get('author', ''),
            'price':      book_data.get('price', 0),
        }
        key = str(cus_id)
        if key not in CART_STORE:
            CART_STORE[key] = []
        CART_STORE[key].append(item)
        return Response({'status': 'Added', 'cart': CART_STORE[key]})


class GetCart(APIView):
    def get(self, request, customer_id):
        items = CART_STORE.get(str(customer_id), [])
        return Response({'customer_id': customer_id, 'items': items, 'count': len(items)})

    def delete(self, request, customer_id):
        CART_STORE.pop(str(customer_id), None)
        return Response({'status': 'Cart cleared'})


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'cart-service', 'status': 'healthy'})


urlpatterns = [
    path('api/carts/',                      CreateCart.as_view()),
    path('api/cart-items/',                 AddItem.as_view()),
    path('api/cart/<customer_id>/',         GetCart.as_view()),
    path('health/',                         HealthView.as_view()),
]
