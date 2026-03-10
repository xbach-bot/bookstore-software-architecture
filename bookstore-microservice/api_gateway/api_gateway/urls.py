from django.contrib import admin
from django.urls import path
from .views import (
    BookDetailView, AddReviewView, HomeView,
    LoginView, RegisterView, LogoutView,
    AddToCartView, CartView, CheckoutView, MyOrdersView,
    HealthView, MetricsView, AdminDashboardView,
    AdminAddBookView, AdminEditBookView, AdminDeleteBookView,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', HomeView.as_view(), name='home'),

    # --- Auth ---
    path('login/',    LoginView.as_view(),    name='login'),
    path('register/', RegisterView.as_view(), name='register'),
    path('logout/',   LogoutView.as_view(),   name='logout'),

    # --- Shop ---
    path('add-to-cart/<int:book_id>/', AddToCartView.as_view(), name='add_cart'),
    path('cart/',     CartView.as_view(),     name='cart'),
    path('checkout/', CheckoutView.as_view(), name='checkout'),
    path('my-orders/', MyOrdersView.as_view(), name='my_orders'),

    path('book/<int:book_id>/',          BookDetailView.as_view(), name='book_detail'),
    path('add-review/<int:book_id>/',    AddReviewView.as_view(),  name='add_review'),

    # --- Admin / Staff book management ---
    path('admin-panel/',                       AdminDashboardView.as_view(), name='admin_panel'),
    path('admin/books/add/',                   AdminAddBookView.as_view(),   name='admin_add_book'),
    path('admin/books/<int:book_id>/edit/',    AdminEditBookView.as_view(),  name='admin_edit_book'),
    path('admin/books/<int:book_id>/delete/',  AdminDeleteBookView.as_view(), name='admin_delete_book'),

    # --- Observability ---
    path('health/',       HealthView.as_view(),         name='health'),
    path('metrics/',      MetricsView.as_view(),        name='metrics'),
]
