"""策略基类"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
import time
import threading
import logging

logger = logging.getLogger(__name__)


@dataclass
class StrategyContext:
    """策略执行上下文"""
    plan_id: int
    step_id: Optional[int] = None
    source: Optional[str] = None
    attempt: int = 0


class ReadPolicy(ABC):
    """读取策略接口"""
    
    @abstractmethod
    def before_read(self, ctx: StrategyContext) -> None:
        """读取前执行"""
        pass
    
    @abstractmethod
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        """读取后执行"""
        pass
    
    @abstractmethod
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        """是否应该重试"""
        pass
    
    @abstractmethod
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        """获取重试延迟"""
        pass


class RetryPolicy(ReadPolicy):
    """重试策略"""
    
    def __init__(self, max_retries: int = 3, delay: float = 1.0, backoff_factor: float = 2.0, max_delay: Optional[float] = None):
        self.max_retries = max_retries
        self.delay = delay
        self.backoff_factor = backoff_factor
        self.max_delay = max_delay
    
    def before_read(self, ctx: StrategyContext) -> None:
        pass
    
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        pass
    
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        return ctx.attempt < self.max_retries
    
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        delay = self.delay * (self.backoff_factor ** (ctx.attempt - 1))
        if self.max_delay is not None:
            return min(delay, self.max_delay)
        return delay


class RateLimitPolicy(ReadPolicy):
    """流控策略"""
    
    def __init__(self, interval: float = 0.0):
        self.interval = interval
        self._last_request_at = 0.0
        self._lock = threading.Lock()
    
    def before_read(self, ctx: StrategyContext) -> None:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_request_at
            wait_seconds = max(0.0, self.interval - elapsed)
            if wait_seconds > 0:
                logger.debug(f"Rate limiter: waiting {wait_seconds:.2f}s")
                time.sleep(wait_seconds)
            self._last_request_at = time.monotonic()
    
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        pass
    
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        return False
    
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        return 0.0


class MockPolicy(ReadPolicy):
    """Mock策略"""
    
    def __init__(self, enabled: bool = False, mock_data_dir: str = "data/input/daily"):
        self.enabled = enabled
        self.mock_data_dir = mock_data_dir
    
    def before_read(self, ctx: StrategyContext) -> None:
        pass
    
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        pass
    
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        return False
    
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        return 0.0
    
    def is_mock_enabled(self) -> bool:
        return self.enabled
