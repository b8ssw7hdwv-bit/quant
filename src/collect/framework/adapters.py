"""
金融数据采集适配器 - 将现有的金融数据采集适配到通用框架

设计理念：
- 适配器模式，将旧接口适配到新框架
- 保持现有功能完全兼容
- 渐进式迁移
"""

import logging
from typing import Dict, Any, Optional
import pandas as pd

from .core import (
    DataSource,
    DataProcessor,
    DataSink,
    DataChunk,
    CollectContext,
    WriteResult,
    DataType,
)
from .registry import (
    register_data_source,
    register_processor,
    register_sink,
)


logger = logging.getLogger(__name__)


# ============================================================================
# 导入旧的金融数据采集模块
# ============================================================================

try:
    from ..reader.base import BaseReader
    from ..mapper.base import BaseMapper
    from ..writer.base import BaseWriter
    from ..context import ExecutionContext as OldExecutionContext
    from ..context import StepInfo, PlanInfo
    HAS_LEGACY = True
except ImportError:
    HAS_LEGACY = False
    logger.warning("Legacy finance collect modules not found")


# ============================================================================
# 1. Reader 适配器
# ============================================================================

@register_data_source("finance_reader", metadata={"version": "1.0", "category": "finance"})
class FinanceReaderAdapter(DataSource):
    """
    金融数据 Reader 适配器
    
    将旧的 BaseReader 适配到新的 DataSource 接口
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        if not HAS_LEGACY:
            raise RuntimeError("Legacy finance modules not available")
        
        source = config.get("source")
        reader_type = config.get("reader_type", "")
        
        from ..reader import ReaderFactory
        self.legacy_reader = ReaderFactory.get(source, reader_type, config)
        
        self._has_more = True
        self._legacy_exec_ctx = None
        self._current_step = None
    
    def _initialize_internal(self, context: CollectContext) -> None:
        logger.info("Initializing finance reader adapter")
        self._has_more = True
    
    def fetch(self, context: CollectContext) -> Optional[DataChunk]:
        if not self._has_more:
            return None
        
        try:
            if self._legacy_exec_ctx is None:
                self._setup_legacy_context(context)
            
            if self._current_step is None:
                reader_step_ctx = self._legacy_exec_ctx.begin_step()
                if reader_step_ctx is None:
                    self._has_more = False
                    return None
                self._current_step = reader_step_ctx.get_step_info()
            
            self.legacy_reader.read(self._legacy_exec_ctx)
            
            step_info = self._current_step
            reader_step_ctx = self._legacy_exec_ctx.get_reader_step_context()
            df = reader_step_ctx.get_data_frame()
            
            metadata = {
                "source": "finance",
                "code": step_info.code,
                "period": step_info.period,
                "freq": step_info.freq,
                "timeline_date": str(step_info.timeline_date) if step_info.timeline_date else None,
                "timeline_start": str(step_info.timeline_start) if step_info.timeline_start else None,
                "timeline_end": str(step_info.timeline_end) if step_info.timeline_end else None,
            }
            
            chunk = DataChunk(
                data_type=DataType.STRUCTURED,
                content=df,
                metadata=metadata
            )
            
            self._current_step = None
            return chunk
            
        except StopIteration:
            self._has_more = False
            return None
        except Exception as e:
            logger.error(f"Failed to fetch finance data: {e}", exc_info=True)
            self._has_more = False
            return None
    
    def _setup_legacy_context(self, context: CollectContext):
        from ..database import Database, PlanDao, StepDao
        
        db_config = self.config.get("database", {})
        db = Database(db_config)
        
        plan_dao = PlanDao(db)
        
        plan_info = plan_dao.get_by_name(context.task_name)
        if not plan_info:
            plan_dict = plan_dao.create(
                name=context.task_name,
                source=self.config.get("source", "unknown"),
                business_type=self.config.get("business_type", "行情"),
                matching_strategy=self.config.get("matching_strategy", "code"),
                code_pattern=self.config.get("code_pattern", "*"),
                trade_date_pattern=self.config.get("trade_date_pattern", "today"),
                timeline_cut_strategy=self.config.get("timeline_cut_strategy", "day"),
            )
            plan_info = PlanInfo(**plan_dict)
        
        work_dir = self.config.get("work_dir", "work")
        step_dao = StepDao(db)
        
        self._legacy_exec_ctx = OldExecutionContext(
            plan_info,
            db,
            step_dao,
            mode=self.config.get("mode", "sync"),
            work_dir=work_dir,
            max_retries=self.config.get("max_retries", 3),
        )
    
    def has_more(self) -> bool:
        return self._has_more
    
    def reset(self) -> None:
        self._has_more = True
        self._legacy_exec_ctx = None
        self._current_step = None
    
    def close(self) -> None:
        if hasattr(self.legacy_reader, 'close'):
            self.legacy_reader.close()


# ============================================================================
# 2. Mapper 适配器
# ============================================================================

@register_processor("finance_mapper", metadata={"version": "1.0", "category": "finance"})
class FinanceMapperAdapter(DataProcessor):
    """
    金融数据 Mapper 适配器
    
    将旧的 BaseMapper 适配到新的 DataProcessor 接口
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        if not HAS_LEGACY:
            raise RuntimeError("Legacy finance modules not available")
        
        mapper_type = config.get("mapper_type", "")
        
        from ..mapper import MapperFactory
        self.legacy_mapper = MapperFactory.get(mapper_type, config)
    
    def process(self, chunk: DataChunk, context: CollectContext) -> DataChunk:
        if chunk.is_empty():
            return chunk
        
        if chunk.data_type != DataType.STRUCTURED:
            logger.warning("Finance mapper only supports structured data")
            return chunk
        
        df = chunk.content
        
        if not isinstance(df, pd.DataFrame):
            logger.warning("Finance mapper expects DataFrame")
            return chunk
        
        try:
            class DummyContext:
                def __init__(self, df):
                    self._data_frame = df
                    self._mapped_data_frame = None
                
                def get_data_frame(self):
                    return self._data_frame
                
                def set_mapped_data_frame(self, df):
                    self._mapped_data_frame = df
                
                def get_mapped_data_frame(self):
                    return self._mapped_data_frame
                
                def ready(self, df):
                    self.set_mapped_data_frame(df)
            
            dummy_ctx = DummyContext(df)
            
            class DummyExecContext:
                pass
            
            self.legacy_mapper.map(DummyExecContext(), dummy_ctx)
            
            mapped_df = dummy_ctx.get_mapped_data_frame()
            
            return DataChunk(
                data_type=DataType.STRUCTURED,
                content=mapped_df,
                metadata=chunk.metadata.copy()
            )
            
        except Exception as e:
            logger.error(f"Failed to map finance data: {e}", exc_info=True)
            return chunk


