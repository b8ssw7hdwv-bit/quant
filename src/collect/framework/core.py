"""
核心抽象层 - 定义框架的核心接口和数据模型

主要包含：
- DataType: 数据类型枚举
- TaskType: 任务类型枚举
- DataChunk: 统一的数据块表示
- CollectContext: 采集上下文
- DataSource: 数据源抽象接口
- DataProcessor: 数据处理器抽象接口
- DataSink: 数据输出抽象接口
- WriteResult: 写入结果
"""

import uuid
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional, List, Iterator


logger = logging.getLogger(__name__)


class DataType(str, Enum):
    """数据类型枚举"""
    STRUCTURED = "structured"  # 结构化数据（如 DataFrame、表格数据）
    UNSTRUCTURED = "unstructured"  # 非结构化数据（如 JSON、字典）
    BINARY = "binary"  # 二进制数据（如图片、视频、文件）
    TEXT = "text"  # 纯文本数据
    STREAM = "stream"  # 流式数据


class TaskType(str, Enum):
    """任务类型枚举"""
    FINANCE = "finance"  # 金融数据
    WEBPAGE = "webpage"  # 网页数据
    NEWS = "news"  # 资讯新闻
    MEDIA = "media"  # 媒体文件
    API = "api"  # API 数据
    FILE = "file"  # 文件数据
    DATABASE = "database"  # 数据库数据
    CUSTOM = "custom"  # 自定义类型


@dataclass
class DataChunk:
    """
    数据块 - 统一的数据表示
    
    设计理念：
    - 支持多种数据类型（结构化、非结构化、二进制、文本）
    - 包含元数据，便于传递额外信息
    - 唯一的 chunk_id，便于追踪
    """
    data_type: DataType
    content: Any  # 实际内容：DataFrame, dict, bytes, str, 等
    metadata: Dict[str, Any] = field(default_factory=dict)
    chunk_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if isinstance(self.data_type, str):
            self.data_type = DataType(self.data_type)
    
    def get_size(self) -> int:
        """获取数据块大小（估算）"""
        if self.data_type == DataType.STRUCTURED:
            if hasattr(self.content, 'shape'):
                return self.content.shape[0] * self.content.shape[1]
            return len(self.content) if hasattr(self.content, '__len__') else 0
        elif self.data_type == DataType.BINARY:
            return len(self.content) if hasattr(self.content, '__len__') else 0
        elif self.data_type in (DataType.TEXT, DataType.UNSTRUCTURED):
            return len(str(self.content))
        return 0
    
    def is_empty(self) -> bool:
        """判断数据块是否为空"""
        if self.content is None:
            return True
        if hasattr(self.content, 'empty'):
            return self.content.empty
        if hasattr(self.content, '__len__'):
            return len(self.content) == 0
        return False


@dataclass
class CollectContext:
    """
    采集上下文
    
    设计理念：
    - 任务级别的上下文信息
    - 包含配置、元数据、进度、状态等
    - 在整个采集流程中传递
    """
    task_id: str
    task_name: str
    task_type: TaskType
    config: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)
    progress: float = 0.0
    status: str = "pending"
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    def __post_init__(self):
        if isinstance(self.task_type, str):
            self.task_type = TaskType(self.task_type)
        if not self.started_at:
            self.started_at = datetime.now()
    
    def update_progress(self, progress: float):
        """更新进度"""
        self.progress = max(0.0, min(1.0, progress))
    
    def mark_running(self):
        """标记为运行中"""
        self.status = "running"
        self.started_at = datetime.now()
    
    def mark_finished(self):
        """标记为完成"""
        self.status = "finished"
        self.finished_at = datetime.now()
        self.progress = 1.0
    
    def mark_error(self, error_message: str):
        """标记为错误"""
        self.status = "error"
        self.error_message = error_message
        self.finished_at = datetime.now()


@dataclass
class WriteResult:
    """写入结果"""
    success: bool
    records_written: int = 0
    records_failed: int = 0
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    
    @classmethod
    def success(cls, records_written: int = 0, metadata: Dict[str, Any] = None) -> 'WriteResult':
        """创建成功结果"""
        return cls(
            success=True,
            records_written=records_written,
            metadata=metadata or {},
            started_at=datetime.now(),
            finished_at=datetime.now()
        )
    
    @classmethod
    def failure(cls, error_message: str, records_failed: int = 0) -> 'WriteResult':
        """创建失败结果"""
        return cls(
            success=False,
            records_failed=records_failed,
            error_message=error_message,
            started_at=datetime.now(),
            finished_at=datetime.now()
        )


