"""
通用采集框架 (Universal Collection Framework)

这是一个通用的数据采集框架，支持多种数据类型的采集：
- 金融行情数据
- 网页爬虫数据
- 资讯新闻数据
- 媒体文件数据（图片、视频、音频）
- API 数据
- 文件数据（CSV、JSON、Excel 等）
- 数据库数据

核心设计理念：
1. 开闭原则：对扩展开放，对修改关闭
2. 依赖倒置：依赖抽象，不依赖具体实现
3. 接口隔离：定义细粒度的接口
4. 单一职责：每个组件只做一件事
5. 配置驱动：通过配置组合不同的组件
6. 插件化：支持动态加载和注册插件
"""

from .core import (
    DataSource,
    DataProcessor,
    DataSink,
    DataChunk,
    CollectContext,
    WriteResult,
    DataType,
    TaskType,
)
from .registry import (
    PluginRegistry,
    register_data_source,
    register_processor,
    register_sink,
)
from .orchestrator import (
    CollectOrchestrator,
    CollectPipeline,
)
from .adapters import (
    FinanceReaderAdapter,
    FinanceMapperAdapter,
    FinanceWriterAdapter,
    create_finance_pipeline_config,
)

__all__ = [
    # Core abstractions
    "DataSource",
    "DataProcessor",
    "DataSink",
    "DataChunk",
    "CollectContext",
    "WriteResult",
    "DataType",
    "TaskType",
    
    # Plugin registry
    "PluginRegistry",
    "register_data_source",
    "register_processor",
    "register_sink",
    
    # Orchestrator
    "CollectOrchestrator",
    "CollectPipeline",
    
    # Finance adapters
    "FinanceReaderAdapter",
    "FinanceMapperAdapter",
    "FinanceWriterAdapter",
    "create_finance_pipeline_config",
]

__version__ = "1.0.0"
