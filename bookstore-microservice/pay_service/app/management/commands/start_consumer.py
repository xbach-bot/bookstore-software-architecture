"""
Pay Service — Order Events Consumer (Assignment 06 — Event Bus Integration)

Subscribes to the 'order_events' fanout exchange on RabbitMQ.
Handles domain events published by the Order Service Saga:
  • order.confirmed  → confirm / charge the payment reservation
  • order.cancelled  → release / cancel the payment reservation

This consumer REPLACES the direct REST call that the Saga orchestrator
used to make to /api/pay/confirm/ and /api/pay/cancel/, decoupling the
Order Service from the Pay Service via the Event Bus.
"""
import json
import logging
import os

import pika
from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)

_USE_DOCKER   = os.environ.get('USE_DOCKER_HOSTNAMES', 'false').lower() == 'true'
RABBITMQ_HOST = 'rabbitmq' if _USE_DOCKER else 'localhost'

# Fanout exchange name (must match what order_service publishes to)
ORDER_EVENTS_EXCHANGE = 'order_events'
# This consumer's dedicated durable queue bound to the exchange
PAY_QUEUE             = 'pay_order_events'

# Local payment state for this process (mirrors web-server's PAYMENTS dict)
PAYMENTS: dict = {}


class Command(BaseCommand):
    help = 'Listen to order_events exchange and handle payment confirmations/cancellations'

    def handle(self, *args, **kwargs):
        self.stdout.write('[PAY-CONSUMER] Connecting to RabbitMQ...')
        params = pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            connection_attempts=10,
            retry_delay=3,
        )
        connection = pika.BlockingConnection(params)
        channel    = connection.channel()

        # Declare fanout exchange (idempotent — safe to call if already exists)
        channel.exchange_declare(
            exchange=ORDER_EVENTS_EXCHANGE,
            exchange_type='fanout',
            durable=True,
        )

        # Declare a durable queue exclusive to pay-service and bind it
        channel.queue_declare(queue=PAY_QUEUE, durable=True)
        channel.queue_bind(exchange=ORDER_EVENTS_EXCHANGE, queue=PAY_QUEUE)

        self.stdout.write(f'[PAY-CONSUMER] Waiting for order events on queue "{PAY_QUEUE}"...')

        def callback(ch, method, properties, body):
            try:
                data       = json.loads(body)
                event      = data.get('event')
                order_id   = data.get('order_id')
                amount     = data.get('amount', 0)
                customer_id = data.get('customer_id')

                if event == 'order.confirmed':
                    # Saga step 4 confirmed — charge the previously reserved payment
                    PAYMENTS[order_id] = {
                        'order_id':    order_id,
                        'amount':      amount,
                        'customer_id': customer_id,
                        'status':      'CONFIRMED',
                    }
                    logger.info('[PAY-CONSUMER] Payment CONFIRMED for order %s (amount=%s)', order_id, amount)
                    self.stdout.write(
                        self.style.SUCCESS(f'[PAY-CONSUMER] ✓ Payment confirmed: order={order_id} amount={amount}')
                    )

                elif event == 'order.cancelled':
                    # Saga compensation — release the payment reservation
                    PAYMENTS[order_id] = {
                        'order_id':    order_id,
                        'amount':      amount,
                        'customer_id': customer_id,
                        'status':      'CANCELLED',
                    }
                    logger.warning('[PAY-CONSUMER] Payment CANCELLED for order %s', order_id)
                    self.stdout.write(
                        self.style.WARNING(f'[PAY-CONSUMER] ✗ Payment cancelled: order={order_id}')
                    )

                else:
                    logger.debug('[PAY-CONSUMER] Ignored unknown event: %s', event)

                # Acknowledge the message — remove from queue
                ch.basic_ack(delivery_tag=method.delivery_tag)

            except Exception as exc:
                logger.error('[PAY-CONSUMER] Error processing message: %s', exc)
                # Reject without requeue to avoid infinite retry loop
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

        # Fair dispatch — process one message at a time
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=PAY_QUEUE, on_message_callback=callback)
        channel.start_consuming()
