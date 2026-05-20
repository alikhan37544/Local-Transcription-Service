import os
import sys
import json
import time
import signal
import logging
from typing import Optional
from datetime import datetime, timedelta

import docker
import redis
import structlog
import requests

logger = structlog.get_logger()


class WorkerSupervisor:
    def __init__(self):
        self.docker_client = docker.from_env()
        self.redis_conn = redis.Redis(
            host=os.getenv("REDIS_HOST", "redis"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            db=int(os.getenv("REDIS_DB", "0")),
            decode_responses=True,
        )

        self.check_interval = int(os.getenv("SUPERVISOR_CHECK_INTERVAL", "10"))
        self.max_restarts = int(os.getenv("SUPERVISOR_MAX_RESTARTS", "5"))
        self.restart_window = int(os.getenv("SUPERVISOR_RESTART_WINDOW", "300"))
        self.cooldown_sec = int(os.getenv("SUPERVISOR_COOLDOWN_SEC", "30"))
        self.vram_clear_on_crash = os.getenv("VRAM_CLEAR_ON_CRASH", "true").lower() == "true"
        self.notify_webhook = os.getenv("NOTIFY_WEBHOOK_URL", "")

        self.restart_history: list[float] = []
        self.running = True

        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame):
        self.running = False

    def get_worker_containers(self) -> list:
        containers = self.docker_client.containers.list(
            filters={"name": "transcription-worker"},
            all=True,
        )
        return containers

    def check_worker_health(self, container) -> dict:
        state = container.attrs["State"]
        return {
            "running": state["Running"],
            "status": state["Status"],
            "exit_code": state.get("ExitCode"),
            "started_at": state.get("StartedAt"),
            "finished_at": state.get("FinishedAt"),
            "oom_killed": state.get("OOMKilled", False),
            "error": state.get("Error", ""),
        }

    def check_heartbeat(self, worker_id: str) -> bool:
        data = self.redis_conn.get(f"worker:{worker_id}")
        if not data:
            return False

        heartbeat = json.loads(data)
        last_hb = datetime.fromisoformat(heartbeat["last_heartbeat"])
        return (datetime.utcnow() - last_hb).total_seconds() < 60

    def clear_vram(self):
        if not self.vram_clear_on_crash:
            return

        try:
            result = self.docker_client.containers.run(
                "nvidia/cuda:12.4.1-base-ubuntu22.04",
                "python -c \"import torch; torch.cuda.empty_cache(); torch.cuda.synchronize(); print('VRAM cleared')\"",
                runtime="nvidia",
                remove=True,
                detach=False,
            )
            logger.info("vram_cleared_via_temp_container", output=result.decode().strip())
        except Exception as e:
            logger.warning("vram_clear_failed", error=str(e))

    def restart_worker(self, container, reason: str):
        now = time.time()

        self.restart_history = [
            t for t in self.restart_history
            if now - t < self.restart_window
        ]

        if len(self.restart_history) >= self.max_restarts:
            logger.critical(
                "max_restarts_exceeded",
                max_restarts=self.max_restarts,
                window_sec=self.restart_window,
                action="escalating",
            )
            self._escalate(container, reason)
            return

        logger.info(
            "restarting_worker",
            container=container.name,
            reason=reason,
            restart_count=len(self.restart_history) + 1,
        )

        try:
            container.stop(timeout=30)
            container.remove(force=True)
        except Exception as e:
            logger.error("container_cleanup_failed", error=str(e))

        if self.vram_clear_on_crash:
            time.sleep(self.cooldown_sec)
            self.clear_vram()
            time.sleep(10)

        self.restart_history.append(now)

        try:
            self.docker_client.containers.run(
                image=container.image.tags[0] if container.image.tags else "transcription-worker:latest",
                name=container.name,
                environment=container.attrs["Config"]["Env"],
                volumes=container.attrs["HostConfig"]["Binds"],
                network_mode=container.attrs["HostConfig"]["NetworkMode"],
                runtime=container.attrs["HostConfig"].get("Runtime"),
                device_requests=container.attrs["HostConfig"].get("DeviceRequests"),
                restart_policy={"Name": "unless-stopped"},
                detach=True,
            )
            logger.info("worker_restarted_successfully", container=container.name)

            if self.notify_webhook:
                self._send_notification("restarted", container.name, reason)

        except Exception as e:
            logger.error("worker_restart_failed", error=str(e))
            self._escalate(container, f"restart_failed: {e}")

    def _escalate(self, container, reason: str):
        logger.critical(
            "escalation_triggered",
            container=container.name,
            reason=reason,
            action="notifying_and_attempting_full_recovery",
        )

        self.clear_vram()

        try:
            container.stop(timeout=30)
            container.remove(force=True)

            self.docker_client.containers.run(
                image=container.image.tags[0] if container.image.tags else "transcription-worker:latest",
                name=container.name,
                environment=container.attrs["Config"]["Env"],
                volumes=container.attrs["HostConfig"]["Binds"],
                network_mode=container.attrs["HostConfig"]["NetworkMode"],
                runtime=container.attrs["HostConfig"].get("Runtime"),
                device_requests=container.attrs["HostConfig"].get("DeviceRequests"),
                restart_policy={"Name": "unless-stopped"},
                detach=True,
            )

            self.restart_history = []
            logger.info("full_recovery_completed", container=container.name)

        except Exception as e:
            logger.critical("full_recovery_failed", error=str(e))

        if self.notify_webhook:
            self._send_notification("escalated", container.name, reason)

    def _send_notification(self, event: str, container: str, reason: str):
        if not self.notify_webhook:
            return

        try:
            requests.post(
                self.notify_webhook,
                json={
                    "event": event,
                    "container": container,
                    "reason": reason,
                    "timestamp": datetime.utcnow().isoformat(),
                    "restarts_in_window": len(self.restart_history),
                },
                timeout=10,
            )
        except Exception as e:
            logger.warning("notification_failed", error=str(e))

    def run(self):
        logger.info(
            "supervisor_starting",
            check_interval=self.check_interval,
            max_restarts=self.max_restarts,
            restart_window=self.restart_window,
        )

        while self.running:
            try:
                containers = self.get_worker_containers()

                for container in containers:
                    health = self.check_worker_health(container)

                    if not health["running"]:
                        reason = "exited"
                        if health["oom_killed"]:
                            reason = "oom_killed"
                        elif health["exit_code"] != 0:
                            reason = f"exit_code_{health['exit_code']}"

                        logger.warning(
                            "worker_not_running",
                            container=container.name,
                            reason=reason,
                            oom_killed=health["oom_killed"],
                        )
                        self.restart_worker(container, reason)
                        continue

                    worker_id = container.name.replace("transcription-", "")
                    if not self.check_heartbeat(worker_id):
                        logger.warning(
                            "worker_heartbeat_missing",
                            container=container.name,
                            worker_id=worker_id,
                        )
                        self.restart_worker(container, "heartbeat_timeout")

            except docker.errors.DockerException as e:
                logger.error("docker_error", error=str(e))
            except redis.ConnectionError as e:
                logger.error("redis_connection_error", error=str(e))
            except Exception as e:
                logger.error("supervisor_error", error=str(e))

            time.sleep(self.check_interval)

        logger.info("supervisor_stopping")


def main():
    supervisor = WorkerSupervisor()
    supervisor.run()


if __name__ == "__main__":
    main()
