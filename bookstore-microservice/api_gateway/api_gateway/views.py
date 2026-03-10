# File: api_gateway/api_gateway/views.py  (Assignment 06 — upgraded)
import time
import logging

from django.shortcuts import render, redirect
from django.views import View
from django.contrib import messages
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
import requests

logger = logging.getLogger('api_gateway')

# ---------------------------------------------------------------------------
# Service URLs — hỗ trợ cả Docker (service-name) và local (localhost:port)
# ---------------------------------------------------------------------------
import os as _os
_USE_DOCKER = _os.environ.get('USE_DOCKER_HOSTNAMES', 'false').lower() == 'true'

if _USE_DOCKER:
    AUTH_SERVICE       = "http://auth-service:8000/api/auth/"
    BOOK_SERVICE       = "http://book-service:8000/api/books/"
    CART_SERVICE       = "http://cart-service:8000/api/"
    ORDER_SERVICE      = "http://order-service:8000/api/orders/"
    CUSTOMER_SERVICE   = "http://customer-service:8000/api/customers/"
    REVIEW_SERVICE     = "http://comment-rate-service:8000/api/reviews/"
else:
    AUTH_SERVICE       = "http://localhost:8012/api/auth/"
    BOOK_SERVICE       = "http://localhost:8002/api/books/"
    CART_SERVICE       = "http://localhost:8003/api/"
    ORDER_SERVICE      = "http://localhost:8004/api/orders/"
    CUSTOMER_SERVICE   = "http://localhost:8001/api/customers/"
    REVIEW_SERVICE     = "http://localhost:8010/api/reviews/"


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _login_via_auth_service(email, password):
    """Delegate login to auth-service; returns (user_data, token) or (None, None)."""
    try:
        resp = requests.post(f"{AUTH_SERVICE}login/", json={"email": email, "password": password}, timeout=5)
        if resp.status_code == 200:
            body = resp.json()
            return body.get('data'), body.get('token')
    except Exception as e:
        logger.error('{"event": "auth_service_error", "detail": "%s"}', str(e))
    return None, None


# ---------------------------------------------------------------------------
# Authentication views
# ---------------------------------------------------------------------------

class LoginView(View):
    def get(self, request):
        return render(request, 'login.html')

    def post(self, request):
        email = request.POST.get('email', '')
        password = request.POST.get('password', '')

        user_data, token = _login_via_auth_service(email, password)

        if user_data and token:
            request.session['customer_id'] = user_data.get('id')
            request.session['customer_name'] = user_data.get('name', email.split('@')[0])
            request.session['jwt_token'] = token
            request.session['user_role'] = user_data.get('role', 'customer')
            messages.success(request, f"Xin chào, {request.session['customer_name']}!")
            logger.info('{"event": "login_success", "email": "%s", "role": "%s"}', email, user_data.get('role'))
            return redirect('home')
        else:
            logger.warning('{"event": "login_failed", "email": "%s"}', email)
            return render(request, 'login.html', {"error": "Sai email hoặc mật khẩu!"})


class RegisterView(View):
    def get(self, request):
        return render(request, 'register.html')

    def post(self, request):
        name     = request.POST.get('name', '')
        email    = request.POST.get('email', '')
        password = request.POST.get('password', '')

        # 1. Create customer record in customer-service
        cust_resp = None
        try:
            cust_resp = requests.post(CUSTOMER_SERVICE, json={"name": name, "email": email, "password": password}, timeout=5)
        except Exception:
            pass

        if cust_resp and cust_resp.status_code in (200, 201):
            cust_data = cust_resp.json()
            customer_id = cust_data.get('id')

            # 2. Register credentials in auth-service
            try:
                requests.post(
                    f"{AUTH_SERVICE}register/",
                    json={"email": email, "password": password, "role": "customer", "customer_id": customer_id},
                    timeout=5,
                )
            except Exception as e:
                logger.error('{"event": "auth_register_error", "detail": "%s"}', str(e))

            request.session['customer_id'] = customer_id
            request.session['customer_name'] = name
            request.session['user_role'] = 'customer'
            messages.success(request, "Đăng ký thành công!")
            return redirect('home')

        messages.error(request, "Đăng ký thất bại.")
        return redirect('register')


