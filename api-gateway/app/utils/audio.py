import asyncio
from typing import Optional


async def probe_audio_file(file_path: str) -> Optional[float]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            file_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        if proc.returncode == 0:
            return float(stdout.decode().strip())
    except Exception:
        pass
    return None


async def validate_audio(file_path: str) -> tuple[bool, str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-v", "error",
            "-i", file_path,
            "-f", "null",
            "-",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode == 0:
            return True, "valid"
        return False, stderr.decode()
    except Exception as e:
        return False, str(e)
