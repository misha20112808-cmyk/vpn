"""
Мониторинг пинга сервера
Пингует сервер каждые 2 минуты и кэширует результат
"""

import asyncio
import time
import logging
import platform
import subprocess

log = logging.getLogger(__name__)

# Кэш пинга
_ping_cache = {
    "ms": None,
    "status": "unknown",   # online / offline / unknown
    "updated_at": 0,
}

CACHE_TTL = 120  # секунд между замерами


async def measure_ping(host: str) -> dict:
    """Пингует хост и возвращает результат"""
    try:
        param = "-n" if platform.system().lower() == "windows" else "-c"
        cmd = ["ping", param, "3", "-W", "2", host]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
        output = stdout.decode()

        # Парсим среднее время из вывода ping
        ms = None
        for line in output.splitlines():
            line = line.lower()
            # Linux: rtt min/avg/max/mdev = 12.3/15.6/18.2/1.2 ms
            if "avg" in line and "=" in line:
                try:
                    part = line.split("=")[1].strip().split("/")
                    ms = round(float(part[1]))
                    break
                except Exception:
                    pass
            # Windows: среднее = 15мс
            if "среднее" in line or "average" in line:
                try:
                    ms = int(''.join(filter(str.isdigit, line.split("=")[-1])))
                    break
                except Exception:
                    pass

        if ms is not None:
            return {"ms": ms, "status": "online"}
        return {"ms": None, "status": "offline"}

    except asyncio.TimeoutError:
        return {"ms": None, "status": "offline"}
    except Exception as e:
        log.warning(f"Ping error: {e}")
        return {"ms": None, "status": "unknown"}


async def get_ping(host: str) -> dict:
    """Возвращает пинг из кэша или замеряет заново"""
    now = time.time()
    if now - _ping_cache["updated_at"] > CACHE_TTL or _ping_cache["status"] == "unknown":
        result = await measure_ping(host)
        _ping_cache["ms"] = result["ms"]
        _ping_cache["status"] = result["status"]
        _ping_cache["updated_at"] = now
        log.info(f"Пинг {host}: {result['ms']} мс ({result['status']})")
    return _ping_cache


def ping_emoji(ms) -> str:
    """Иконка по качеству пинга"""
    if ms is None:
        return "🔴"
    if ms < 60:
        return "🟢"
    if ms < 120:
        return "🟡"
    return "🔴"


async def ping_loop(host: str):
    """Фоновая задача — обновляет пинг каждые 2 минуты"""
    while True:
        await measure_ping(host)
        await asyncio.sleep(CACHE_TTL)
