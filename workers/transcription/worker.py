import os
import sys
import json
import time
import signal
import logging
from typing import Optional
from datetime import datetime

import pika
import pika.exceptions
import redis
import torch
import psutil
import structlog
from pika.adapters.blocking_connection import BlockingChannel
from pika.spec import Basic

from config.settings import get_settings
from transcription.engine import TranscriptionEngine, OutputFormatter
from utils.vram import VRAMManager
from utils.health import HealthChecker
from utils.recovery import RecoveryManager

logger = structlog.get_logger()


class SelfHealingWorker:
    def __init__(self):
        self.settings = get_settings()
        self.engine: Optional[TranscriptionEngine] = None
        self.vram_manager = VRAMManager(self.settings.vram_reserve_mb)
        self.recovery_manager = RecoveryManager(
            max_attempts=self.settings.oom_recovery_attempts,
            cooldown_sec=30,
        )
        self.health_checker = HealthChecker()

        self.rabbitmq_conn: Optional[pika.BlockingConnection] = None
        self.channel: Optional[BlockingChannel] = None
        self.redis_conn: Optional[redis.Redis] = None

        self.running = False
        self.current_task_id: Optional[str] = None
        self.tasks_completed = 0
        self.tasks_failed = 0
        self.crash_count = 0

        self._setup_signal_handlers()

    def _setup_signal_handlers(self):
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame):
        logger.info("shutdown_signal_received", signal=signum)
        self.running = False

    def connect_broker(self):
        credentials = pika.PlainCredentials(
            self.settings.rabbitmq_user,
            self.settings.rabbitmq_pass,
        )
        parameters = pika.ConnectionParameters(
            host=self.settings.rabbitmq_host,
            port=self.settings.rabbitmq_port,
            virtual_host=self.settings.rabbitmq_vhost,
            credentials=credentials,
            heartbeat=600,
            blocked_connection_timeout=300,
            retry_delay=5,
            socket_timeout=10,
        )

        max_retries = 10
        for attempt in range(max_retries):
            try:
                self.rabbitmq_conn = pika.BlockingConnection(parameters)
                self.channel = self.rabbitmq_conn.channel()
                self.channel.basic_qos(prefetch_count=1)
                logger.info("rabbitmq_connected", attempt=attempt + 1)
                return
            except pika.exceptions.AMQPConnectionError as e:
                logger.warning("rabbitmq_connection_failed", attempt=attempt + 1, error=str(e))
                if attempt == max_retries - 1:
                    raise
                time.sleep(5 * (attempt + 1))

    def connect_redis(self):
        max_retries = 10
        for attempt in range(max_retries):
            try:
                self.redis_conn = redis.Redis(
                    host=self.settings.redis_host,
                    port=self.settings.redis_port,
                    db=self.settings.redis_db,
                    decode_responses=True,
                    socket_timeout=5,
                    socket_connect_timeout=5,
                )
                self.redis_conn.ping()
                logger.info("redis_connected")
                return
            except redis.ConnectionError as e:
                logger.warning("redis_connection_failed", attempt=attempt + 1, error=str(e))
                if attempt == max_retries - 1:
                    raise
                time.sleep(2 * (attempt + 1))

    def initialize_model(self):
        logger.info("initializing_multi_model_engine")

        model_ids = {
            "whisper-large-v3-turbo": self.settings.model_whisper_turbo_id,
            "canary-qwen-2.5b": self.settings.model_canary_qwen_id,
            "oriserve-hinglish-prime": self.settings.model_oriserve_hinglish_id,
            "indic-conformer-600m": self.settings.model_indic_conformer_id,
        }

        self.engine = TranscriptionEngine(
            model_ids=model_ids,
            cache_dir=self.settings.models_cache,
        )

        logger.info(
            "multi_model_engine_initialized",
            models=list(model_ids.keys()),
        )

    def publish_heartbeat(self):
        if not self.redis_conn:
            return

        vram_info = self.vram_manager.get_usage()
        heartbeat = {
            "worker_id": self.settings.worker_id,
            "status": "processing" if self.current_task_id else "idle",
            "current_task_id": self.current_task_id,
            "gpu_memory_used_mb": vram_info["used_mb"],
            "gpu_memory_total_mb": vram_info["total_mb"],
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
            "last_heartbeat": datetime.utcnow().isoformat(),
            "crash_count": self.crash_count,
            "cpu_percent": psutil.cpu_percent(),
            "ram_used_mb": psutil.Process().memory_info().rss // (1024 * 1024),
        }

        self.redis_conn.set(
            f"worker:{self.settings.worker_id}",
            json.dumps(heartbeat),
            ex=120,
        )
        self.redis_conn.sadd("workers:active", self.settings.worker_id)

    def handle_task(self, ch: BlockingChannel, method: Basic.Deliver, properties, body):
        task_data = json.loads(body)
        self.current_task_id = task_data.get("id")

        logger.info(
            "task_received",
            task_id=self.current_task_id,
            filename=task_data.get("filename"),
            priority=task_data.get("priority"),
            model=task_data.get("model", "whisper-large-v3-turbo"),
        )

        try:
            self._process_task(task_data)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            self.tasks_completed += 1
            logger.info("task_completed", task_id=self.current_task_id)

        except MemoryError as e:
            logger.error(
                "oom_error",
                task_id=self.current_task_id,
                error=str(e),
                vram_used_mb=self.vram_manager.get_usage()["used_mb"],
            )
            self._handle_oom(task_data, ch, method.delivery_tag)

        except Exception as e:
            logger.error(
                "task_failed",
                task_id=self.current_task_id,
                error=str(e),
                error_type=type(e).__name__,
            )
            self._handle_task_failure(task_data, ch, method.delivery_tag, str(e))

        finally:
            self.current_task_id = None

    def _process_task(self, task_data: dict):
        self.recovery_manager.record_attempt(task_data["id"])

        file_path = task_data["file_path"]
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {file_path}")

        model = task_data.get("model", "whisper-large-v3-turbo")

        if model in TranscriptionEngine.GPU_MODELS:
            self.vram_manager.check_available(min_free_mb=1024)

        result = self.engine.transcribe(
            audio_path=file_path,
            model_name=model,
            language=task_data.get("language", "auto"),
            task_type=task_data.get("task_type", "transcribe"),
            word_timestamps=task_data.get("word_timestamps", False),
            temperature=task_data.get("temperature", 0.0),
        )

        output_formats = task_data.get("output_formats", ["json", "txt"])
        self._save_result(task_data["id"], result, output_formats)

        if model in TranscriptionEngine.GPU_MODELS:
            self.vram_manager.clear_cache()

    def _handle_oom(self, task_data: dict, ch: BlockingChannel, delivery_tag: int):
        self.crash_count += 1
        self.tasks_failed += 1

        logger.warning(
            "oom_recovery_initiated",
            task_id=task_data["id"],
            crash_count=self.crash_count,
            attempts_remaining=self.recovery_manager.get_remaining_attempts(task_data["id"]),
        )

        self.vram_manager.force_clear()

        time.sleep(5)

        self.vram_manager.check_available(min_free_mb=2048)

        if self.recovery_manager.can_retry(task_data["id"]):
            logger.info(
                "retrying_task_after_oom",
                task_id=task_data["id"],
                attempt=self.recovery_manager.get_attempt_count(task_data["id"]),
            )

            try:
                self._process_task(task_data)
                ch.basic_ack(delivery_tag=delivery_tag)
                self.tasks_completed += 1
                self.recovery_manager.mark_success(task_data["id"])
                return
            except Exception:
                pass

        logger.error(
            "task_failed_after_recovery",
            task_id=task_data["id"],
            total_attempts=self.recovery_manager.get_attempt_count(task_data["id"]),
        )

        self._report_failure(task_data, "OOM - out of video memory after recovery attempts")
        ch.basic_ack(delivery_tag=delivery_tag)

    def _handle_task_failure(self, task_data: dict, ch: BlockingChannel, delivery_tag: int, error: str):
        self.tasks_failed += 1

        is_corrupted = any(
            keyword in error.lower()
            for keyword in ["corrupt", "invalid", "malformed", "cannot read", "decode error"]
        )

        if is_corrupted:
            logger.warning(
                "corrupted_audio_detected",
                task_id=task_data["id"],
                error=error,
            )
            self._report_failure(task_data, f"Corrupted audio payload: {error}")
            ch.basic_ack(delivery_tag=delivery_tag)
            return

        if self.recovery_manager.can_retry(task_data["id"]):
            logger.info(
                "retrying_task",
                task_id=task_data["id"],
                attempt=self.recovery_manager.get_attempt_count(task_data["id"]),
            )
            try:
                self._process_task(task_data)
                ch.basic_ack(delivery_tag=delivery_tag)
                self.tasks_completed += 1
                self.recovery_manager.mark_success(task_data["id"])
                return
            except Exception as retry_error:
                error = str(retry_error)

        self._report_failure(task_data, error)
        ch.basic_ack(delivery_tag=delivery_tag)

    def _save_result(self, task_id: str, result: dict, output_formats: list):
        saved_paths = OutputFormatter.save(
            task_id=task_id,
            result=result,
            formats=output_formats,
            output_dir=self.settings.results_path,
        )

        logger.info(
            "result_saved",
            task_id=task_id,
            formats=list(saved_paths.keys()),
            paths=list(saved_paths.values()),
        )

        if self.redis_conn:
            self.redis_conn.set(
                f"task:{task_id}:status",
                json.dumps({
                    "status": "completed",
                    "result_paths": saved_paths,
                    "json_path": saved_paths.get(
                        "json", next(iter(saved_paths.values()), "") if saved_paths else ""
                    ),
                }),
                ex=3600,
            )

    def _report_failure(self, task_data: dict, error: str):
        if self.redis_conn:
            self.redis_conn.set(
                f"task:{task_data['id']}:status",
                json.dumps({
                    "status": "failed",
                    "error": error,
                    "worker_id": self.settings.worker_id,
                }),
                ex=3600,
            )

    def run(self):
        logger.info(
            "worker_starting",
            worker_id=self.settings.worker_id,
            model=self.settings.model_name,
            vram_reserve_mb=self.settings.vram_reserve_mb,
        )

        self.connect_broker()
        self.connect_redis()
        self.initialize_model()

        self.channel.queue_declare(
            queue="transcription.tasks.queue",
            durable=True,
        )

        self.channel.basic_consume(
            queue="transcription.tasks.queue",
            on_message_callback=self.handle_task,
        )

        self.running = True
        heartbeat_counter = 0

        logger.info("worker_ready", worker_id=self.settings.worker_id)

        try:
            while self.running:
                self.rabbitmq_conn.process_data_events(time_limit=1)

                heartbeat_counter += 1
                if heartbeat_counter >= self.settings.heartbeat_interval_sec:
                    self.publish_heartbeat()
                    self.health_checker.run_checks()
                    heartbeat_counter = 0

        except pika.exceptions.ConnectionClosedByBroker as e:
            logger.error("rabbitmq_connection_closed_by_broker", error=str(e))
            self._trigger_self_heal("broker_connection_lost")
        except pika.exceptions.AMQPHeartbeatTimeout as e:
            logger.error("rabbitmq_heartbeat_timeout", error=str(e))
            self._trigger_self_heal("heartbeat_timeout")
        except Exception as e:
            logger.error("worker_crash", error=str(e), error_type=type(e).__name__)
            self._trigger_self_heal(str(e))
        finally:
            self.shutdown()

    def _trigger_self_heal(self, reason: str):
        logger.warning("self_heal_triggered", reason=reason)

        self.vram_manager.force_clear()

        state = {
            "last_crash": datetime.utcnow().isoformat(),
            "crash_reason": reason,
            "crash_count": self.crash_count,
            "worker_id": self.settings.worker_id,
        }
        os.makedirs(self.settings.state_path, exist_ok=True)
        with open(os.path.join(self.settings.state_path, "crash_state.json"), "w") as f:
            json.dump(state, f)

        sys.exit(1)

    def shutdown(self):
        logger.info("worker_shutting_down")
        self.running = False

        if self.engine:
            self.engine.shutdown()

        if self.rabbitmq_conn and self.rabbitmq_conn.is_open:
            self.rabbitmq_conn.close()

        if self.redis_conn:
            self.redis_conn.close()

        self.vram_manager.force_clear()
        logger.info("worker_shutdown_complete")


def main():
    worker = SelfHealingWorker()
    worker.run()


if __name__ == "__main__":
    main()