# ============================================================================
# 3. Writer 适配器
# ============================================================================

@register_sink("finance_writer", metadata={"version": "1.0", "category": "finance"})
class FinanceWriterAdapter(DataSink):
    """
    金融数据 Writer 适配器
    
    将旧的 BaseWriter 适配到新的 DataSink 接口
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        if not HAS_LEGACY:
            raise RuntimeError("Legacy finance modules not available")
        
        writer_type = config.get("writer_type", "pg")
        
        from ..writer import WriterFactory
        self.legacy_writer = WriterFactory.get(writer_type, config)
        
        self._total_written = 0
    
    def write(self, chunk: DataChunk, context: CollectContext) -> WriteResult:
        if chunk.is_empty():
            return WriteResult.success(0)
        
        if chunk.data_type != DataType.STRUCTURED:
            logger.warning("Finance writer only supports structured data")
            return WriteResult.success(0)
        
        df = chunk.content
        
        if not isinstance(df, pd.DataFrame):
            logger.warning("Finance writer expects DataFrame")
            return WriteResult.success(0)
        
        try:
            class DummyContext:
                def __init__(self, df):
                    self._mapped_data_frame = df
                
                def get_mapped_data_frame(self):
                    return self._mapped_data_frame
                
                def ready(self, count):
                    pass
            
            dummy_ctx = DummyContext(df)
            
            class DummyExecContext:
                pass
            
            self.legacy_writer.write(DummyExecContext(), dummy_ctx)
            
            record_count = len(df)
            self._total_written += record_count
            
            return WriteResult.success(record_count)
            
        except Exception as e:
            logger.error(f"Failed to write finance data: {e}", exc_info=True)
            return WriteResult.failure(str(e))
    
    def flush(self) -> None:
        if hasattr(self.legacy_writer, 'flush'):
            self.legacy_writer.flush()
    
    def close(self) -> None:
        if hasattr(self.legacy_writer, 'close'):
            self.legacy_writer.close()
        logger.info(f"Total records written: {self._total_written}")


# ============================================================================
# 4. 便捷函数
# ============================================================================

def create_finance_pipeline_config(
    name: str,
    source: str,
    reader_type: str = "",
    mapper_type: str = "",
    writer_type: str = "pg",
    business_type: str = "行情",
    matching_strategy: str = "code",
    code_pattern: str = "*",
    timeline_cut_strategy: str = "day",
    database_config: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    创建金融数据采集流水线配置
    
    Args:
        name: 任务名称
        source: 数据源（baostock、tushare 等）
        reader_type: Reader 类型
        mapper_type: Mapper 类型
        writer_type: Writer 类型
        business_type: 业务类型
        matching_strategy: 匹配策略
        code_pattern: 代码模式
        timeline_cut_strategy: 时间切片策略
        database_config: 数据库配置
    
    Returns:
        流水线配置字典
    """
    reader_config = {
        "source": source,
        "reader_type": reader_type,
        "business_type": business_type,
        "matching_strategy": matching_strategy,
        "code_pattern": code_pattern,
        "timeline_cut_strategy": timeline_cut_strategy,
        "database": database_config or {},
    }
    
    mapper_config = {
        "mapper_type": mapper_type,
    }
    
    writer_config = {
        "writer_type": writer_type,
        **(database_config or {}),
    }
    
    return {
        "name": name,
        "task_type": "finance",
        "data_source": {
            "type": "finance_reader",
            "config": reader_config,
        },
        "processors": [
            {
                "type": "finance_mapper",
                "config": mapper_config,
            }
        ],
        "data_sink": {
            "type": "finance_writer",
            "config": writer_config,
        },
    }