class DataSource(ABC):
    """
    数据源抽象基类
    
    设计理念：
    - 负责从各种来源获取数据
    - 支持迭代获取，便于处理大数据
    - 提供重置功能，便于重试
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._initialized = False
    
    def initialize(self, context: CollectContext) -> None:
        """初始化数据源（可选重写）"""
        if not self._initialized:
            logger.info(f"Initializing data source: {self.__class__.__name__}")
            self._initialize_internal(context)
            self._initialized = True
    
    def _initialize_internal(self, context: CollectContext) -> None:
        """内部初始化逻辑（子类重写）"""
        pass
    
    @abstractmethod
    def fetch(self, context: CollectContext) -> Optional[DataChunk]:
        """
        获取数据
        
        Args:
            context: 采集上下文
            
        Returns:
            DataChunk: 数据块，没有更多数据时返回 None
        """
        pass
    
    def fetch_all(self, context: CollectContext) -> Iterator[DataChunk]:
        """
        获取所有数据（迭代器）
        
        Args:
            context: 采集上下文
            
        Yields:
            DataChunk: 数据块
        """
        while self.has_more():
            chunk = self.fetch(context)
            if chunk and not chunk.is_empty():
                yield chunk
            elif chunk is None:
                break
    
    @abstractmethod
    def has_more(self) -> bool:
        """
        是否还有更多数据
        
        Returns:
            bool: True 表示还有数据，False 表示已获取完
        """
        pass
    
    @abstractmethod
    def reset(self) -> None:
        """
        重置数据源
        
        用于重试场景，重置到初始状态
        """
        pass
    
    def close(self) -> None:
        """
        关闭数据源（可选重写）
        
        清理资源，如关闭连接、文件等
        """
        pass
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False


class DataProcessor(ABC):
    """
    数据处理器抽象基类
    
    设计理念：
    - 负责数据的转换、清洗、验证等
    - 支持链式处理
    - 可以组合多个处理器
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    @abstractmethod
    def process(self, chunk: DataChunk, context: CollectContext) -> DataChunk:
        """
        处理数据
        
        Args:
            chunk: 输入数据块
            context: 采集上下文
            
        Returns:
            DataChunk: 处理后的数据块
        """
        pass
    
    def can_process(self, chunk: DataChunk, context: CollectContext) -> bool:
        """
        判断是否能处理该数据块（可选重写）
        
        Args:
            chunk: 数据块
            context: 采集上下文
            
        Returns:
            bool: True 表示可以处理
        """
        return True
    
    def __call__(self, chunk: DataChunk, context: CollectContext) -> DataChunk:
        """使处理器可调用"""
        return self.process(chunk, context)


class CompositeProcessor(DataProcessor):
    """
    组合处理器 - 链式处理多个处理器
    
    设计理念：
    - 将多个处理器组合成一个
    - 按顺序执行
    """
    
    def __init__(self, processors: List[DataProcessor], config: Dict[str, Any] = None):
        super().__init__(config or {})
        self.processors = processors
    
    def process(self, chunk: DataChunk, context: CollectContext) -> DataChunk:
        current_chunk = chunk
        for processor in self.processors:
            if processor.can_process(current_chunk, context):
                current_chunk = processor.process(current_chunk, context)
        return current_chunk
    
    def add_processor(self, processor: DataProcessor) -> 'CompositeProcessor':
        """添加处理器"""
        self.processors.append(processor)
        return self


class DataSink(ABC):
    """
    数据输出抽象基类
    
    设计理念：
    - 负责将数据写入目标存储
    - 支持批量写入
    - 提供刷新机制
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._initialized = False
    
    def initialize(self, context: CollectContext) -> None:
        """初始化输出（可选重写）"""
        if not self._initialized:
            logger.info(f"Initializing data sink: {self.__class__.__name__}")
            self._initialize_internal(context)
            self._initialized = True
    
    def _initialize_internal(self, context: CollectContext) -> None:
        """内部初始化逻辑（子类重写）"""
        pass
    
    @abstractmethod
    def write(self, chunk: DataChunk, context: CollectContext) -> WriteResult:
        """
        写入数据
        
        Args:
            chunk: 数据块
            context: 采集上下文
            
        Returns:
            WriteResult: 写入结果
        """
        pass
    
    def write_batch(self, chunks: List[DataChunk], context: CollectContext) -> WriteResult:
        """
        批量写入（可选重写，默认逐个写入）
        
        Args:
            chunks: 数据块列表
            context: 采集上下文
            
        Returns:
            WriteResult: 写入结果
        """
        total_written = 0
        total_failed = 0
        started_at = datetime.now()
        
        for chunk in chunks:
            result = self.write(chunk, context)
            if result.success:
                total_written += result.records_written
            else:
                total_failed += result.records_failed or 1
        
        if total_failed > 0:
            return WriteResult(
                success=False,
                records_written=total_written,
                records_failed=total_failed,
                error_message=f"Failed to write {total_failed} chunks",
                started_at=started_at,
                finished_at=datetime.now()
            )
        
        return WriteResult(
            success=True,
            records_written=total_written,
            started_at=started_at,
            finished_at=datetime.now()
        )
    
    @abstractmethod
    def flush(self) -> None:
        """
        刷新缓冲区
        
        确保所有数据都写入目标存储
        """
        pass
    
    def close(self) -> None:
        """
        关闭输出（可选重写）
        
        清理资源，如关闭连接、文件等
        """
        self.flush()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
