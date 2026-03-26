"""
Reader 基类 - 模板方法模式

设计原则：
1. 模板方法定义流程框架（read 方法）
2. 抽象方法由子类实现核心逻辑（_read_internal）
3. 通用逻辑（重试/流控/Mock）在父类实现
4. 子类只关注数据源特定的读取逻辑

使用示例：
```python
class BaostockDailyReader(BaseReader):
    def _read_internal(self, params):
        # 只负责调用 Baostock API
        rs = bs.query_history_k_data_plus(...)
        return self._rows_to_dataframe(rs)
```
"""
import os
import threading
import time
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, Optional

import pandas as pd

from ..context import ExecutionContext
from ..exceptions import MockDataNotFoundError, RetryExhaustedError
from src.config import ReaderConfig

logger = logging.getLogger(__name__)


@dataclass
class RetryConfig:
    """重试配置"""
    delay: float = 1.0
    backoff_factor: float = 2.0
    max_delay: Optional[float] = None
    retryable_exceptions: list = field(default_factory=lambda: [Exception])

    def get_delay(self, attempt: int) -> float:
        """计算第 N 次重试的延迟（指数退避）"""
        delay = self.delay * (self.backoff_factor ** attempt)
        if self.max_delay is not None:
            return min(delay, self.max_delay)
        return delay

    def is_retryable(self, exc: Exception) -> bool:
        """判断异常是否可重试"""
        if not self.retryable_exceptions:
            return True
        return any(isinstance(exc, exc_type) for exc_type in self.retryable_exceptions)


class RateLimiter:
    """
    流控器
    
    支持两种模式：
    - fixed_interval: 固定间隔
    - sliding_window: 滑动窗口
    """
    
    def __init__(
        self, 
        mode: str = "fixed_interval",
        interval: float = 0.0,
        window_size: float = 1.0,
        max_requests: int = 1
    ):
        self.mode = mode
        self.interval = interval
        self.window_size = window_size
        self.max_requests = max_requests
        self._last_request_at = 0.0
        self._request_times: list = []
        self._lock = threading.Lock()

    def wait_if_needed(self) -> None:
        """如果需要，等待以满足流控要求"""
        with self._lock:
            now = time.monotonic()
            
            if self.mode == "fixed_interval":
                self._wait_fixed_interval(now)
            else:
                self._wait_sliding_window(now)
    
    def _wait_fixed_interval(self, now: float) -> None:
        """固定间隔流控"""
        elapsed = now - self._last_request_at
        wait_seconds = max(0.0, self.interval - elapsed)
        if wait_seconds > 0:
            logger.debug(f"Rate limiter (fixed): waiting {wait_seconds:.2f}s")
            time.sleep(wait_seconds)
        self._last_request_at = time.monotonic()

    def _wait_sliding_window(self, now: float) -> None:
        """滑动窗口流控"""
        # 清理窗口外的请求记录
        self._request_times = [ts for ts in self._request_times if now - ts < self.window_size]
        
        # 如果窗口内请求数已达上限，等待
        if len(self._request_times) >= self.max_requests:
            sleep_seconds = self.window_size - (now - self._request_times[0])
            if sleep_seconds > 0:
                logger.debug(f"Rate limiter (sliding): waiting {sleep_seconds:.2f}s")
                time.sleep(sleep_seconds)
        
        # 重新清理并记录本次请求
        self._request_times = [ts for ts in self._request_times if time.monotonic() - ts < self.window_size]
        self._request_times.append(time.monotonic())


