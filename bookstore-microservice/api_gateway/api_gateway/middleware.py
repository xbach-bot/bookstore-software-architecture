"""
API Gateway Middleware — Assignment 06

Three middleware classes:
  1. RequestLoggingMiddleware  — structured log for every request/response
  2. RateLimitMiddleware       — 100 req/minute per IP (in-memory, resets per minute)
  3. JWTAuthMiddleware         — validates Bearer token and enriches request with user info
"""
import time
import logging
import threading
import jwt
from collections import defaultdict

from django.http import JsonResponse
from django.conf import settings

logger = logging.getLogger('api_gateway')

# ---------------------------------------------------------------------------
# 1. Request Logging Middleware
# ---------------------------------------------------------------------------

class RequestLoggingMiddleware:
    """Log every inbound request and its response status + latency."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.time()
        response = self.get_response(request)
        duration_ms = int((time.time() - start) * 1000)

        logger.info(
            '{"event": "http_request", "method": "%s", "path": "%s", '
            '"status": %d, "duration_ms": %d, "ip": "%s"}',
            request.method,
            request.path,
            response.status_code,
            duration_ms,
            _get_client_ip(request),
        )
        return response


# ---------------------------------------------------------------------------
# 2. Rate Limiting Middleware
# ---------------------------------------------------------------------------

_rate_lock = threading.Lock()
_request_counts: dict = defaultdict(lambda: {'count': 0, 'window_start': 0.0})

RATE_LIMIT = getattr(settings, 'RATE_LIMIT_PER_MINUTE', 100)


class RateLimitMiddleware:
    """Sliding-window rate limiter: max RATE_LIMIT_PER_MINUTE requests per IP per minute."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = _get_client_ip(request)
        now = time.time()

        with _rate_lock:
            bucket = _request_counts[ip]
            # Reset window if more than 60 seconds have passed
            if now - bucket['window_start'] > 60:
                bucket['count'] = 0
                bucket['window_start'] = now

            bucket['count'] += 1
            current = bucket['count']

        if current > RATE_LIMIT:
            logger.warning('{"event": "rate_limit_exceeded", "ip": "%s", "count": %d}', ip, current)
            return JsonResponse(
                {'error': 'Too many requests. Please slow down.'},
                status=429,
            )

        response = self.get_response(request)
        return response


# ---------------------------------------------------------------------------
# 3. JWT Authentication Middleware
# ---------------------------------------------------------------------------

# Paths that do NOT require a valid JWT (login/register pages, health, static)
PUBLIC_PATHS = getattr(settings, 'JWT_PUBLIC_PATHS', [
    '/login/', '/register/', '/health/', '/metrics/', '/admin/',
    '/favicon.ico',
])

JWT_SECRET_KEY = getattr(settings, 'JWT_SECRET_KEY', 'bookstore-jwt-shared-secret-key-2026')
JWT_ALGORITHM  = getattr(settings, 'JWT_ALGORITHM', 'HS256')


class JWTAuthMiddleware:
    """
    For API calls (Authorization: Bearer <token>) this middleware:
      - Decodes and verifies the token locally (no round-trip to auth-service)
      - Attaches request.jwt_user with {user_id, email, role, customer_id}
      - Returns 401 for invalid/expired tokens on protected API paths

    For browser/session based requests it simply passes through (session auth
    is handled per-view in views.py).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Skip public paths
        for pub in PUBLIC_PATHS:
            if request.path.startswith(pub):
                request.jwt_user = None
                return self.get_response(request)

        auth_header = request.META.get('HTTP_AUTHORIZATION', '')
        if auth_header.startswith('Bearer '):
            token = auth_header[len('Bearer '):]
            payload = _decode_token(token)
            if payload is None:
                return JsonResponse({'error': 'Invalid or expired token'}, status=401)
            request.jwt_user = payload
        else:
            # No Bearer token — mark as anonymous; individual views decide if auth is required
            request.jwt_user = None

        return self.get_response(request)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_client_ip(request):
    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded_for:
        return forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def _decode_token(token: str):
    """Decode a JWT and return its payload, or None on any error."""
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        logger.warning('{"event": "jwt_expired"}')
        return None
    except jwt.InvalidTokenError:
        logger.warning('{"event": "jwt_invalid"}')
        return None
