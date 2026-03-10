import jwt
import datetime
import logging

from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import AuthUser
from .serializers import AuthUserSerializer

logger = logging.getLogger(__name__)


def _issue_token(user):
    """Create a signed JWT containing user identity and role."""
    payload = {
        'user_id': user.id,
        'email': user.email,
        'role': user.role,
        'customer_id': user.customer_id,
        'iat': datetime.datetime.utcnow(),
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=settings.JWT_EXPIRY_HOURS),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token


class RegisterView(APIView):
    """
    POST /api/auth/register/
    Body: { email, password, name, role (optional), customer_id (optional) }
    Returns: { token, user_id, role }
    """
    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        password = request.data.get('password', '')
        role = request.data.get('role', 'customer')
        customer_id = request.data.get('customer_id')

        if not email or not password:
            return Response({'error': 'Email and password are required'}, status=status.HTTP_400_BAD_REQUEST)

        if AuthUser.objects.filter(email=email).exists():
            return Response({'error': 'Email already registered'}, status=status.HTTP_409_CONFLICT)

        if role not in dict(AuthUser._meta.get_field('role').choices):
            role = 'customer'

        user = AuthUser(email=email, role=role, customer_id=customer_id)
        user.set_password(password)
        user.save()

        token = _issue_token(user)
        logger.info(f"Registered user email={email} role={role} customer_id={customer_id}")
        return Response({'token': token, 'user_id': user.id, 'role': user.role}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """
    POST /api/auth/login/
    Body: { email, password }
    Returns: { status, token, data: { id, email, role, customer_id } }
    """
    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        password = request.data.get('password', '')

        try:
            user = AuthUser.objects.get(email=email)
        except AuthUser.DoesNotExist:
            logger.warning(f"Login failed: email={email} not found")
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_active:
            return Response({'error': 'Account is disabled'}, status=status.HTTP_403_FORBIDDEN)

        if not user.verify_password(password):
            logger.warning(f"Login failed: wrong password for email={email}")
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        token = _issue_token(user)
        logger.info(f"Login successful: email={email} role={user.role}")
        return Response({
            'status': 'success',
            'token': token,
            'data': {
                'id': user.customer_id or user.id,
                'email': user.email,
                'role': user.role,
                'customer_id': user.customer_id,
            }
        })


class ValidateTokenView(APIView):
    """
    POST /api/auth/validate/
    Body: { token }
    Returns: { valid: true/false, payload } — used by API Gateway for token introspection
    """
    def post(self, request):
        token = request.data.get('token', '')
        if not token:
            return Response({'valid': False, 'error': 'No token provided'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
            return Response({'valid': True, 'payload': payload})
        except jwt.ExpiredSignatureError:
            return Response({'valid': False, 'error': 'Token expired'}, status=status.HTTP_401_UNAUTHORIZED)
        except jwt.InvalidTokenError as e:
            return Response({'valid': False, 'error': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)


class HealthView(APIView):
    """GET /health/ — liveness probe for orchestration/monitoring."""
    def get(self, request):
        from django.db import connection as db_conn
        db_ok = True
        try:
            db_conn.ensure_connection()
        except Exception:
            db_ok = False

        return Response({
            'service': 'auth-service',
            'status': 'healthy' if db_ok else 'degraded',
            'database': 'connected' if db_ok else 'error',
        })
