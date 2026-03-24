"""上下文模块 - 实现角色隔离"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
import pandas as pd
import os

from .database import Database, StepDao


@dataclass
class PlanInfo:
    """计划信息"""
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


@dataclass
class StepInfo:
    """步骤信息"""
    id: int
    plan_id: int
    code: Optional[str] = None
    period: Optional[str] = None
    freq: Optional[int] = None
    timeline_date: Optional[datetime] = None
    timeline_start: Optional[datetime] = None
    timeline_end: Optional[datetime] = None
    status: str = 'pending'
    record_read: int = 0
    record_write: int = 0
    record_fail: int = 0
    csv_file_path: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_msg: Optional[str] = None
    try_count: int = 0


class _InternalStepContext:
    """
    内部完整上下文 - 包含所有信息
    仅供 ExecutionContext 内部使用
    """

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
        if self._step_info.csv_file_path and os.path.exists(self._step_info.csv_file_path):
            return pd.read_csv(self._step_info.csv_file_path)
        raise ValueError("No data available")

    def set_mapped_data_frame(self, df: pd.DataFrame) -> None:
        # 添加 jnl_plan_id 和 jnl_step_id 字段
        if not df.empty:
            df['jnl_plan_id'] = self._step_info.plan_id
            df['jnl_step_id'] = self._step_info.id
        self._mapped_data_frame = df

    def get_mapped_data_frame(self) -> pd.DataFrame:
        if self._mapped_data_frame is not None:
            return self._mapped_data_frame
        if self._step_info.csv_file_path:
            mapped_path = self._step_info.csv_file_path.replace('.csv', '_mapped.csv')
            if os.path.exists(mapped_path):
                return pd.read_csv(mapped_path)
        raise ValueError("No mapped data available")

    def mark_read_completed(self) -> None:
        self._read_completed = True

    def mark_map_completed(self) -> None:
        self._map_completed = True

    def is_read_completed(self) -> bool:
        return self._read_completed

    def is_map_completed(self) -> bool:
        return self._map_completed

    def _get_table_name(self) -> str:
        if self._step_info.freq is not None:
            return 'jnl_code_min'
        elif self._step_info.code is not None:
            return 'jnl_code_period'
        return 'jnl_timeline_period'

    def update_read_status(self, record_count: int) -> None:
        self._step_dao.update_status(
            self._step_info.id, self._get_table_name(),
            'processing', record_count, is_start=True
        )
        self._step_info.status = 'processing'
        self._step_info.record_read = record_count

    def update_map_status(self, record_count: int) -> None:
        self._step_dao.update_status(
            self._step_info.id, self._get_table_name(),
            'processing', record_count, is_start=True
        )
        self._step_info.record_write = record_count

    def update_write_status(self, record_count: int) -> None:
        self._step_dao.update_status(
            self._step_info.id, self._get_table_name(),
            'done', record_count, is_start=False, is_finish=True
        )
        self._step_info.status = 'done'
        self._step_info.record_write = record_count

    def mark_error(self, error_msg: str) -> None:
        self._step_dao.mark_error(self._step_info.id, self._get_table_name(), error_msg)
        self._step_info.status = 'error'
        self._step_info.error_msg = error_msg


class ReaderStepContext:
    """
    Reader 专用 Step 上下文 - 只暴露 Reader 可用的方法
    """

    def __init__(self, internal: _InternalStepContext):
        self._internal = internal

    def get_step_info(self) -> StepInfo:
        return self._internal.get_step_info()

    def set_data_frame(self, df: pd.DataFrame) -> None:
        self._internal.set_data_frame(df)

    def get_data_frame(self) -> pd.DataFrame:
        return self._internal.get_data_frame()

    def ready(self, record_count: int, data_or_path=None) -> None:
        if isinstance(data_or_path, pd.DataFrame):
            self._internal.set_data_frame(data_or_path)
        self._internal.update_read_status(record_count)
        self._internal.mark_read_completed()

    def fail(self, error_msg: str) -> None:
        self._internal.mark_error(error_msg)


class MapperStepContext:
    """
    Mapper 专用 Step 上下文 - 只暴露 Mapper 可用的方法
    """

    def __init__(self, internal: _InternalStepContext):
        self._internal = internal

    def get_step_info(self) -> StepInfo:
        return self._internal.get_step_info()

    def get_data_frame(self) -> pd.DataFrame:
        return self._internal.get_data_frame()

    def set_mapped_data_frame(self, df: pd.DataFrame) -> None:
        self._internal.set_mapped_data_frame(df)

    def get_mapped_data_frame(self) -> pd.DataFrame:
        return self._internal.get_mapped_data_frame()

    def ready(self, record_count: int, data_or_path=None) -> None:
        if isinstance(data_or_path, pd.DataFrame):
            self._internal.set_mapped_data_frame(data_or_path)
        self._internal.update_map_status(record_count)
        self._internal.mark_map_completed()

    def fail(self, error_msg: str) -> None:
        self._internal.mark_error(error_msg)


class WriterStepContext:
    """
    Writer 专用 Step 上下文 - 只暴露 Writer 可用的方法
    """

    def __init__(self, internal: _InternalStepContext):
        self._internal = internal

    def get_step_info(self) -> StepInfo:
        return self._internal.get_step_info()

    def get_mapped_data_frame(self) -> pd.DataFrame:
        return self._internal.get_mapped_data_frame()

    def ready(self, record_count: int, data_or_path=None) -> None:
        self._internal.update_write_status(record_count)

    def fail(self, error_msg: str) -> None:
        self._internal.mark_error(error_msg)


class ExecutionContext:
    """任务级上下文 - 持有计划信息，管理内部 _InternalStepContext"""

    def __init__(self, plan_info: PlanInfo, database: Database, step_dao: StepDao, mode: str = 'sync'):
        self._plan_info = plan_info
        self._db = database
        self._step_dao = step_dao
        self._mode = mode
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

    def begin_step(self) -> Optional[ReaderStepContext]:
        """
        获取下一个待处理的步骤 - 由 Reader 调用
        返回 ReaderStepContext，仅暴露 Reader 可用的方法
        """
        table_name = self._get_table_name()
        
        step_dict = self._step_dao.get_pending_step(self._plan_info.id, table_name)
        
        if not step_dict:
            return None

        step_info = StepInfo(
            id=step_dict["id"],
            plan_id=step_dict["plan_id"],
            code=step_dict["code"],
            period=step_dict["period"],
            freq=step_dict["freq"],
            timeline_date=step_dict["timeline_date"],
            timeline_start=step_dict["timeline_start"],
            timeline_end=step_dict["timeline_end"],
            status=step_dict["status"],
            record_read=step_dict["record_read"],
            record_write=step_dict["record_write"],
            record_fail=step_dict["record_fail"],
            csv_file_path=step_dict["csv_file_path"],
            started_at=step_dict["started_at"],
            finished_at=step_dict["finished_at"],
            error_msg=step_dict["error_msg"],
            try_count=step_dict["try_count"]
        )

        self._step_dao.update_status(step_info.id, table_name, 'processing', is_start=True)
        
        self._current_step_ctx = _InternalStepContext(step_info, self._db, self._step_dao, self._mode)
        self._reader_step_ctx = ReaderStepContext(self._current_step_ctx)
        self._mapper_step_ctx = MapperStepContext(self._current_step_ctx)
        self._writer_step_ctx = WriterStepContext(self._current_step_ctx)
        
        return self._reader_step_ctx

    def get_processing_step(self) -> bool:
        """
        获取状态为 processing 的步骤
        用于异步处理场景，当 reader 未启用时
        """
        table_name = self._get_table_name()
        
        step_dict = self._step_dao.get_processing_step(self._plan_info.id, table_name)
        
        if not step_dict:
            return False

        step_info = StepInfo(
            id=step_dict["id"],
            plan_id=step_dict["plan_id"],
            code=step_dict["code"],
            period=step_dict["period"],
            freq=step_dict["freq"],
            timeline_date=step_dict["timeline_date"],
            timeline_start=step_dict["timeline_start"],
            timeline_end=step_dict["timeline_end"],
            status=step_dict["status"],
            record_read=step_dict["record_read"],
            record_write=step_dict["record_write"],
            record_fail=step_dict["record_fail"],
            csv_file_path=step_dict["csv_file_path"],
            started_at=step_dict["started_at"],
            finished_at=step_dict["finished_at"],
            error_msg=step_dict["error_msg"],
            try_count=step_dict["try_count"]
        )
        
        self._current_step_ctx = _InternalStepContext(step_info, self._db, self._step_dao, self._mode)
        self._reader_step_ctx = ReaderStepContext(self._current_step_ctx)
        self._mapper_step_ctx = MapperStepContext(self._current_step_ctx)
        self._writer_step_ctx = WriterStepContext(self._current_step_ctx)
        
        return True

    def get_mapper_step_context(self) -> Optional[MapperStepContext]:
        """获取 Mapper Step 上下文"""
        return self._mapper_step_ctx

    def get_writer_step_context(self) -> Optional[WriterStepContext]:
        """获取 Writer Step 上下文"""
        return self._writer_step_ctx

    def has_current_step(self) -> bool:
        """检查是否有当前正在处理的步骤"""
        return self._current_step_ctx is not None

    def end_step(self) -> None:
        """标记当前步骤完成"""
        self._current_step_ctx = None
        self._reader_step_ctx = None
        self._mapper_step_ctx = None
        self._writer_step_ctx = None

    def mark_current_step_error(self, error_msg: str) -> None:
        """标记当前步骤失败"""
        if self._current_step_ctx is not None:
            self._current_step_ctx.mark_error(error_msg)
        self.end_step()

    def _get_table_name(self) -> str:
        if self._plan_info.matching_strategy == 'code':
            timeline_cut = self._plan_info.timeline_cut_strategy
            if timeline_cut.endswith('m'):
                return 'jnl_code_min'
            return 'jnl_code_period'
        return 'jnl_timeline_period'

    def get_pending_count(self) -> int:
        table_name = self._get_table_name()
        return self._step_dao.count_pending(self._plan_info.id, table_name)

    def mark_plan_finished(self):
        self._plan_info.status = 'finished'
        self._plan_info.finished_at = datetime.now()