class BaseReader(ABC):
    """
    Reader 抽象基类（模板方法模式）
    
    设计原则：
    1. 父类负责通用逻辑，子类负责核心业务逻辑
    2. 模板方法定义整体流程，抽象方法由子类实现
    3. 明确职责边界，避免子类干预父类逻辑
    
    模板方法定义流程：
    1. read() - 模板方法（final），定义整体流程
    2. _read_internal() - 抽象方法，子类实现核心读取逻辑
    
    通用功能（父类自动处理）：
    - Mock 模式支持：根据配置自动切换到 Mock 模式
    - 自动重试：配置化的重试机制，支持指数退避
    - 流控支持：固定间隔或滑动窗口模式
    - 错误处理：统一捕获和传播异常
    
    使用方式：
    1. 子类必须实现 _read_internal() 方法
    2. 子类在 _read_internal() 中必须：
       - 调用 exec_ctx.begin_step() 获取步骤上下文
       - 实现具体的数据读取逻辑
       - 调用 reader_step_ctx.ready(read_df) 标记完成并传递读取的数据
    3. 子类不应重写 read() 方法
    4. 子类可选择性覆盖：
       - _read_from_mock()：自定义 Mock 数据读取逻辑
       - _is_retryable()：自定义可重试异常判断
    
    配置说明：
    - mock_mode: 是否启用 Mock 模式
    - mock_data_dir: Mock 数据目录
    - retry_count: 重试次数
    - retry_delay: 重试延迟
    - retry_backoff_factor: 重试延迟增长因子
    - interval: 流控间隔
    - rate_limit: 流控配置
    """

    def __init__(self, config: dict):
        if config is None:
            raise ValueError("config is required")
        if not isinstance(config, dict):
            raise ValueError("config must be a dictionary")
        
        # 使用 ReaderConfig 验证配置
        reader_config = ReaderConfig.from_dict(config)
        errors = reader_config.validate()
        if errors:
            raise ValueError(f"Invalid reader config: {errors}")
        
        # 从 config 中提取参数
        self.source = config.get("source")
        self.reader_type = config.get("type")
        self.config = config
        
        # Mock 模式配置
        self.mock_mode = config.get("mock_mode", False)
        self.mock_data_dir = config.get("mock_data_dir", "data/input/daily")
        
        # 重试配置
        retry_cfg = config.get("retry", {})
        self.retry_count = config.get("retry_count", retry_cfg.get("max_retries", 3))
        self.retry_delay = config.get("retry_delay", retry_cfg.get("delay", 1.0))
        self.retry_backoff_factor = retry_cfg.get("backoff_factor", 2.0)
        self.retry_max_delay = retry_cfg.get("max_delay")
        
        # 流控配置
        self.interval = config.get("interval", 0)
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
        
        # 统计信息
        self._stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'retries': 0,
            'total_wait_time': 0.0
        }
        
        logger.info(f"Reader initialized: {self.__class__.__name__}, source={self.source}, type={self.reader_type}")

    # ========================================================================
    # 模板方法（final）- 定义整体流程
    # ========================================================================
    
    def read(self, exec_ctx: ExecutionContext) -> None:
        """
        读取数据（模板方法，final）
        
        流程：
        1. Mock 模式检查
        2. 流控等待
        3. 带重试的数据读取
        
        子类需要在 _read_internal 中手动调用 exec_ctx.begin_step() 获取上下文
        并在完成后调用 reader_step_ctx.ready() 来标记完成
        """
        try:
            if self.mock_mode:
                logger.info(f"Reading from mock data: {self.mock_data_dir}")
                # Mock 模式下由基类处理步骤上下文
                reader_step_ctx = exec_ctx.begin_step()
                if reader_step_ctx is None:
                    logger.debug("No pending steps available")
                    return
                
                step_info = reader_step_ctx.get_step_info()
                logger.info(f"Reading data: {self._get_step_description(step_info)}")
                
                df = self._read_from_mock(reader_step_ctx)
                reader_step_ctx.ready(df)
            else:
                # 流控 + 重试读取
                logger.debug(f"Reading from {self.source} API")
                # 非 Mock 模式下由子类处理步骤上下文
                self._read_with_retry(exec_ctx)
            
        except Exception as e:
            logger.error(f"Read failed: {e}", exc_info=True)
            raise

    # ========================================================================
    # 抽象方法 - 子类必须实现
    # ========================================================================
    
    @abstractmethod
    def _read_internal(self, exec_ctx: ExecutionContext) -> None:
        """
        实际数据读取逻辑（子类实现）
        
        只负责调用数据源 API 获取数据，不包含：
        - 重试逻辑
        - 流控
        - Mock 模式
        - 错误处理
        
        子类必须在方法开始时调用 exec_ctx.begin_step() 获取上下文
        并在方法结束前调用 reader_step_ctx.ready(read_df) 来标记完成并传递读取的数据
        
        Args:
            exec_ctx: 执行上下文
        """
        pass

    # ========================================================================
    # 钩子方法 - 子类可选覆盖
    # ========================================================================
    


    # ========================================================================
    # 通用方法 - 模板方法调用
    # ========================================================================
    
    def _read_with_retry(self, exec_ctx: ExecutionContext) -> None:
        """
        带重试和流控的读取
        
        Args:
            exec_ctx: 执行上下文
        """
        last_error = None
        
        for attempt in range(1, self.retry_count + 1):
            try:
                # 流控等待
                self._respect_rate_limit()
                
                # 执行读取
                self._stats['total_requests'] += 1
                logger.debug(f"Read attempt {attempt}/{self.retry_count}")
                
                # 子类必须在 _read_internal 中调用 ready()
                self._read_internal(exec_ctx)
                
                self._stats['successful_requests'] += 1
                return
                
            except Exception as exc:
                self._stats['failed_requests'] += 1
                last_error = exc
                
                # 判断是否可重试
                if attempt < self.retry_count and self._is_retryable(exc):
                    delay = self._get_retry_delay(attempt)
                    self._stats['retries'] += 1
                    
                    logger.warning(
                        f"Read failed (attempt {attempt}), retrying in {delay:.2f}s: {exc}"
                    )
                    time.sleep(delay)
                else:
                    logger.error(f"Read failed after {attempt} attempts: {exc}")
                    break
        raise RetryExhaustedError(
            f"Failed after {self.retry_count} attempts: {last_error}",
            details={"last_error": str(last_error)}
        )
    


    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def _respect_rate_limit(self) -> None:
        """执行流控等待"""
        self._rate_limiter.wait_if_needed()
    
    def _is_retryable(self, exc: Exception) -> bool:
        """判断异常是否可重试"""
        return True  # 默认所有异常都可重试
    
    def _get_retry_delay(self, attempt: int) -> float:
        """计算重试延迟"""
        delay = self.retry_delay * (self.retry_backoff_factor ** max(0, attempt - 1))
        if self.retry_max_delay is not None:
            return min(delay, self.retry_max_delay)
        return delay
    
    def _format_date(self, date_obj) -> str:
        """格式化日期"""
        if hasattr(date_obj, 'strftime'):
            return date_obj.strftime("%Y-%m-%d")
        return str(date_obj)
    
    def _get_step_description(self, step_info) -> str:
        """获取步骤描述"""
        if step_info.code:
            return f"{step_info.code} [{step_info.timeline_start}~{step_info.timeline_end}]"
        return f"{step_info.timeline_date} [{step_info.period}]"
    
    def _read_from_mock(self, reader_step_ctx) -> pd.DataFrame:
        """
        从 Mock 目录读取文件
        
        Args:
            reader_step_ctx: Reader 步骤上下文
            
        Returns:
            pd.DataFrame: 读取的数据
        """
        mock_dir = self.mock_data_dir
        
        if not os.path.exists(mock_dir):
            raise MockDataNotFoundError(f"Mock directory not found: {mock_dir}")
        
        if os.path.isfile(mock_dir):
            return pd.read_csv(mock_dir)
        
        if reader_step_ctx is None:
            raise MockDataNotFoundError("No step context available for mock reading")
        
        step_info = reader_step_ctx.get_step_info()
        
        # 构建预期的文件名 - 使用固定格式，简化逻辑
        if step_info.timeline_date:
            date_str = step_info.timeline_date.strftime("%Y%m%d")
            expected_filename = f"mock_data_{date_str}.csv"
        elif step_info.code:
            expected_filename = f"mock_data_{step_info.code}.csv"
        else:
            raise MockDataNotFoundError("No timeline_date or code available for mock reading")
        
        expected_file_path = os.path.join(mock_dir, expected_filename)
        
        if os.path.exists(expected_file_path):
            logger.info(f"Reading mock file: {expected_file_path}")
            return pd.read_csv(expected_file_path)
        else:
            raise MockDataNotFoundError(f"Mock file not found: {expected_file_path}")

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return self._stats.copy()

    def reset_stats(self):
        """重置统计信息"""
        self._stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'retries': 0,
            'total_wait_time': 0.0
        }


class ReaderFactory:
    """Reader 工厂类"""
    
    _readers = {}

    @classmethod
    def register(cls, source: str, reader_class: type):
        """注册 Reader 类"""
        cls._readers[source] = reader_class
        logger.info(f"Registered reader: {source} -> {reader_class.__name__}")

    @classmethod
    def get(cls, source: str, reader_type: str, config: dict) -> BaseReader:
        """
        获取 Reader 实例
        
        Args:
            source: 数据源
            reader_type: Reader 类型
            config: 配置
            
        Returns:
            Reader 实例
        """
        # 确保 config 中包含 source 和 type
        config_with_source = config.copy()
        config_with_source["source"] = source
        config_with_source["type"] = reader_type

        # 首先检查注册的类
        if source in cls._readers:
            return cls._readers[source](config_with_source)
        
        # 然后尝试导入
        if source == "baostock":
            from .baostock.reader import BaostockReader
            return BaostockReader(config_with_source)
        elif source == "tushare":
            from .tushare.reader import TushareReader
            return TushareReader(config_with_source)
        else:
            raise ValueError(f"Unknown reader source: {source}")
