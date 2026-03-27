"""
采集编排器 - 负责整个采集流程的编排和执行

设计理念：
- 配置驱动，灵活组合不同的组件
- 支持流水线处理
- 提供监控和进度跟踪
"""

import uuid
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable

from .core import (
    DataSource,
    DataProcessor,
    DataSink,
    DataChunk,
    CollectContext,
    WriteResult,
    DataType,
    TaskType,
    CompositeProcessor,
)
from .registry import PluginRegistry


logger = logging.getLogger(__name__)


@dataclass
class CollectPipeline:
    """
    采集流水线 - 组合数据源、处理器和输出
    
    设计理念：
    - 将采集流程抽象为流水线
    - 数据源 -> 处理器链 -> 输出
    - 灵活配置和组合
    """
    name: str
    task_type: TaskType
    data_source: DataSource
    processors: List[DataProcessor]
    data_sink: DataSink
    config: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if isinstance(self.task_type, str):
            self.task_type = TaskType(self.task_type)
    
    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> 'CollectPipeline':
        """
        从配置创建流水线
        
        配置示例：
        {
            "name": "my_pipeline",
            "task_type": "finance",
            "data_source": {
                "type": "baostock",
                "config": {}
            },
            "processors": [
                {"type": "cleaner", "config": {}},
                {"type": "transformer", "config": {}}
            ],
            "data_sink": {
                "type": "postgres",
                "config": {}
            }
        }
        """
        name = config.get("name", "unnamed_pipeline")
        task_type = config.get("task_type", TaskType.CUSTOM)
        
        data_source_config = config.get("data_source", {})
        data_source_type = data_source_config.get("type")
        data_source = PluginRegistry.get_data_source(
            data_source_type, 
            data_source_config.get("config", {})
        )
        if not data_source:
            raise ValueError(f"Data source '{data_source_type}' not found")
        
        processors = []
        for proc_config in config.get("processors", []):
            proc_type = proc_config.get("type")
            processor = PluginRegistry.get_processor(
                proc_type,
                proc_config.get("config", {})
            )
            if processor:
                processors.append(processor)
            else:
                logger.warning(f"Processor '{proc_type}' not found, skipping")
        
        data_sink_config = config.get("data_sink", {})
        data_sink_type = data_sink_config.get("type")
        data_sink = PluginRegistry.get_sink(
            data_sink_type,
            data_sink_config.get("config", {})
        )
        if not data_sink:
            raise ValueError(f"Data sink '{data_sink_type}' not found")
        
        return cls(
            name=name,
            task_type=task_type,
            data_source=data_source,
            processors=processors,
            data_sink=data_sink,
            config=config
        )
    
    def add_processor(self, processor: DataProcessor) -> 'CollectPipeline':
        """添加处理器"""
        self.processors.append(processor)
        return self
    
    def clear_processors(self) -> 'CollectPipeline':
        """清空处理器"""
        self.processors.clear()
        return self


@dataclass
class CollectResult:
    """采集结果"""
    success: bool
    task_id: str
    task_name: str
    chunks_processed: int = 0
    records_written: int = 0
    records_failed: int = 0
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def duration(self) -> Optional[float]:
        """获取执行时长（秒）"""
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None


