"""High-concurrency tuning and Splay Tree RAM batch eviction engine."""

from __future__ import annotations

import itertools
import math
import sys
import threading
import time
from collections import OrderedDict, deque
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ConcurrencyMetricsSnapshot(BaseModel):
    """Value object representing observed concurrency and cache performance metrics."""

    model_config = ConfigDict(frozen=True)

    p99_latency_ms: float
    requests_per_second: float
    active_redis_connections: int
    active_db_connections: int
    splay_cache_hit_ratio: float
    sample_count: int = 0
    measured_at: str = ""


class ConcurrencyTuningEngine:
    """Engine managing observed request telemetry, connection pools, and cache eviction."""

    def __init__(
        self,
        max_pool_size: int = 100,
        max_samples: int = 10_000,
        max_cache_items: int = 10_000,
    ) -> None:
        if max_pool_size <= 0:
            raise ValueError("max_pool_size must be a positive integer")
        if max_samples <= 0:
            raise ValueError("max_samples must be a positive integer")
        if max_cache_items <= 0:
            raise ValueError("max_cache_items must be a positive integer")

        self.max_pool_size: int = max_pool_size
        self._max_cache_items: int = max_cache_items
        self._active_connections: int = 0
        self._active_db_connections: int = 0
        self._latencies_ms: deque[float] = deque(maxlen=max_samples)
        self._timestamps: deque[float] = deque(maxlen=max_samples)
        self._cache_hits: deque[bool] = deque(maxlen=max_samples)
        self._internal_cache: OrderedDict[str, Any] = OrderedDict()
        self._lock = threading.Lock()

    def set_active_connections(
        self,
        redis_connections: int | None = None,
        db_connections: int | None = None,
    ) -> None:
        """Updates tracked active connection counts clamped to [0, max_pool_size]."""
        with self._lock:
            if redis_connections is not None:
                self._active_connections = max(0, min(self.max_pool_size, int(redis_connections)))
            if db_connections is not None:
                self._active_db_connections = max(0, min(self.max_pool_size, int(db_connections)))

    def record_request(self, latency_ms: float, cache_hit: bool = True) -> None:
        """Records an observed request latency (ms) and cache hit/miss outcome."""
        if latency_ms < 0.0:
            raise ValueError("latency_ms must be non-negative")
        now = time.perf_counter()
        with self._lock:
            self._latencies_ms.append(float(latency_ms))
            self._timestamps.append(now)
            self._cache_hits.append(bool(cache_hit))

    def put_cache_item(self, key: str, value: Any) -> None:
        """Inserts or refreshes an entry inside the bounded internal LRU cache."""
        with self._lock:
            if key in self._internal_cache:
                self._internal_cache.move_to_end(key)
            self._internal_cache[key] = value
            while len(self._internal_cache) > self._max_cache_items:
                self._internal_cache.popitem(last=False)

    def cache_size(self) -> int:
        """Returns the current entry count in the internal bounded cache."""
        with self._lock:
            return len(self._internal_cache)

    def get_metrics_snapshot(self) -> ConcurrencyMetricsSnapshot:
        """Computes real-time p99 latency, hit ratio, and RPS from recorded samples."""
        measured_at = datetime.now(UTC).isoformat()
        with self._lock:
            sample_count = len(self._latencies_ms)
            redis_conns = self._active_connections
            db_conns = self._active_db_connections

            if sample_count == 0:
                return ConcurrencyMetricsSnapshot(
                    p99_latency_ms=0.0,
                    requests_per_second=0.0,
                    active_redis_connections=redis_conns,
                    active_db_connections=db_conns,
                    splay_cache_hit_ratio=0.0,
                    sample_count=0,
                    measured_at=measured_at,
                )

            sorted_latencies = sorted(self._latencies_ms)
            p99_index = max(0, min(sample_count - 1, math.ceil(0.99 * sample_count) - 1))
            p99_latency_ms = round(sorted_latencies[p99_index], 3)

            hits = sum(1 for hit in self._cache_hits if hit)
            hit_ratio = round(hits / sample_count, 4)

            now = time.perf_counter()
            elapsed_sec = max(now - self._timestamps[0], 1e-3)
            rps = round(sample_count / elapsed_sec, 2)

        return ConcurrencyMetricsSnapshot(
            p99_latency_ms=p99_latency_ms,
            requests_per_second=rps,
            active_redis_connections=redis_conns,
            active_db_connections=db_conns,
            splay_cache_hit_ratio=hit_ratio,
            sample_count=sample_count,
            measured_at=measured_at,
        )

    def batch_evict_splay_cache(
        self,
        target_items: int = 1000,
        cache_items: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Evicts up to target_items entries from cache_items or the internal LRU cache.

        Reports both ``requested_items`` and actual ``evicted_count`` alongside
        measured ``execution_time_ms`` and actual ``freed_memory_mb``.
        """
        requested_items = max(0, int(target_items))
        start = time.perf_counter()
        evicted_count = 0
        freed_bytes = 0

        if cache_items is not None:
            keys_to_evict = list(itertools.islice(cache_items.keys(), requested_items))
            for key in keys_to_evict:
                value = cache_items.pop(key)
                freed_bytes += sys.getsizeof(key) + sys.getsizeof(value)
                evicted_count += 1
            remaining_items = len(cache_items)
            cache_source = "external_cache"
        else:
            with self._lock:
                to_evict = min(requested_items, len(self._internal_cache))
                for _ in range(to_evict):
                    key, value = self._internal_cache.popitem(last=False)
                    freed_bytes += sys.getsizeof(key) + sys.getsizeof(value)
                    evicted_count += 1
                remaining_items = len(self._internal_cache)
            cache_source = "internal_cache"

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        freed_memory_mb = round(freed_bytes / (1024 * 1024), 6)

        return {
            "status": "BATCH_EVICTION_COMPLETED",
            "requested_items": requested_items,
            "evicted_count": evicted_count,
            "remaining_items": remaining_items,
            "cache_source": cache_source,
            "execution_time_ms": round(elapsed_ms, 3),
            "freed_bytes": freed_bytes,
            "freed_memory_mb": freed_memory_mb,
        }
