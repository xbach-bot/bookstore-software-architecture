"""
Order Service — Saga Orchestrator (Assignment 06)

Order creation follows the Saga pattern:
  Step 1  — Create order record (status=PENDING)
  Step 2  — Reserve payment  via pay-service  (REST — synchronous, saga needs the result)
  Step 3  — Reserve shipping via ship-service (REST — synchronous, saga needs the result)
  Step 4  — Confirm order    (status=CONFIRMED) → publish 'order.confirmed' event to Event Bus
  Step 5  — Compensate on failure              → publish 'order.cancelled' event to Event Bus

Event Bus (RabbitMQ):
  Exchange : order_events  (fanout, durable)
  Consumers: pay-consumer  listens on queue 'pay_order_events'
             ship-consumer listens on queue 'ship_order_events'
  Events published:
    • order.confirmed  — pay/ship services confirm/charge the reservation
    • order.cancelled  — pay/ship services release the reservation
"""
import uuid
import json
import logging
import os
from datetime import datetime

import pika
from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response
import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-memory order store (replace with DB model in production)
# ---------------------------------------------------------------------------
ORDERS: dict = {}   # { order_id: { id, customer_id, amount, status, created_at } }

_USE_DOCKER   = os.environ.get('USE_DOCKER_HOSTNAMES', 'false').lower() == 'true'
PAY_SERVICE   = "http://pay-service:8000/api/pay/"   if _USE_DOCKER else "http://localhost:8005/api/pay/"
SHIP_SERVICE  = "http://ship-service:8000/api/ship/" if _USE_DOCKER else "http://localhost:8006/api/ship/"
RABBITMQ_HOST = "rabbitmq" if _USE_DOCKER else "127.0.0.1"  # 127.0.0.1 tránh pika thử IPv6 trước

# RabbitMQ fanout exchange — all order domain events are published here
ORDER_EVENTS_EXCHANGE = "order_events"


# ---------------------------------------------------------------------------
# Saga Orchestrator
# ---------------------------------------------------------------------------