class CollectOrchestrator:
    """
    采集编排器
    
    设计理念：
    - 负责整个采集流程的编排
    - 提供进度跟踪和监控
    - 支持错误处理和重试
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self._hooks: Dict[str, List[Callable]] = {
            "on_start": [],
            "on_chunk": [],
            "on_error": [],
            "on_finish": [],
        }
    
    def register_hook(self, event: str, hook: Callable) -> 'CollectOrchestrator':
        """
        注册钩子函数
        
        支持的事件：
        - on_start: 任务开始时
        - on_chunk: 处理每个数据块后
        - on_error: 发生错误时
        - on_finish: 任务完成时
        """
        if event in self._hooks:
            self._hooks[event].append(hook)
        return self
    
    def _trigger_hook(self, event: str, *args, **kwargs) -> None:
        """触发钩子函数"""
        for hook in self._hooks.get(event, []):
            try:
                hook(*args, **kwargs)
            except Exception as e:
                logger.error(f"Hook execution failed: {e}", exc_info=True)
    
    def execute(
        self, 
        pipeline: CollectPipeline,
        context: CollectContext = None
    ) -> CollectResult:
        """
        执行采集流水线
        
        Args:
            pipeline: 采集流水线
            context: 采集上下文（可选，自动创建）
            
        Returns:
            CollectResult: 采集结果
        """
        task_id = str(uuid.uuid4())
        started_at = datetime.now()
        
        if context is None:
            context = CollectContext(
                task_id=task_id,
                task_name=pipeline.name,
                task_type=pipeline.task_type,
                config=pipeline.config
            )
        
        context.mark_running()
        self._trigger_hook("on_start", context)
        
        logger.info(f"Starting collect task: {pipeline.name} (id: {task_id})")
        
        chunks_processed = 0
        records_written = 0
        records_failed = 0
        error_message = None
        
        try:
            with pipeline.data_source, pipeline.data_sink:
                pipeline.data_source.initialize(context)
                pipeline.data_sink.initialize(context)
                
                composite_processor = CompositeProcessor(pipeline.processors)
                
                for chunk in pipeline.data_source.fetch_all(context):
                    try:
                        processed_chunk = composite_processor.process(chunk, context)
                        
                        if not processed_chunk.is_empty():
                            write_result = pipeline.data_sink.write(processed_chunk, context)
                            
                            if write_result.success:
                                records_written += write_result.records_written
                            else:
                                records_failed += write_result.records_failed or 1
                                logger.warning(f"Write failed: {write_result.error_message}")
                        
                        chunks_processed += 1
                        
                        context.update_progress(chunks_processed / (chunks_processed + 1))
                        self._trigger_hook("on_chunk", context, processed_chunk, chunks_processed)
                        
                    except Exception as e:
                        records_failed += 1
                        logger.error(f"Chunk processing failed: {e}", exc_info=True)
                        self._trigger_hook("on_error", context, e)
                        
                        if self.config.get("fail_fast", False):
                            raise
                
                pipeline.data_sink.flush()
                
            context.mark_finished()
            success = True
            
        except Exception as e:
            error_message = str(e)
            context.mark_error(error_message)
            success = False
            logger.error(f"Collect task failed: {e}", exc_info=True)
            self._trigger_hook("on_error", context, e)
        
        finished_at = datetime.now()
        
        result = CollectResult(
            success=success,
            task_id=task_id,
            task_name=pipeline.name,
            chunks_processed=chunks_processed,
            records_written=records_written,
            records_failed=records_failed,
            started_at=started_at,
            finished_at=finished_at,
            error_message=error_message,
            metadata={
                "task_type": pipeline.task_type.value,
                "duration": (finished_at - started_at).total_seconds()
            }
        )
        
        self._trigger_hook("on_finish", context, result)
        
        logger.info(
            f"Collect task finished: {pipeline.name} | "
            f"success={success} | "
            f"chunks={chunks_processed} | "
            f"written={records_written} | "
            f"failed={records_failed} | "
            f"duration={result.duration:.2f}s"
        )
        
        return result
    
    def execute_async(
        self, 
        pipeline: CollectPipeline,
        callback: Callable[[CollectResult], None] = None
    ) -> str:
        """
        异步执行采集流水线
        
        Args:
            pipeline: 采集流水线
            callback: 完成回调
            
        Returns:
            str: 任务 ID
        """
        import threading
        
        task_id = str(uuid.uuid4())
        
        def _execute():
            result = self.execute(pipeline)
            if callback:
                try:
                    callback(result)
                except Exception as e:
                    logger.error(f"Callback execution failed: {e}", exc_info=True)
        
        thread = threading.Thread(target=_execute, daemon=True)
        thread.start()
        
        logger.info(f"Async collect task started: {pipeline.name} (id: {task_id})")
        return task_id
