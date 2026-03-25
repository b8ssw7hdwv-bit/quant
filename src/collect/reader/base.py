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
from typing import Callable, Dict, Any, Optional
from datetime import datetime

import pandas as pd

from ..context import ExecutionContext, PlanInfo
from ..exceptions import DataFetchError, MockDataNotFoundError, RetryExhaustedError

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
    
    模板方法定义流程：
    1. read() - 模板方法（final），定义整体流程
    2. _read_internal() - 抽象方法，子类实现核心读取逻辑
    3. _build_params() - 钩子方法，可选覆盖
    4. _validate_data() - 钩子方法，可选覆盖
    
    通用功能：
    - Mock 模式支持
    - 自动重试
    - 流控支持
    - 错误处理
    """

    def __init__(self, source: str, reader_type: str, config: dict):
        self.source = source
        self.reader_type = reader_type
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
        
        logger.info(f"Reader initialized: {self.__class__.__name__}, source={source}, type={reader_type}")

    # ========================================================================
    # 模板方法（final）- 定义整体流程
    # ========================================================================
    
    def read(self, exec_ctx: ExecutionContext) -> None:
        """
        读取数据（模板方法，final）
        
        流程：
        1. 获取步骤上下文
        2. 构建请求参数
        3. Mock 模式检查
        4. 流控等待
        5. 带重试的数据读取
        6. 数据验证
        7. 标记完成
        
        子类不需要覆盖此方法，只需实现 _read_internal()
        """
        # 1. 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            logger.debug("No pending steps available")
            return
        
        # 2. 构建参数
        step_info = reader_step_ctx.get_step_info()
        params = self._build_params(step_info)
        plan_info = exec_ctx.get_plan()
        
        logger.info(f"Reading data: {self._get_step_description(step_info)}")
        
        try:
            # 3. Mock 模式检查
            if self.mock_mode:
                logger.info(f"Reading from mock data: {self.mock_data_dir}")
                df = self._read_from_mock(params, plan_info)
            else:
                # 4-5. 流控 + 重试读取
                logger.debug(f"Reading from {self.source} API")
                df = self._read_with_retry(params)
            
            # 6. 数据验证（可选）
            self._validate_data(df, params)
            
            # 7. 标记完成
            self._finalize_read(exec_ctx, reader_step_ctx, df)
            
            logger.info(f"Read completed: {len(df)} rows")
            
        except Exception as e:
            logger.error(f"Read failed: {e}", exc_info=True)
            reader_step_ctx.fail(str(e))
            raise

    # ========================================================================
    # 抽象方法 - 子类必须实现
    # ========================================================================
    
    @abstractmethod
    def _read_internal(self, params: Dict[str, Any]) -> pd.DataFrame:
        """
        实际数据读取逻辑（子类实现）
        
        只负责调用数据源 API 获取数据，不包含：
        - 重试逻辑
        - 流控
        - Mock 模式
        - 错误处理
        
        Args:
            params: 请求参数字典
        
        Returns:
            pd.DataFrame: 读取的数据
        """
        pass

    # ========================================================================
    # 钩子方法 - 子类可选覆盖
    # ========================================================================
    
    def _build_params(self, step_info) -> Dict[str, Any]:
        """
        构建请求参数（钩子方法，可选覆盖）
        
        默认实现从 step_info 提取通用参数
        
        Args:
            step_info: 步骤信息
            
        Returns:
            参数字典
        """
        params = {}
        
        if step_info.code:
            params["code"] = step_info.code
        if step_info.period:
            params["period"] = step_info.period
        if step_info.freq:
            params["freq"] = step_info.freq
        if step_info.timeline_date:
            params["date"] = self._format_date(step_info.timeline_date)
        if step_info.timeline_start:
            params["start_date"] = self._format_date(step_info.timeline_start)
        if step_info.timeline_end:
            params["end_date"] = self._format_date(step_info.timeline_end)
        
        return params
    
    def _validate_data(self, df: pd.DataFrame, params: Dict[str, Any]) -> None:
        """
        数据验证（钩子方法，可选覆盖）
        
        默认实现：检查 DataFrame 是否为空
        
        Args:
            df: 读取的数据
            params: 请求参数
        """
        if df.empty:
            logger.warning(f"Read returned empty DataFrame: {params}")

    # ========================================================================
    # 通用方法 - 模板方法调用
    # ========================================================================
    
    def _read_with_retry(self, params: Dict[str, Any]) -> pd.DataFrame:
        """
        带重试和流控的读取
        
        Args:
            params: 请求参数
            
        Returns:
            pd.DataFrame: 读取的数据
        """
        last_error = None
        
        for attempt in range(1, self.retry_count + 1):
            try:
                # 流控等待
                self._respect_rate_limit()
                
                # 执行读取
                self._stats['total_requests'] += 1
                logger.debug(f"Read attempt {attempt}/{self.retry_count}")
                
                df = self._read_internal(params)
                
                self._stats['successful_requests'] += 1
                return df
                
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
            details={"last_error": str(last_error), "params": params}
        )
    
    def _finalize_read(
        self, 
        exec_ctx: ExecutionContext, 
        reader_step_ctx, 
        df: pd.DataFrame
    ) -> None:
        """
        标记读取完成
        
        Args:
            exec_ctx: 执行上下文
            reader_step_ctx: Reader 步骤上下文
            df: 读取的数据
        """
        if getattr(exec_ctx, "mode", None) == "async":
            # 异步模式：保存 CSV
            csv_path = exec_ctx.persist_current_step_dataframe(df, mapped=False)
            reader_step_ctx.ready(len(df), csv_path)
        else:
            # 同步模式：内存传递
            reader_step_ctx.ready(len(df), df)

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
    
    def _read_from_mock(self, params: dict, plan_info: PlanInfo, date_key: str = "date") -> pd.DataFrame:
        """
        从 Mock 目录读取文件
        
        Args:
            params: 请求参数
            plan_info: 计划信息
            date_key: 日期参数键名
            
        Returns:
            pd.DataFrame: 读取的数据
        """
        mock_dir = self.mock_data_dir
        
        if not os.path.exists(mock_dir):
            raise MockDataNotFoundError(f"Mock directory not found: {mock_dir}")
        
        if os.path.isfile(mock_dir):
            return pd.read_csv(mock_dir)
        
        # 构建预期的文件名
        business_type = plan_info.business_type
        matching = plan_info.matching_strategy
        timeline_cut = plan_info.timeline_cut_strategy
        
        if matching == "timeline" and date_key in params:
            date_str = str(params[date_key]).replace("-", "")
            expected_filename = f"{business_type}_{matching}_{timeline_cut}_{date_str}.csv"
        elif matching == "code" and "code" in params:
            expected_filename = f"{business_type}_{matching}_{timeline_cut}_{params['code']}.csv"
        else:
            expected_filename = f"{business_type}_{matching}_{timeline_cut}.csv"
        
        expected_file_path = os.path.join(mock_dir, expected_filename)
        
        if os.path.exists(expected_file_path):
            logger.info(f"Reading mock file: {expected_file_path}")
            return pd.read_csv(expected_file_path)
        
        # 回退：读取目录中的第一个 CSV 文件
        csv_files = sorted(f for f in os.listdir(mock_dir) if f.endswith(".csv"))
        if csv_files:
            file_path = os.path.join(mock_dir, csv_files[0])
            logger.warning(f"Expected mock file not found, using fallback: {file_path}")
            return pd.read_csv(file_path)
        
        return pd.DataFrame()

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
