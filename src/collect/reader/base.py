"""Reader基类"""
import os
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from ..context import ExecutionContext


@dataclass
class RetryConfig:
    delay: float = 1.0
    backoff_factor: float = 2.0
    max_delay: float | None = None
    retryable_exceptions: list[type[Exception]] = field(default_factory=list)

    def get_delay(self, attempt: int) -> float:
        delay = self.delay * (self.backoff_factor ** attempt)
        if self.max_delay is not None:
            return min(delay, self.max_delay)
        return delay

    def is_retryable(self, exc: Exception) -> bool:
        if not self.retryable_exceptions:
            return True
        return any(isinstance(exc, exc_type) for exc_type in self.retryable_exceptions)


class RateLimiter:
    def __init__(self, mode: str = "fixed_interval", interval: float = 0.0, window_size: float = 1.0, max_requests: int = 1):
        self.mode = mode
        self.interval = interval
        self.window_size = window_size
        self.max_requests = max_requests
        self._last_request_at = 0.0
        self._request_times: list[float] = []
        self._lock = threading.Lock()

    def wait_if_needed(self) -> None:
        with self._lock:
            now = time.monotonic()
            if self.mode == "fixed_interval":
                elapsed = now - self._last_request_at
                wait_seconds = max(0.0, self.interval - elapsed)
                if wait_seconds > 0:
                    time.sleep(wait_seconds)
                self._last_request_at = time.monotonic()
                return

            self._request_times = [ts for ts in self._request_times if now - ts < self.window_size]
            if len(self._request_times) >= self.max_requests:
                sleep_seconds = self.window_size - (now - self._request_times[0])
                if sleep_seconds > 0:
                    time.sleep(sleep_seconds)
            self._request_times = [ts for ts in self._request_times if time.monotonic() - ts < self.window_size]
            self._request_times.append(time.monotonic())


class BaseReader(ABC):
    """Reader抽象基类"""

    def __init__(self, source: str, reader_type: str, config: dict):
        self.source = source
        self.reader_type = reader_type
        self.config = config
        self.mock_mode = config.get("mock_mode", False)
        self.mock_data_dir = config.get("mock_data_dir", "data/input/daily")
        self.interval = config.get("interval", 0)

        retry_cfg = config.get("retry", {})
        self.retry_count = config.get("retry_count", retry_cfg.get("max_retries", config.get("max_retries", 3)))
        self.retry_delay = config.get("retry_delay", retry_cfg.get("delay", 1.0))
        self.retry_backoff_factor = retry_cfg.get("backoff_factor", 1.0)
        self.retry_max_delay = retry_cfg.get("max_delay")

        rate_limit_cfg = config.get("rate_limit")
        if rate_limit_cfg:
            self._rate_limiter = RateLimiter(
                mode=rate_limit_cfg.get("mode", "fixed_interval"),
                interval=rate_limit_cfg.get("interval", self.interval),
                window_size=rate_limit_cfg.get("window_size", 1.0),
                max_requests=rate_limit_cfg.get("max_requests", 1),
            )
        else:
            self._rate_limiter = RateLimiter(interval=self.interval)

    @abstractmethod
    def read(self, exec_ctx: ExecutionContext) -> None:
        pass

    def _read_from_mock(self, params: dict, plan_info, date_key: str = "date") -> pd.DataFrame:
        mock_dir = self.mock_data_dir
        if not os.path.exists(mock_dir):
            raise FileNotFoundError(f"Mock directory not found: {mock_dir}")

        if os.path.isfile(mock_dir):
            return pd.read_csv(mock_dir)

        business_type = plan_info.business_type
        matching = plan_info.matching_strategy
        timeline_cut = plan_info.timeline_cut_strategy

        if matching == "timeline" and date_key in params:
            date_str = params[date_key].replace("-", "") if isinstance(params[date_key], str) else str(params[date_key])
            expected_filename = f"{business_type}_{matching}_{timeline_cut}_{date_str}.csv"
        elif matching == "code" and "code" in params:
            expected_filename = f"{business_type}_{matching}_{timeline_cut}_{params['code']}.csv"
        else:
            expected_filename = f"{business_type}_{matching}_{timeline_cut}.csv"

        expected_file_path = os.path.join(mock_dir, expected_filename)
        if os.path.exists(expected_file_path):
            return pd.read_csv(expected_file_path)

        csv_files = sorted(f for f in os.listdir(mock_dir) if f.endswith(".csv"))
        if csv_files:
            return pd.read_csv(os.path.join(mock_dir, csv_files[0]))
        return pd.DataFrame()

    def _call_with_retry(self, func: Callable[[], pd.DataFrame]) -> pd.DataFrame:
        last_error = None
        for attempt in range(1, self.retry_count + 1):
            try:
                self._respect_rate_limit()
                return func()
            except Exception as exc:
                last_error = exc
                if attempt >= self.retry_count:
                    break
                delay = self.retry_delay * (self.retry_backoff_factor ** max(0, attempt - 1))
                if self.retry_max_delay is not None:
                    delay = min(delay, self.retry_max_delay)
                time.sleep(delay)
        raise last_error

    def _finalize_read(self, exec_ctx: ExecutionContext, reader_step_ctx, df: pd.DataFrame) -> None:
        if getattr(exec_ctx, "mode", None) == "async":
            csv_path = exec_ctx.persist_current_step_dataframe(df, mapped=False)
            reader_step_ctx.ready(len(df), csv_path)
        else:
            reader_step_ctx.ready(len(df), df)

    def _respect_rate_limit(self) -> None:
        self._rate_limiter.wait_if_needed()


class ReaderFactory:
    """Reader工厂类"""

    _readers = {}

    @classmethod
    def register(cls, source: str, reader_class: type):
        cls._readers[source] = reader_class

    @classmethod
    def get(cls, source: str, reader_type: str, config: dict) -> "BaseReader":
        if source not in cls._readers:
            if source == "baostock":
                from .baostock.reader import BaostockReader

                cls._readers[source] = BaostockReader
            elif source == "tushare":
                from .tushare.reader import TushareReader

                cls._readers[source] = TushareReader
            else:
                raise ValueError(f"Unknown reader source: {source}")

        return cls._readers[source](source, reader_type, config)
