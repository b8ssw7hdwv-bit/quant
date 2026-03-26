"""
上下文模块

实现角色隔离的上下文管理：
- ExecutionContext: 任务级上下文（全局）
- ReaderStepContext: Reader 专用步骤上下文
- MapperStepContext: Mapper 专用步骤上下文  
- WriterStepContext: Writer 专用步骤上下文
"""
from dataclasses import dataclass
from datetime import datetime, date
from typing import Optional, List
import pandas as pd
import os
import logging
from pathlib import Path

from .database import Database, StepDao, Columns
from src.config import VALID_FREQS

logger = logging.getLogger(__name__)


@dataclass
class PlanInfo:
    """执行计划信息"""
    id: int
    name: str
    source: str
    business_type: str
    matching_strategy: str
    code_pattern: str
    trade_date_pattern: str
    timeline_cut_strategy: str
    status: str = 'initializing'
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    def is_timeline_mode(self) -> bool:
        return self.matching_strategy == 'timeline'

    def is_code_mode(self) -> bool:
        return self.matching_strategy == 'code'


@dataclass
class StepInfo:
    """执行步骤信息"""
    id: int
    plan_id: int
    code: Optional[str] = None
    period: Optional[str] = None
    freq: Optional[int] = None
    timeline_date: Optional[date] = None
    timeline_start: Optional[date] = None
    timeline_end: Optional[date] = None
    status: str = 'pending'
    record_read: int = 0
    record_write: int = 0
    record_fail: int = 0
    csv_file_path: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_msg: Optional[str] = None
    try_count: int = 0
    
    def __post_init__(self):
        """验证频率值是否合法"""
        if self.freq is not None and self.freq not in VALID_FREQS:
            raise ValueError(f"Invalid freq: {self.freq}. Must be one of: {sorted(VALID_FREQS)}")
    
    def get_description(self) -> str:
        """获取步骤描述"""
        if self.code:
            return f"{self.code} [{self.timeline_start}~{self.timeline_end}]"
        return f"{self.timeline_date} [{self.period}]"

    def get_step_description(self) -> str:
        if self.code:
            return f"Code={self.code}, Period={self.period}, Range={self.timeline_start}~{self.timeline_end}"
        return f"Date={self.timeline_date}, Period={self.period}"


class _InternalStepContext:
    """内部完整上下文 - 供 ExecutionContext 使用"""
    
    def __init__(self, step_info: StepInfo, database: Database, step_dao: StepDao, mode: str = 'sync'):
        self._step_info = step_info
        self._db = database
        self._step_dao = step_dao
        self._mode = mode
        self._data_frame: Optional[pd.DataFrame] = None
        self._mapped_data_frame: Optional[pd.DataFrame] = None
        self._read_completed = False
        self._map_completed = False

    def get_step_info(self) -> StepInfo:
        return self._step_info

    def get_plan_id(self) -> int:
        return self._step_info.plan_id

    @property
    def step_id(self) -> int:
        return self._step_info.id

    @property
    def mode(self) -> str:
        return self._mode

    def set_data_frame(self, df: pd.DataFrame) -> None:
        self._data_frame = df

    def get_data_frame(self) -> pd.DataFrame:
        if self._data_frame is not None:
            return self._data_frame
        raise ValueError(f"No data available for step {self._step_info.id}")

    def set_mapped_data_frame(self, df: pd.DataFrame) -> None:
        if not df.empty:
            df = df.copy()
            # 使用常量定义列名
            df[Columns.STEP_PLAN_ID] = self._step_info.plan_id
            df[Columns.ID] = self._step_info.id
        self._mapped_data_frame = df

    def get_mapped_data_frame(self) -> pd.DataFrame:
        if self._mapped_data_frame is not None:
            return self._mapped_data_frame
        raise ValueError(f"No mapped data available for step {self._step_info.id}")

    def _get_table_name(self) -> str:
        if self._step_info.freq is not None:
            return 'jnl_code_min'
        elif self._step_info.code is not None:
            return 'jnl_code_period'
        return 'jnl_timeline_period'

    def update_read_status(self, record_count: int, csv_file_path: Optional[str] = None) -> None:
        if csv_file_path:
            # 更新本地 step_info 的 csv_file_path
            self._step_info.csv_file_path = csv_file_path
            self._step_dao.update_step(
                self._step_info.id,
                self._get_table_name(),
                status='processing',
                record_read=record_count,
                csv_file_path=csv_file_path
            )
        else:
            self._step_dao.update_status(self._step_info.id, self._get_table_name(), 'processing', record_count, is_start=True)
        self._step_info.status = 'processing'
        self._step_info.record_read = record_count
        if csv_file_path:
            self._step_info.csv_file_path = csv_file_path
        self._read_completed = True

    def update_map_status(self, record_count: int) -> None:
        self._step_dao.update_status(self._step_info.id, self._get_table_name(), 'processing', record_count, is_start=False)
        self._step_info.record_write = record_count
        self._map_completed = True

    def update_write_status(self, record_write: int, record_fail: int = 0) -> None:
        self._step_dao.update_status(self._step_info.id, self._get_table_name(), 'done', record_write, is_start=False, is_finish=True)
        self._step_info.status = 'done'
        self._step_info.record_write = record_write
        self._step_info.record_fail = record_fail

    def get_table_name(self) -> str:
        return self._get_table_name()
    
    def mark_error(self, error_msg: str) -> None:
        self._step_dao.mark_error(self._step_info.id, self._get_table_name(), error_msg)
        self._step_info.status = 'error'
        self._step_info.error_msg = error_msg

    def mark_read_completed(self) -> None:
        self._read_completed = True

    def mark_map_completed(self) -> None:
        self._map_completed = True

    def is_read_completed(self) -> bool:
        return self._read_completed

    def is_map_completed(self) -> bool:
        return self._map_completed


