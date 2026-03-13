# File: customer_service/app/views.py  (Assignment 06 — upgraded)
import json
import logging
import os

from django.contrib.auth.hashers import make_password, check_password
from rest_framework.views import APIView
from rest_framework.response import Response
import requests

from .models import Customer, FullName, Address
from .serializers import CustomerSerializer

logger = logging.getLogger(__name__)

# Hỗ trợ cả Docker (service-name) và local (localhost:port)
_USE_DOCKER = os.environ.get('USE_DOCKER_HOSTNAMES', 'false').lower() == 'true'
AUTH_SERVICE_REGISTER  = "http://auth-service:8000/api/auth/register/"  if _USE_DOCKER else "http://localhost:8012/api/auth/register/"
RABBITMQ_HOST          = "rabbitmq" if _USE_DOCKER else "localhost"


class CustomerRegister(APIView):
    """
    POST /api/customers/
    Tạo Customer với mật khẩu đã hash, publish RabbitMQ event và đăng ký auth credentials.
    """
    def post(self, request):
        data = request.data.copy()

        raw_password = data.get('password', '')
        data['password'] = make_password(raw_password)

        # Tự động tạo FullName từ trường name nếu không có full_name
        if 'full_name' not in data and data.get('name'):
            parts = data['name'].strip().split(' ', 1)
            data['full_name'] = {
                'last_name': parts[0],
                'first_name': parts[1] if len(parts) > 1 else '',
            }

        serializer = CustomerSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        customer = serializer.save()
        logger.info('New customer registered: id=%s email=%s', customer.id, customer.email)

        # --- Đăng ký credentials vào Auth Service ---
        try:
            requests.post(
                AUTH_SERVICE_REGISTER,
                json={
                    'email': customer.email,
                    'password': raw_password,
                    'role': 'customer',
                    'customer_id': customer.id,
                },
                timeout=5,
            )
            logger.info('Auth credentials created for customer id=%s', customer.id)
        except Exception as exc:
            logger.warning('Auth-service unavailable: %s', exc)

        # --- Event Bus: thông báo cart-service qua RabbitMQ ---
        try:
            import pika
            params = pika.ConnectionParameters(
                host=RABBITMQ_HOST,
                connection_attempts=1,
                retry_delay=0,
                socket_timeout=1,
                blocked_connection_timeout=1,
            )
            connection = pika.BlockingConnection(params)
            channel = connection.channel()
            channel.queue_declare(queue='cart_creation_queue', durable=True)
            channel.basic_publish(
                exchange='',
                routing_key='cart_creation_queue',
                body=json.dumps({'customer_id': customer.id, 'customer_name': customer.name}),
                properties=pika.BasicProperties(delivery_mode=2),
            )
            connection.close()
            logger.info('[RabbitMQ] cart_creation_queue event sent for customer id=%s', customer.id)
        except Exception as exc:
            logger.warning('[RabbitMQ] Could not publish event (not critical): %s', exc)

        return Response(CustomerSerializer(customer).data, status=201)


class CustomerLogin(APIView):
    """
    POST /api/customers/login/
    Xác thực bằng hashed password.
    """
    def post(self, request):
        email    = request.data.get('email', '')
        password = request.data.get('password', '')

        try:
            user = Customer.objects.get(email=email)
        except Customer.DoesNotExist:
            return Response({'status': 'fail', 'message': 'Email not found'}, status=404)

        if not check_password(password, user.password):
            return Response({'status': 'fail', 'message': 'Wrong password'}, status=401)

        logger.info('Customer login: id=%s email=%s', user.id, user.email)
        return Response({
            'status': 'success',
            'data': {'id': user.id, 'name': user.name, 'email': user.email},
        })


class HealthView(APIView):
    """GET /health/"""
    def get(self, request):
        from django.db import connection as db_conn
        db_ok = True
        try:
            db_conn.ensure_connection()
        except Exception:
            db_ok = False
        return Response({
            'service': 'customer-service',
            'status': 'healthy' if db_ok else 'degraded',
            'database': 'connected' if db_ok else 'error',
        })


class CustomerRegister(APIView):
    """
    GET  /api/customers/       — list all customers (admin use)
    POST /api/customers/       — create a new customer
    """
    def get(self, request):
        customers = Customer.objects.all().values('id', 'name', 'email')
        return Response(list(customers))

    def post(self, request):
        data = request.data.copy()

        # Hash password before storing
        raw_password = data.get('password', '')
        data['password'] = make_password(raw_password)

        serializer = CustomerSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        customer = serializer.save()
        logger.info('New customer registered: id=%s email=%s', customer.id, customer.email)

        # --- Publish to Auth Service (register credentials) ---
        try:
            requests.post(
                AUTH_SERVICE_REGISTER,
                json={
                    'email': customer.email,
                    'password': raw_password,
                    'role': 'customer',
                    'customer_id': customer.id,
                },
                timeout=5,
            )
            logger.info('Auth credentials created for customer id=%s', customer.id)
        except Exception as exc:
            logger.warning('Auth-service unavailable: %s', exc)

        # --- Event Bus: notify cart-service via RabbitMQ ---
        try:
            connection = pika.BlockingConnection(pika.ConnectionParameters('rabbitmq'))
            channel = connection.channel()
            channel.queue_declare(queue='cart_creation_queue', durable=True)
            channel.basic_publish(
                exchange='',
                routing_key='cart_creation_queue',
                body=json.dumps({'customer_id': customer.id, 'customer_name': customer.name}),
                properties=pika.BasicProperties(delivery_mode=2),  # persistent message
            )
            connection.close()
            logger.info('[RabbitMQ] cart_creation_queue event sent for customer id=%s', customer.id)
        except Exception as exc:
            logger.warning('[RabbitMQ] Could not publish event: %s', exc)

        return Response(CustomerSerializer(customer).data, status=201)


class CustomerLogin(APIView):
    """
    POST /api/customers/login/
    Validates credentials using hashed passwords (legacy endpoint).
    For full JWT login use auth-service directly.
    """
    def post(self, request):
        email    = request.data.get('email', '')
        password = request.data.get('password', '')

        try:
            user = Customer.objects.get(email=email)
        except Customer.DoesNotExist:
            return Response({'status': 'fail', 'message': 'Email not found'}, status=404)

        if not check_password(password, user.password):
            return Response({'status': 'fail', 'message': 'Wrong password'}, status=401)

        logger.info('Customer login: id=%s email=%s', user.id, user.email)
        return Response({
            'status': 'success',
            'data': {'id': user.id, 'name': user.name, 'email': user.email},
        })


class HealthView(APIView):
    """GET /health/"""
    def get(self, request):
        from django.db import connection as db_conn
        db_ok = True
        try:
            db_conn.ensure_connection()
        except Exception:
            db_ok = False
        return Response({
            'service': 'customer-service',
            'status': 'healthy' if db_ok else 'degraded',
            'database': 'connected' if db_ok else 'error',
        })
