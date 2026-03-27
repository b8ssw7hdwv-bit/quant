"""
重试管理器 - 管理步骤的重试逻辑
"""

import logging
import time
import random
from typing import Optional, Callable, Any, Tuple, Dict
from dataclasses import dataclass

from .models import Step, RetryPolicy


logger = logging.getLogger(__name__)


@dataclass
class RetryResult:
    """重试结果"""
    success: bool
    attempt_count: int
    last_exception: Optional[Exception]
    total_delay: float
    result: Any = None


class RetryManager:
    """重试管理器"""
    
    def __init__(self, default_policy: Optional[RetryPolicy] = None):
        self.default_policy = default_policy or RetryPolicy()
        self._retry_stats: Dict[str, Dict[str, int]] = {}
    
    def execute_with_retry(
        self,
        func: Callable,
        step: Step,
        policy: Optional[RetryPolicy] = None,
        *args,
        **kwargs
    ) -> RetryResult:
        """
        带重试机制的函数执行
        
        Args:
            func: 要执行的函数
            step: 关联的步骤
            policy: 重试策略（如果不提供则使用默认策略）
            *args, **kwargs: 传递给函数的参数
        
        Returns:
            RetryResult: 重试结果
        """
        policy = policy or self.default_policy
        attempt = 0
        total_delay = 0.0
        last_exception = None
        
        while attempt <= policy.max_retries:
            try:
                logger.debug(f"Executing attempt {attempt + 1}/{policy.max_retries + 1} for step {step.step_id}")
                
                result = func(*args, **kwargs)
                
                self._record_retry_stats(step.step_id, "success")
                
                return RetryResult(
                    success=True,
                    attempt_count=attempt + 1,
                    last_exception=None,
                    total_delay=total_delay,
                    result=result
                )
            
            except Exception as e:
                last_exception = e
                attempt += 1
                
                logger.warning(
                    f"Attempt {attempt}/{policy.max_retries + 1} failed for step {step.step_id}: {e}"
                )
                
                self._record_retry_stats(step.step_id, "failure")
                
                if attempt > policy.max_retries:
                    logger.error(f"Max retries ({policy.max_retries}) reached for step {step.step_id}")
                    break
                
                if not policy.is_retryable(e):
                    logger.warning(f"Exception {type(e).__name__} is not retryable, stopping")
                    break
                
                delay = policy.get_delay(attempt - 1)
                jitter = random.uniform(0.8, 1.2)
                actual_delay = delay * jitter
                
                logger.info(f"Waiting {actual_delay:.2f}s before retry {attempt + 1}")
                time.sleep(actual_delay)
                total_delay += actual_delay
        
        return RetryResult(
            success=False,
            attempt_count=attempt,
            last_exception=last_exception,
            total_delay=total_delay
        )
    
    def should_retry_step(self, step: Step, policy: Optional[RetryPolicy] = None) -> bool:
        """
        判断步骤是否应该重试
        
        Args:
            step: 步骤对象
            policy: 重试策略
        
        Returns:
            bool: 是否应该重试
        """
        policy = policy or self.default_policy
        
        if step.retry_count >= policy.max_retries:
            return False
        
        return True
    
    def _record_retry_stats(self, step_id: str, outcome: str) -> None:
        """记录重试统计"""
        if step_id not in self._retry_stats:
            self._retry_stats[step_id] = {"success": 0, "failure": 0}
        
        self._retry_stats[step_id][outcome] += 1
    
    def get_retry_stats(self, step_id: str) -> Optional[Dict[str, int]]:
        """获取重试统计"""
        return self._retry_stats.get(step_id)
    
    def get_all_retry_stats(self) -> Dict[str, Dict[str, int]]:
        """获取所有重试统计"""
        return self._retry_stats.copy()
    
    def clear_retry_stats(self, step_id: Optional[str] = None) -> None:
        """清除重试统计"""
        if step_id:
            self._retry_stats.pop(step_id, None)
        else:
            self._retry_stats.clear()


class ExponentialBackoffPolicy(RetryPolicy):
    """指数退避重试策略"""
    
    def __init__(
        self,
        max_retries: int = 5,
        initial_delay: float = 1.0,
        max_delay: float = 300.0,
        backoff_base: float = 2.0
    ):
        super().__init__(
            max_retries=max_retries,
            retry_delay=initial_delay,
            backoff_factor=backoff_base,
            max_delay=max_delay
        )


class FixedDelayPolicy(RetryPolicy):
    """固定延迟重试策略"""
    
    def __init__(
        self,
        max_retries: int = 3,
        delay: float = 5.0
    ):
        super().__init__(
            max_retries=max_retries,
            retry_delay=delay,
            backoff_factor=1.0,
            max_delay=delay
        )


class LinearBackoffPolicy(RetryPolicy):
    """线性退避重试策略"""
    
    def __init__(
        self,
        max_retries: int = 5,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        increment: float = 2.0
    ):
        super().__init__(
            max_retries=max_retries,
            retry_delay=initial_delay,
            backoff_factor=1.0,
            max_delay=max_delay
        )
        self.increment = increment
    
    def get_delay(self, attempt: int) -> float:
        """计算第 N 次重试的延迟（线性增长）"""
        delay = self.retry_delay + (attempt * self.increment)
        return min(delay, self.max_delay)


# 全局重试管理器实例
_retry_manager = RetryManager()


def get_retry_manager() -> RetryManager:
    """获取全局重试管理器"""
    return _retry_manager