class ReaderStepContext:
    def __init__(self, internal: _InternalStepContext, exec_ctx: 'ExecutionContext' = None):
        self._internal = internal
        self._exec_ctx = exec_ctx
    def get_step_info(self) -> StepInfo:
        return self._internal.get_step_info()
    def get_data_frame(self) -> pd.DataFrame:
        return self._internal.get_data_frame()
    def ready(self, df: pd.DataFrame) -> None:
        """标记读取完成
        
        Args:
            df: 读取的数据
        """
        record_count = len(df)
        self._internal.set_data_frame(df)
        
        # 处理异步模式下的持久化
        path = None
        if self._exec_ctx and self._exec_ctx.mode == "async":
            path = self._exec_ctx._persist_current_step_dataframe(df, mapped=False)
        
        self._internal.update_read_status(record_count, path)


class MapperStepContext:
    def __init__(self, internal: _InternalStepContext, exec_ctx: 'ExecutionContext' = None):
        self._internal = internal
        self._exec_ctx = exec_ctx
    def get_step_info(self) -> StepInfo:
        return self._internal.get_step_info()
    def get_data_frame(self) -> pd.DataFrame:
        # 首先尝试从内存获取
        if self._internal._data_frame is not None:
            return self._internal._data_frame
        # 如果内存中没有，尝试从CSV文件读取
        step_info = self._internal.get_step_info()
        if step_info.csv_file_path and self._exec_ctx:
            full_path = os.path.join(self._exec_ctx._work_dir, step_info.csv_file_path)
            if os.path.exists(full_path):
                return pd.read_csv(full_path)
        raise ValueError(f"No data available for step {step_info.id}")
    def get_mapped_data_frame(self) -> pd.DataFrame:
        # 首先尝试从内存获取
        if self._internal._mapped_data_frame is not None:
            return self._internal._mapped_data_frame
        # 如果内存中没有，尝试从CSV文件读取
        step_info = self._internal.get_step_info()
        if step_info.csv_file_path and self._exec_ctx:
            full_path = os.path.join(self._exec_ctx._work_dir, step_info.csv_file_path)
            mapped_path = full_path.replace('.csv', '_mapped.csv')
            if os.path.exists(mapped_path):
                return pd.read_csv(mapped_path)
        raise ValueError(f"No mapped data available for step {step_info.id}")
    def ready(self, df: pd.DataFrame) -> None:
        """标记映射完成
        
        Args:
            df: 映射后的数据
        """
        record_count = len(df)
        self._internal.set_mapped_data_frame(df)
        
        # 处理异步模式下的持久化
        if self._exec_ctx and self._exec_ctx.mode == "async":
            self._exec_ctx._persist_current_step_dataframe(df, mapped=True)
        
        self._internal.update_map_status(record_count)  # 暂时不传递path，因为map阶段不需要更新path