class LogoutView(View):
    def get(self, request):
        request.session.flush()
        return redirect('login')


# ---------------------------------------------------------------------------
# Shop views
# ---------------------------------------------------------------------------

class HomeView(View):
    def get(self, request):
        try:
            books = requests.get(BOOK_SERVICE, timeout=5).json()
        except Exception:
            books = []
        return render(request, 'home.html', {'books': books})


class AddToCartView(View):
    def post(self, request, book_id):
        cid = request.session.get('customer_id')
        if not cid:
            messages.warning(request, "Bạn cần đăng nhập để mua hàng!")
            return redirect('login')
        try:
            requests.post(f"{CART_SERVICE}cart-items/", json={"customer_id": cid, "book_id": book_id}, timeout=5)
            messages.success(request, "Đã thêm vào giỏ!")
        except Exception:
            messages.error(request, "Lỗi thêm giỏ hàng")
        return redirect('home')


class CartView(View):
    def get(self, request):
        cid = request.session.get('customer_id')
        if not cid:
            return redirect('login')
        items = []
        total = 0
        try:
            r = requests.get(f"{CART_SERVICE}cart/{cid}/", timeout=5)
            if r is not None and r.status_code == 200:
                items = r.json().get('items', [])
                total = sum(float(i.get('price', 0)) for i in items)
        except Exception:
            pass
        return render(request, 'cart.html', {'customer_id': cid, 'items': items, 'total': total})


class CheckoutView(View):
    def post(self, request):
        cid = request.session.get('customer_id')
        if not cid:
            return redirect('login')
        try:
            resp = requests.post(ORDER_SERVICE, json={"customer_id": cid, "amount": 200}, timeout=15)
            if resp.status_code == 200:
                result = resp.json()
                # Clear the cart after a successful order
                try:
                    requests.delete(f"{CART_SERVICE}cart/{cid}/", timeout=5)
                except Exception:
                    pass
                messages.success(request, f"Đặt hàng thành công! Mã đơn: {result.get('order_id', 'N/A')}")
                return render(request, 'success.html', {'info': result})
            else:
                err = resp.json().get('error', 'Lỗi không xác định')
                messages.error(request, f"Đặt hàng thất bại: {err}")
        except Exception as e:
            messages.error(request, "Lỗi kết nối Order Service")
            logger.error('{"event": "checkout_error", "detail": "%s"}', str(e))
        return redirect('home')


class MyOrdersView(View):
    def get(self, request):
        cid = request.session.get('customer_id')
        if not cid:
            messages.warning(request, "Vui lòng đăng nhập để xem đơn hàng.")
            return redirect('login')

        orders = []
        try:
            resp = requests.get(ORDER_SERVICE, params={"customer_id": cid}, timeout=5)
            if resp.status_code == 200:
                orders = resp.json()
        except Exception:
            pass

        return render(request, 'my_orders.html', {'orders': orders})


class BookDetailView(View):
    def get(self, request, book_id):
        try:
            book = requests.get(f"{BOOK_SERVICE}{book_id}/", timeout=5).json()
        except Exception:
            book = {"title": "Lỗi tải sách", "price": 0}

        try:
            reviews = requests.get(f"{REVIEW_SERVICE}?book_id={book_id}", timeout=5).json()
        except Exception:
            reviews = []

        return render(request, 'book_detail.html', {'book': book, 'reviews': reviews})


