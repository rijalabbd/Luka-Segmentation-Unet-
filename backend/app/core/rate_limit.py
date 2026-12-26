from collections import defaultdict, deque
import math
import threading
import time

from fastapi import HTTPException, Request, status

from app.core.config import settings

_MAX_TRACKED_KEYS = 4096
_lock = threading.Lock()
_buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def reset_rate_limiter() -> None:
    """Mengosongkan seluruh pencatat rate limit (khusus isolasi pengujian)."""
    with _lock:
        _buckets.clear()


def _extract_client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def check_rate_limit(
    request: Request,
    bucket: str,
    max_requests: int,
    window_seconds: int = 60,
) -> None:
    """
    Pembatas laju permintaan (sliding window per IP & bucket) untuk melindungi endpoint berat.
    """
    if not settings.rate_limit_enabled or max_requests < 1:
        return

    now = time.monotonic()
    cutoff = now - float(window_seconds)
    key = (bucket, _extract_client_ip(request))

    with _lock:
        if len(_buckets) >= _MAX_TRACKED_KEYS and key not in _buckets:
            stale_keys = [
                k for k, q in _buckets.items() if not q or q[-1] <= cutoff
            ]
            for sk in stale_keys:
                _buckets.pop(sk, None)
            if len(_buckets) >= _MAX_TRACKED_KEYS:
                for sk in list(_buckets.keys())[: _MAX_TRACKED_KEYS // 2]:
                    _buckets.pop(sk, None)

        timestamps = _buckets[key]
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= max_requests:
            retry_after = max(1, math.ceil(timestamps[0] + float(window_seconds) - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Terlalu banyak permintaan dalam waktu singkat. Coba lagi beberapa saat.",
                headers={"Retry-After": str(retry_after)},
            )

        timestamps.append(now)