class WriterStepContext:
    def __init__(self, internal: _InternalStepContext, exec_ctx: 'ExecutionContext' = None):
        self._internal = internal
        self._exec_ctx = exec_ctx
    def get_step_info(self) -> StepInfo:
        return self._internal.get_step_info()
    def get_mapped_data_frame(self) -> pd.DataFrame:
        # 首先尝试从内存获取
        if self._internal._mapped_data_frame is not None:
            return self._internal._mapped_data_frame
        # 如果内存中没有，尝试从CSV文件读取
        step_info = self._internal.get_step_info()
        if step_info.csv_file_path and self._exec_ctx:
            full_path = os.path.join(self._exec_ctx._work_dir, step_info.csv_file_path)
            mapped_path = full_path.replace('.csv', '_mapped.csv')
            if os.path.exists(mapped_path):
                return pd.read_csv(mapped_path)
        raise ValueError(f"No mapped data available for step {step_info.id}")
    def ready(self, record_write: int) -> None:
        self._internal.update_write_status(record_write, 0)


class ExecutionContext:
    def __init__(
        self,
        plan_info: PlanInfo,
        database: Database,
        step_dao: StepDao,
        mode: str = 'sync',
        work_dir: str = 'work',
        max_retries: int = 3,
    ):
        if not plan_info:
            raise ValueError("plan_info is required")
        if not database:
            raise ValueError("database is required")
        if not step_dao:
            raise ValueError("step_dao is required")
        if not work_dir:
            raise ValueError("work_dir is required")
        
        self._plan_info = plan_info
        self._db = database
        self._step_dao = step_dao
        self._mode = mode
        # 将 work_dir 转换为绝对路径，确保路径一致性
        self._work_dir = os.path.abspath(work_dir)
        self._max_retries = max_retries
        self._current_step_ctx: Optional[_InternalStepContext] = None
        self._reader_step_ctx: Optional[ReaderStepContext] = None
        self._mapper_step_ctx: Optional[MapperStepContext] = None
        self._writer_step_ctx: Optional[WriterStepContext] = None

    def get_plan(self) -> PlanInfo:
        return self._plan_info

    def get_plan_id(self) -> int:
        return self._plan_info.id

    @property
    def plan_info(self) -> PlanInfo:
        return self._plan_info

    def begin_step(self, max_retries: int = 3) -> Optional[ReaderStepContext]:
        table_name = self._get_table_name()
        step_dict = self._step_dao.claim_step(self._plan_info.id, table_name, max_retries or self._max_retries)
        if not step_dict:
            return None
        
        step_info = StepInfo(**step_dict)
        self._current_step_ctx = _InternalStepContext(step_info, self._db, self._step_dao, self._mode)
        self._reader_step_ctx = ReaderStepContext(self._current_step_ctx, self)  # 传入 ExecutionContext 引用
        self._mapper_step_ctx = MapperStepContext(self._current_step_ctx, self)  # 传入 ExecutionContext 引用
        self._writer_step_ctx = WriterStepContext(self._current_step_ctx, self)  # 传入 ExecutionContext 引用
        return self._reader_step_ctx

    def _claim_next_step(self):
        reader_ctx = self.begin_step(self._max_retries)
        return self._current_step_ctx if reader_ctx is not None else None

    def get_mapper_step_context(self) -> Optional[MapperStepContext]:
        return self._mapper_step_ctx

    def get_writer_step_context(self) -> Optional[WriterStepContext]:
        return self._writer_step_ctx

    def end_step(self) -> None:
        self._current_step_ctx = None
        self._reader_step_ctx = None
        self._mapper_step_ctx = None
        self._writer_step_ctx = None

    def _detach_current_step(self):
        internal = self._current_step_ctx
        self.end_step()
        return internal

    def _bind_step(self, internal: _InternalStepContext) -> "ExecutionContext":
        bound = ExecutionContext(
            self._plan_info,
            self._db,
            self._step_dao,
            self._mode,
            self._work_dir,
            self._max_retries,
        )
        bound._current_step_ctx = internal
        bound._reader_step_ctx = ReaderStepContext(internal, bound)  # 传入 ExecutionContext 引用
        bound._mapper_step_ctx = MapperStepContext(internal, bound)  # 传入 ExecutionContext 引用
        bound._writer_step_ctx = WriterStepContext(internal, bound)  # 传入 ExecutionContext 引用
        return bound

    def mark_current_step_error(self, error_msg: str) -> None:
        if self._current_step_ctx:
            self._current_step_ctx.mark_error(error_msg)
        self.end_step()

    def _has_current_step(self) -> bool:
        return self._current_step_ctx is not None

    def _get_table_name(self) -> str:
        if self._plan_info.matching_strategy == 'code':
            return 'jnl_code_min' if self._plan_info.timeline_cut_strategy.endswith('m') else 'jnl_code_period'
        return 'jnl_timeline_period'

    def get_pending_count(self) -> int:
        return self._step_dao.count_pending(self._plan_info.id, self._get_table_name())

    def mark_plan_finished(self) -> None:
        self._plan_info.status = 'finished'
        self._plan_info.finished_at = datetime.now()

    def recover_processing_steps(self) -> int:
        if hasattr(self._step_dao, "requeue_processing"):
            return self._step_dao.requeue_processing(self._plan_info.id, self._get_table_name())
        return 0

    def get_processing_count(self) -> int:
        return self._step_dao.count_by_status(self._plan_info.id, self._get_table_name(), ('processing',))

    def get_error_count(self) -> int:
        return self._step_dao.count_by_status(self._plan_info.id, self._get_table_name(), ('error',))

    def has_pending_steps(self) -> bool:
        """检查是否有待处理的步骤"""
        return self.get_pending_count() > 0

    @property
    def mode(self) -> str:
        return self._mode

    def _persist_current_step_dataframe(self, df: pd.DataFrame, mapped: bool = False) -> str:
        """内部方法：持久化当前步骤的数据到 CSV 文件
        
        Args:
            df: 要持久化的数据
            mapped: 是否为映射后的数据
            
        Returns:
            相对路径
        """
        if self._current_step_ctx is None:
            raise ValueError("No current step attached")
        step_info = self._current_step_ctx.get_step_info()
        
        # 总是重新构建文件名，确保使用合法的频率值
        filename = self._build_step_file_path(step_info)
        
        # 构建完整路径
        full_path = os.path.join(self._work_dir, filename)
        
        if mapped:
            path = full_path.replace(".csv", "_mapped.csv")
        else:
            path = full_path
        
        # 确保目录存在
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
        
        # 存储相对路径到数据库
        step_info.csv_file_path = filename
        return filename

    def _build_step_file_path(self, step_info: StepInfo) -> str:
        # 构建文件名
        identifier_parts: List[str] = [f"step_{step_info.id}"]
        if step_info.code:
            identifier_parts.append(step_info.code.replace("/", "_"))
        if step_info.timeline_date:
            identifier_parts.append(step_info.timeline_date.isoformat())
        elif step_info.timeline_start and step_info.timeline_end:
            identifier_parts.append(f"{step_info.timeline_start.isoformat()}_{step_info.timeline_end.isoformat()}")
        if step_info.freq is not None:
            # 使用config.py中的VALID_FREQS验证频率值
            if step_info.freq in VALID_FREQS:
                identifier_parts.append(f"{step_info.freq}m")
        if step_info.period:
            identifier_parts.append(step_info.period)
        filename = "__".join(identifier_parts) + ".csv"
        # 直接返回文件名，因为工作目录的结构已经由get_work_dir方法确定
        return filename