class AddReviewView(View):
    def post(self, request, book_id):
        cid   = request.session.get('customer_id')
        cname = request.session.get('customer_name')
        if not cid:
            return redirect('login')

        data = {
            "book_id": book_id,
            "customer_id": cid,
            "customer_name": cname,
            "rating": request.POST.get('rating'),
            "comment": request.POST.get('comment'),
        }
        try:
            requests.post(REVIEW_SERVICE, json=data, timeout=5)
        except Exception:
            pass
        messages.success(request, "Cảm ơn bạn đã đánh giá!")
        return redirect(f'/book/{book_id}/')


# ---------------------------------------------------------------------------
# Observability views (API)
# ---------------------------------------------------------------------------

_start_time = time.time()
_request_counter = {'total': 0}


class HealthView(APIView):
    """GET /health/ — liveness probe."""
    def get(self, request):
        # Resolved health URLs: hỗ trợ cả local (localhost:xxxx) và Docker (service-name:8000)
        use_docker = _USE_DOCKER

        if use_docker:
            health_urls = {
                'auth-service':         "http://auth-service:8000/health/",
                'book-service':         "http://book-service:8000/health/",
                'order-service':        "http://order-service:8000/health/",
                'customer-service':     "http://customer-service:8000/health/",
                'comment-rate-service': "http://comment-rate-service:8000/health/",
            }
        else:
            health_urls = {
                'auth-service':         "http://localhost:8012/health/",
                'book-service':         "http://localhost:8002/health/",
                'order-service':        "http://localhost:8004/health/",
                'customer-service':     "http://localhost:8001/health/",
                'comment-rate-service': "http://localhost:8010/health/",
            }

        statuses = {}
        for name, url in health_urls.items():
            try:
                r = requests.get(url, timeout=2)
                statuses[name] = 'up' if r.status_code == 200 else 'degraded'
            except Exception:
                statuses[name] = 'down'

        overall = 'healthy' if all(v == 'up' for v in statuses.values()) else 'degraded'
        return Response({'status': overall, 'service': 'api-gateway', 'dependencies': statuses})


class MetricsView(APIView):
    """GET /metrics/ — basic application metrics."""
    def get(self, request):
        uptime_s = int(time.time() - _start_time)
        return Response({
            'service': 'api-gateway',
            'uptime_seconds': uptime_s,
            'total_requests': _request_counter['total'],
        })


# ---------------------------------------------------------------------------
# Admin Dashboard
# ---------------------------------------------------------------------------

_ADMIN_ROLES = {'manager', 'admin', 'staff'}

_HEALTH_CHECKS = [
    ('auth',         'auth-service',          8012),
    ('customer',     'customer-service',       8001),
    ('book',         'book-service',           8002),
    ('cart',         'cart-service',           8003),
    ('order',        'order-service',          8004),
    ('pay',          'pay-service',            8005),
    ('ship',         'ship-service',           8006),
    ('comment',      'comment-rate-service',   8010),
    ('catalog',      'catalog-service',        8009),
    ('recommender',  'recommender-ai-service', 8011),
    ('staff',        'staff-service',          8007),
    ('manager',      'manager-service',        8008),
]


