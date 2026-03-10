"""
Pay Service — Assignment 06

Endpoints:
  POST /api/pay/reserve/  — Step 2 of Saga: reserve / hold payment
  POST /api/pay/confirm/  — Confirm the hold (charge customer)
  POST /api/pay/cancel/   — Compensation: release the payment hold
  GET  /health/           — Liveness probe
"""
import logging
from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response

logger = logging.getLogger(__name__)

# In-memory payment reservations  { order_id: status }
PAYMENTS: dict = {}


class ReservePayment(APIView):
    """Step 2 of Saga: hold the funds for an order."""
    def post(self, request):
        order_id    = request.data.get('order_id')
        amount      = request.data.get('amount', 0)
        customer_id = request.data.get('customer_id')

        if not order_id:
            return Response({'error': 'order_id is required'}, status=400)

        PAYMENTS[order_id] = {'order_id': order_id, 'amount': amount,
                              'customer_id': customer_id, 'status': 'RESERVED'}
        logger.info('[PAY] Payment reserved: order=%s amount=%s', order_id, amount)
        return Response({'status': 'PAYMENT_RESERVED', 'order_id': order_id})


class ConfirmPayment(APIView):
    """Confirm (charge) a previously reserved payment."""
    def post(self, request):
        order_id = request.data.get('order_id')
        if order_id in PAYMENTS:
            PAYMENTS[order_id]['status'] = 'CONFIRMED'
            logger.info('[PAY] Payment confirmed: order=%s', order_id)
            return Response({'status': 'PAYMENT_CONFIRMED', 'order_id': order_id})
        return Response({'error': 'Reservation not found'}, status=404)


class CancelPayment(APIView):
    """Saga compensation: cancel/release a payment reservation."""
    def post(self, request):
        order_id = request.data.get('order_id')
        if order_id in PAYMENTS:
            PAYMENTS[order_id]['status'] = 'CANCELLED'
            logger.info('[PAY][COMPENSATE] Payment cancelled: order=%s', order_id)
            return Response({'status': 'PAYMENT_CANCELLED', 'order_id': order_id})
        return Response({'error': 'Reservation not found'}, status=404)


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'pay-service', 'status': 'healthy'})


urlpatterns = [
    path('api/pay/reserve/', ReservePayment.as_view()),
    path('api/pay/confirm/', ConfirmPayment.as_view()),
    path('api/pay/cancel/',  CancelPayment.as_view()),
    path('health/',          HealthView.as_view()),
]
