"""RabbitMQ connection, publish and consume utilities."""
import asyncio
import json
import logging
from typing import Any, Callable, Awaitable

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.spec import Basic, BasicProperties

logger = logging.getLogger(__name__)

EXCHANGE_ORDERS = "orders"
EXCHANGE_PAYMENTS = "payments"
EXCHANGE_ANALYTICS = "analytics"

ROUTING_ORDER_CREATED = "order.created"
ROUTING_PAYMENT_SUCCEEDED = "payment.succeeded"
ROUTING_PAYMENT_FAILED = "payment.failed"


def get_connection_params(host: str, port: int, user: str, password: str, vhost: str = "/"):
    return pika.ConnectionParameters(
        host=host,
        port=port,
        credentials=pika.PlainCredentials(user, password),
        virtual_host=vhost,
        heartbeat=600,
        blocked_connection_timeout=300,
    )


def connect(host: str, port: int, user: str, password: str, vhost: str = "/"):
    """Create blocking connection and channel."""
    params = get_connection_params(host, port, user, password, vhost)
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    return connection, channel


def setup_exchanges(channel: BlockingChannel):
    """Declare topic exchanges used by the system."""
    channel.exchange_declare(EXCHANGE_ORDERS, exchange_type="topic", durable=True)
    channel.exchange_declare(EXCHANGE_PAYMENTS, exchange_type="topic", durable=True)
    channel.exchange_declare(EXCHANGE_ANALYTICS, exchange_type="topic", durable=True)


def publish(
    channel: BlockingChannel,
    exchange: str,
    routing_key: str,
    body: dict,
    request_id: str | None = None,
):
    """Publish message to exchange."""
    headers = {}
    if request_id:
        headers["X-Request-ID"] = request_id
    channel.basic_publish(
        exchange=exchange,
        routing_key=routing_key,
        body=json.dumps(body, default=str),
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            headers=headers,
        ),
    )
    logger.info("Published %s %s", routing_key, body.get("id", ""))


def consume(
    channel: BlockingChannel,
    queue: str,
    on_message: Callable[[dict, Basic.Deliver, BasicProperties], Awaitable[None] | None],
):
    """Consume from queue. on_message can be sync or async (will be called in thread)."""

    def _callback(ch: BlockingChannel, method: Basic.Deliver, properties: BasicProperties, body: bytes):
        try:
            payload = json.loads(body) if body else {}
            result = on_message(payload, method, properties)
            if asyncio.iscoroutine(result):
                loop = asyncio.new_event_loop()
                try:
                    loop.run_until_complete(result)
                finally:
                    loop.close()
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except Exception as e:
            logger.exception("Consumer error: %s", e)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    channel.basic_consume(queue=queue, on_message_callback=_callback)
    channel.start_consuming()


def bind_queue_to_exchange(channel: BlockingChannel, queue: str, exchange: str, routing_keys: list[str]):
    """Bind queue to exchange with routing keys."""
    channel.queue_declare(queue=queue, durable=True)
    for rk in routing_keys:
        channel.queue_bind(exchange=exchange, queue=queue, routing_key=rk)