class AdminDashboardView(View):
    """
    GET /admin-panel/
    Accessible to roles: manager, admin, staff.
    Aggregates data from all downstream services.
    """

    def get(self, request):
        role = request.session.get('user_role', '')
        if role not in _ADMIN_ROLES:
            messages.error(request, "Bạn không có quyền truy cập trang Admin.")
            return redirect('login')

        # -- Service health --------------------------------------------------
        service_health = []
        for key, name, port in _HEALTH_CHECKS:
            url = f"http://localhost:{port}/health/"
            try:
                r = requests.get(url, timeout=2)
                status = r.json().get('status', 'unknown') if r.status_code == 200 else 'down'
            except Exception:
                status = 'down'
            service_health.append({'name': name, 'port': port, 'status': status})

        # -- Customers -------------------------------------------------------
        customers = []
        try:
            r = requests.get(f"{CUSTOMER_SERVICE}", timeout=5)
            if r.status_code == 200:
                customers = r.json()
        except Exception:
            pass

        # -- Books -----------------------------------------------------------
        books = []
        try:
            r = requests.get(BOOK_SERVICE, timeout=5)
            if r.status_code == 200:
                books = r.json()
        except Exception:
            pass

        # -- Orders ----------------------------------------------------------
        orders = []
        try:
            r = requests.get(ORDER_SERVICE, timeout=5)
            if r.status_code == 200:
                orders = r.json()
        except Exception:
            pass
        total_revenue = sum(o.get('amount', 0) for o in orders if o.get('status') == 'CONFIRMED')

        # -- Reviews ---------------------------------------------------------
        reviews_raw = []
        try:
            r = requests.get(REVIEW_SERVICE, timeout=5)
            if r.status_code == 200:
                reviews_raw = r.json()
        except Exception:
            pass
        # Attach star lists for template rendering
        reviews = []
        for rv in reviews_raw:
            rating = int(rv.get('rating', 0))
            reviews.append({
                **rv,
                'stars': range(rating),
                'empty_stars': range(5 - rating),
            })

        return render(request, 'admin_dashboard.html', {
            'role': role,
            'service_health': service_health,
            'customers': customers,
            'books': books,
            'orders': orders,
            'reviews': reviews,
            'total_revenue': total_revenue,
        })


# ---------------------------------------------------------------------------
# Staff / Book Management views (admin panel)
# ---------------------------------------------------------------------------

class AdminAddBookView(View):
    """POST /admin/books/add/ — staff creates a new book."""
    def post(self, request):
        role = request.session.get('user_role', '')
        if role not in _ADMIN_ROLES:
            return redirect('login')
        payload = {
            'title':  request.POST.get('title', '').strip(),
            'author': request.POST.get('author', '').strip(),
            'price':  request.POST.get('price', 0),
            'stock':  request.POST.get('stock', 0),
        }
        try:
            resp = requests.post(BOOK_SERVICE.rstrip('/books/') + '/books/', json=payload, timeout=5)
            if resp.status_code in (200, 201):
                messages.success(request, f"Đã thêm sách: {payload['title']}")
            else:
                messages.error(request, f"Lỗi thêm sách: {resp.text}")
        except Exception as e:
            messages.error(request, f"Không kết nối được book-service: {e}")
        return redirect('admin_panel')


class AdminEditBookView(View):
    """POST /admin/books/<book_id>/edit/ — staff updates a book."""
    def post(self, request, book_id):
        role = request.session.get('user_role', '')
        if role not in _ADMIN_ROLES:
            return redirect('login')
        payload = {}
        for field in ('title', 'author', 'price', 'stock'):
            val = request.POST.get(field)
            if val is not None and val.strip():
                payload[field] = val.strip()
        try:
            resp = requests.put(f"{BOOK_SERVICE}{book_id}/", json=payload, timeout=5)
            if resp.status_code == 200:
                messages.success(request, f"Đã cập nhật sách #{book_id}")
            else:
                messages.error(request, f"Lỗi cập nhật sách: {resp.text}")
        except Exception as e:
            messages.error(request, f"Không kết nối được book-service: {e}")
        return redirect('admin_panel')


class AdminDeleteBookView(View):
    """POST /admin/books/<book_id>/delete/ — staff removes a book."""
    def post(self, request, book_id):
        role = request.session.get('user_role', '')
        if role not in _ADMIN_ROLES:
            return redirect('login')
        try:
            resp = requests.delete(f"{BOOK_SERVICE}{book_id}/", timeout=5)
            if resp.status_code in (200, 204):
                messages.success(request, f"Đã xóa sách #{book_id}")
            else:
                messages.error(request, f"Lỗi xóa sách: {resp.text}")
        except Exception as e:
            messages.error(request, f"Không kết nối được book-service: {e}")
        return redirect('admin_panel')