import json
import asyncio
from typing import Optional
import aio_pika
from aio_pika import ExchangeType, Message, DeliveryMode
from app.models.task import TranscriptionTask, TaskStatus
from app.config import get_settings


class BrokerService:
    def __init__(self):
        self.settings = get_settings()
        self.connection: Optional[aio_pika.Connection] = None
        self.channel: Optional[aio_pika.Channel] = None
        self.task_exchange: Optional[aio_pika.Exchange] = None
        self.result_exchange: Optional[aio_pika.Exchange] = None
        self.task_queue: Optional[aio_pika.Queue] = None

    async def connect(self):
        url = (
            f"amqp://{self.settings.rabbitmq_user}:{self.settings.rabbitmq_pass}"
            f"@{self.settings.rabbitmq_host}:{self.settings.rabbitmq_port}"
            f"/{self.settings.rabbitmq_vhost}"
        )
        self.connection = await aio_pika.connect_robust(url, heartbeat=600)
        self.channel = await self.connection.channel()
        await self.channel.set_qos(prefetch_count=100)

        self.task_exchange = await self.channel.declare_exchange(
            "transcription.tasks", ExchangeType.DIRECT, durable=True
        )

        self.result_exchange = await self.channel.declare_exchange(
            "transcription.results", ExchangeType.DIRECT, durable=True
        )

        self.task_queue = await self.channel.declare_queue(
            "transcription.tasks.queue",
            durable=True,
            arguments={
                "x-message-ttl": 3600000,
                "x-dead-letter-exchange": "transcription.tasks.dlx",
                "x-max-priority": 15,
            }
        )

        await self.channel.declare_exchange(
            "transcription.tasks.dlx", ExchangeType.DIRECT, durable=True
        )

        await self.task_queue.bind(self.task_exchange, routing_key="transcribe")

    async def disconnect(self):
        if self.connection and not self.connection.is_closed:
            await self.connection.close()

    async def publish_task(self, task: TranscriptionTask, priority: int = 5):
        task_data = task.model_dump()

        message = Message(
            body=json.dumps(task_data).encode(),
            delivery_mode=DeliveryMode.PERSISTENT,
            priority=priority,
            content_type="application/json",
            message_id=task.id,
            headers={
                "task_type": "transcribe",
                "priority": priority,
                "model": task_data.get("model", ""),
                "output_formats": ",".join(task_data.get("output_formats", [])),
            }
        )

        await self.task_exchange.publish(
            message,
            routing_key="transcribe",
        )

    async def publish_result(self, task: TranscriptionTask, result: dict):
        message = Message(
            body=json.dumps({
                "task_id": task.id,
                "status": task.status.value,
                "result": result,
                "worker_id": task.worker_id,
            }).encode(),
            delivery_mode=DeliveryMode.PERSISTENT,
            content_type="application/json",
        )

        await self.result_exchange.publish(
            message,
            routing_key=f"result.{task.id}",
        )

    async def cancel_task(self, task_id: str):
        message = Message(
            body=json.dumps({"task_id": task_id, "action": "cancel"}).encode(),
            delivery_mode=DeliveryMode.PERSISTENT,
            content_type="application/json",
        )

        await self.task_exchange.publish(
            message,
            routing_key="cancel",
        )

    async def get_queue_depth(self) -> int:
        if self.task_queue:
            _, message_count, _ = await self.task_queue.declare()
            return message_count
        return 0