class SagaOrchestrator:
    """
    Executes the order-creation saga with full compensation logic.

    Usage:
        saga   = SagaOrchestrator(customer_id, amount)
        result = saga.execute()   # returns (order_id, response_dict)
    """

    def __init__(self, customer_id, amount):
        self.customer_id = customer_id
        self.amount = amount
        self.order_id = str(uuid.uuid4())[:8].upper()
        self._payment_reserved = False
        self._shipping_reserved = False

    # ------------------------------------------------------------------
    # Public entry-point
    # ------------------------------------------------------------------

    def execute(self):
        logger.info('[SAGA] Starting order saga for customer=%s order=%s', self.customer_id, self.order_id)

        # Step 1 — Create order (PENDING)
        self._step_create_order()

        # Step 2 — Reserve payment
        if not self._step_reserve_payment():
            self._compensate()
            return self.order_id, {'error': 'Payment reservation failed', 'order_status': 'CANCELLED', 'order_id': self.order_id}

        # Step 3 — Reserve shipping
        if not self._step_reserve_shipping():
            self._compensate()
            return self.order_id, {'error': 'Shipping reservation failed', 'order_status': 'CANCELLED', 'order_id': self.order_id}

        # Step 4 — Confirm order
        self._step_confirm_order()

        return self.order_id, {
            'status': 'ORDER_CONFIRMED',
            'order_id': self.order_id,
            'customer_id': self.customer_id,
            'amount': self.amount,
        }

    # ------------------------------------------------------------------
    # Saga steps
    # ------------------------------------------------------------------

    def _step_create_order(self):
        ORDERS[self.order_id] = {
            'id': self.order_id,
            'customer_id': self.customer_id,
            'amount': self.amount,
            'status': 'PENDING',
            'created_at': datetime.utcnow().isoformat(),
        }
        logger.info('[SAGA][1] Order %s created (PENDING)', self.order_id)

    def _step_reserve_payment(self) -> bool:
        try:
            resp = requests.post(
                f"{PAY_SERVICE}reserve/",
                json={'order_id': self.order_id, 'amount': self.amount, 'customer_id': self.customer_id},
                timeout=10,
            )
            if resp.status_code == 200:
                self._payment_reserved = True
                logger.info('[SAGA][2] Payment reserved for order %s', self.order_id)
                return True
            logger.warning('[SAGA][2] Payment failed for order %s: %s', self.order_id, resp.text)
            return False
        except Exception as exc:
            logger.error('[SAGA][2] Pay-service unreachable: %s', exc)
            return False

    def _step_reserve_shipping(self) -> bool:
        try:
            resp = requests.post(
                f"{SHIP_SERVICE}reserve/",
                json={'order_id': self.order_id, 'customer_id': self.customer_id},
                timeout=10,
            )
            if resp.status_code == 200:
                self._shipping_reserved = True
                logger.info('[SAGA][3] Shipping reserved for order %s', self.order_id)
                return True
            logger.warning('[SAGA][3] Shipping failed for order %s: %s', self.order_id, resp.text)
            return False
        except Exception as exc:
            logger.error('[SAGA][3] Ship-service unreachable: %s', exc)
            return False

    def _step_confirm_order(self):
        ORDERS[self.order_id]['status'] = 'CONFIRMED'
        logger.info('[SAGA][4] Order %s CONFIRMED', self.order_id)
        # Notify pay-service and ship-service via Event Bus (async, replaces direct REST confirm)
        self._publish_event('order.confirmed')

    # ------------------------------------------------------------------
    # Compensation (rollback)
    # ------------------------------------------------------------------

    def _compensate(self):
        logger.warning('[SAGA][COMPENSATE] Rolling back order %s', self.order_id)
        ORDERS[self.order_id]['status'] = 'CANCELLED'
        # Publish cancellation event — pay-consumer and ship-consumer will release reservations.
        # This replaces direct REST coupling to pay-service/ship-service cancel endpoints.
        self._publish_event('order.cancelled')

    # ------------------------------------------------------------------
    # Event Bus helper
    # ------------------------------------------------------------------

    def _publish_event(self, event_type: str):
        """
        Publish an order domain event to the 'order_events' fanout exchange.
        Both pay-consumer and ship-consumer are bound to this exchange and will
        receive every event independently via their own durable queues.
        """
        payload = json.dumps({
            'event': event_type,
            'order_id': self.order_id,
            'customer_id': self.customer_id,
            'amount': self.amount,
        })
        try:
            params = pika.ConnectionParameters(
                host=RABBITMQ_HOST,
                connection_attempts=1,
                retry_delay=0,
                socket_timeout=2,
                blocked_connection_timeout=2,
            )
            conn = pika.BlockingConnection(params)
            ch = conn.channel()
            # Declare durable fanout exchange — both consumers are bound to it
            ch.exchange_declare(exchange=ORDER_EVENTS_EXCHANGE, exchange_type='fanout', durable=True)
            ch.basic_publish(
                exchange=ORDER_EVENTS_EXCHANGE,
                routing_key='',          # fanout ignores routing key
                body=payload,
                properties=pika.BasicProperties(delivery_mode=2),  # persistent message
            )
            conn.close()
            logger.info('[SAGA][EVENT] Published %s for order %s', event_type, self.order_id)
        except Exception as exc:
            # Non-fatal: log and continue — service degrades gracefully if RabbitMQ is unavailable
            logger.error('[SAGA][EVENT] Could not publish event %s: %s', event_type, exc)


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

class CreateOrder(APIView):
    """
    POST /api/orders/ — run the Saga and create a confirmed order
    GET  /api/orders/ — list all orders (or filter by ?customer_id=)
    """
    def get(self, request):
        cid = request.query_params.get('customer_id')
        if cid:
            orders = [o for o in ORDERS.values() if str(o['customer_id']) == str(cid)]
        else:
            orders = list(ORDERS.values())
        return Response(orders)

    def post(self, request):
        customer_id = request.data.get('customer_id')
        amount      = request.data.get('amount', 0)

        if not customer_id:
            return Response({'error': 'customer_id is required'}, status=400)

        saga = SagaOrchestrator(customer_id, amount)
        order_id, result = saga.execute()

        status_code = 200 if result.get('status') == 'ORDER_CONFIRMED' else 400
        return Response(result, status=status_code)


class OrderList(APIView):
    """
    GET /api/orders/        — all orders (admin) or filter by ?customer_id=
    GET /api/orders/list/   — same, kept for backward compat
    """
    def get(self, request):
        cid = request.query_params.get('customer_id')
        if cid:
            orders = [o for o in ORDERS.values() if str(o['customer_id']) == str(cid)]
        else:
            orders = list(ORDERS.values())
        return Response(orders)


class HealthView(APIView):
    """GET /health/"""
    def get(self, request):
        return Response({'service': 'order-service', 'status': 'healthy'})


urlpatterns = [
    path('api/orders/',       CreateOrder.as_view()),   # POST = create; GET = list all
    path('api/orders/list/',  OrderList.as_view()),     # GET only, backward compat
    path('health/',           HealthView.as_view()),
]
