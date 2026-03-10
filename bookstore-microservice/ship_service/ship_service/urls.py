"""
Ship Service — Assignment 06

Endpoints:
  POST /api/ship/reserve/  — Step 3 of Saga: reserve shipping slot
  POST /api/ship/confirm/  — Confirm shipping dispatch
  POST /api/ship/cancel/   — Compensation: release the shipping reservation
  GET  /health/            — Liveness probe
"""
import logging
from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response

logger = logging.getLogger(__name__)

# In-memory shipping reservations  { order_id: status }
SHIPMENTS: dict = {}


class ReserveShipping(APIView):
    """Step 3 of Saga: reserve a shipping slot for an order."""
    def post(self, request):
        order_id    = request.data.get('order_id')
        customer_id = request.data.get('customer_id')

        if not order_id:
            return Response({'error': 'order_id is required'}, status=400)

        SHIPMENTS[order_id] = {'order_id': order_id, 'customer_id': customer_id, 'status': 'RESERVED'}
        logger.info('[SHIP] Shipping reserved: order=%s', order_id)
        return Response({'status': 'SHIPPING_RESERVED', 'order_id': order_id})


class ConfirmShipping(APIView):
    """Confirm dispatch of a reserved shipment."""
    def post(self, request):
        order_id = request.data.get('order_id')
        if order_id in SHIPMENTS:
            SHIPMENTS[order_id]['status'] = 'DISPATCHED'
            logger.info('[SHIP] Shipping confirmed: order=%s', order_id)
            return Response({'status': 'SHIPPING_DISPATCHED', 'order_id': order_id})
        return Response({'error': 'Shipping reservation not found'}, status=404)


class CancelShipping(APIView):
    """Saga compensation: cancel a shipping reservation."""
    def post(self, request):
        order_id = request.data.get('order_id')
        if order_id in SHIPMENTS:
            SHIPMENTS[order_id]['status'] = 'CANCELLED'
            logger.info('[SHIP][COMPENSATE] Shipping cancelled: order=%s', order_id)
            return Response({'status': 'SHIPPING_CANCELLED', 'order_id': order_id})
        return Response({'error': 'Shipping reservation not found'}, status=404)


class HealthView(APIView):
    def get(self, request):
        return Response({'service': 'ship-service', 'status': 'healthy'})


urlpatterns = [
    path('api/ship/reserve/', ReserveShipping.as_view()),
    path('api/ship/confirm/', ConfirmShipping.as_view()),
    path('api/ship/cancel/',  CancelShipping.as_view()),
    path('health/',           HealthView.as_view()),
]
