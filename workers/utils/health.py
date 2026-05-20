import os
import json
import time
import logging
from datetime import datetime

import torch
import psutil
import pynvml

logger = logging.getLogger(__name__)


class HealthChecker:
    def __init__(self):
        self._last_check = 0
        self._check_interval = 30
        self._consecutive_failures = 0
        self._max_failures = 3

        try:
            pynvml.nvmlInit()
            self._handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            self._nvml_available = True
        except Exception:
            self._nvml_available = False

    def run_checks(self):
        now = time.time()
        if now - self._last_check < self._check_interval:
            return

        self._last_check = now

        try:
            self._check_gpu_temperature()
            self._check_system_memory()
            self._check_disk_space()
            self._check_gpu_errors()
            self._consecutive_failures = 0
        except Exception as e:
            self._consecutive_failures += 1
            logger.error("health_check_failed", error=str(e), consecutive_failures=self._consecutive_failures)

            if self._consecutive_failures >= self._max_failures:
                logger.critical("too_many_health_check_failures_triggering_restart")
                self._trigger_restart()

    def _check_gpu_temperature(self):
        if not self._nvml_available:
            return

        try:
            temp = pynvml.nvmlDeviceGetTemperature(self._handle, pynvml.NVML_TEMPERATURE_GPU)
            if temp > 90:
                logger.warning("gpu_temperature_high", temperature_c=temp)
            if temp > 95:
                logger.error("gpu_temperature_critical", temperature_c=temp)
        except Exception:
            pass

    def _check_system_memory(self):
        mem = psutil.virtual_memory()
        if mem.percent > 90:
            logger.warning("system_memory_high", percent=mem.percent)
        if mem.percent > 95:
            logger.error("system_memory_critical", percent=mem.percent)

    def _check_disk_space(self):
        usage = psutil.disk_usage("/")
        if usage.percent > 90:
            logger.warning("disk_space_low", percent=usage.percent)
        if usage.percent > 95:
            logger.error("disk_space_critical", percent=usage.percent)

    def _check_gpu_errors(self):
        if not torch.cuda.is_available():
            return

        try:
            error_count = torch.cuda.get_device_properties(0)
        except Exception as e:
            logger.error("gpu_error_detected", error=str(e))

    def _trigger_restart(self):
        state = {
            "restart_reason": "health_check_failure",
            "timestamp": datetime.utcnow().isoformat(),
            "consecutive_failures": self._consecutive_failures,
        }

        state_dir = os.getenv("STATE_PATH", "/app/state")
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, "restart_request.json"), "w") as f:
            json.dump(state, f)

        logger.info("restart_request_written")
        os._exit(1)

    def get_gpu_info(self) -> dict:
        if not self._nvml_available:
            return {"available": False}

        try:
            temp = pynvml.nvmlDeviceGetTemperature(self._handle, pynvml.NVML_TEMPERATURE_GPU)
            power = pynvml.nvmlDeviceGetPowerUsage(self._handle) / 1000.0
            fan_speed = pynvml.nvmlDeviceGetFanSpeed(self._handle)
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(self._handle)

            return {
                "available": True,
                "temperature_c": temp,
                "power_w": round(power, 1),
                "fan_speed_percent": fan_speed,
                "vram_used_mb": mem_info.used // (1024 * 1024),
                "vram_total_mb": mem_info.total // (1024 * 1024),
                "vram_free_mb": mem_info.free // (1024 * 1024),
            }
        except Exception as e:
            return {"available": False, "error": str(e)}
