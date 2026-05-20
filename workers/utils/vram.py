import torch
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class VRAMManager:
    def __init__(self, reserve_mb: int = 2048):
        self.reserve_mb = reserve_mb
        self._total_mb = self._get_total_vram_mb()

    def _get_total_vram_mb(self) -> int:
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            return props.total_memory // (1024 * 1024)
        return 0

    def get_usage(self) -> dict:
        if not torch.cuda.is_available():
            return {"used_mb": 0, "free_mb": 0, "total_mb": 0, "percent": 0}

        allocated = torch.cuda.memory_allocated(0)
        reserved = torch.cuda.memory_reserved(0)
        total = self._total_mb * 1024 * 1024

        used_mb = allocated // (1024 * 1024)
        free_mb = (total - reserved) // (1024 * 1024)

        return {
            "used_mb": used_mb,
            "reserved_mb": reserved // (1024 * 1024),
            "free_mb": free_mb,
            "total_mb": self._total_mb,
            "percent": round((allocated / total) * 100, 1) if total > 0 else 0,
        }

    def check_available(self, min_free_mb: int = 1024) -> bool:
        usage = self.get_usage()
        effective_free = usage["free_mb"]

        if effective_free < min_free_mb:
            logger.warning(
                "vram_low",
                free_mb=effective_free,
                required_mb=min_free_mb,
                used_mb=usage["used_mb"],
                total_mb=usage["total_mb"],
            )
            self.clear_cache()

            usage = self.get_usage()
            if usage["free_mb"] < min_free_mb:
                raise MemoryError(
                    f"Insufficient VRAM: {usage['free_mb']}MB free, "
                    f"{min_free_mb}MB required"
                )

        return True

    def clear_cache(self):
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()

    def force_clear(self):
        logger.info("force_clearing_vram")

        import gc
        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
            torch.cuda.synchronize()

        usage = self.get_usage()
        logger.info("vram_cleared", free_mb=usage["free_mb"], total_mb=usage["total_mb"])

    def get_safe_batch_size(self, audio_duration_sec: float, base_batch_size: int = 4) -> int:
        usage = self.get_usage()
        available_ratio = usage["free_mb"] / max(usage["total_mb"], 1)

        if available_ratio < 0.2:
            return 1
        elif available_ratio < 0.4:
            return 2
        elif available_ratio < 0.6:
            return min(base_batch_size, 4)
        return base_batch_size
