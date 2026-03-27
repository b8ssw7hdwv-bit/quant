"""
插件注册表 - 管理所有插件的注册和获取

设计理念：
- 装饰器模式自动注册
- 集中管理所有插件
- 支持动态加载
"""

import logging
from typing import Dict, Type, Optional, Callable, Any
from functools import wraps

from .core import DataSource, DataProcessor, DataSink


logger = logging.getLogger(__name__)


class PluginRegistry:
    """
    插件注册表
    
    集中管理所有插件的注册和获取
    """
    
    _data_sources: Dict[str, Type[DataSource]] = {}
    _processors: Dict[str, Type[DataProcessor]] = {}
    _sinks: Dict[str, Type[DataSink]] = {}
    
    _data_source_metadata: Dict[str, Dict[str, Any]] = {}
    _processor_metadata: Dict[str, Dict[str, Any]] = {}
    _sink_metadata: Dict[str, Dict[str, Any]] = {}
    
    @classmethod
    def register_data_source(
        cls, 
        name: str, 
        data_source_class: Type[DataSource],
        metadata: Dict[str, Any] = None
    ) -> None:
        """
        注册数据源插件
        
        Args:
            name: 插件名称
            data_source_class: 数据源类
            metadata: 元数据（描述、版本、作者等）
        """
        if name in cls._data_sources:
            logger.warning(f"Data source '{name}' already registered, overwriting")
        
        cls._data_sources[name] = data_source_class
        cls._data_source_metadata[name] = metadata or {}
        logger.info(f"Registered data source: {name} -> {data_source_class.__name__}")
    
    @classmethod
    def register_processor(
        cls, 
        name: str, 
        processor_class: Type[DataProcessor],
        metadata: Dict[str, Any] = None
    ) -> None:
        """
        注册处理器插件
        
        Args:
            name: 插件名称
            processor_class: 处理器类
            metadata: 元数据
        """
        if name in cls._processors:
            logger.warning(f"Processor '{name}' already registered, overwriting")
        
        cls._processors[name] = processor_class
        cls._processor_metadata[name] = metadata or {}
        logger.info(f"Registered processor: {name} -> {processor_class.__name__}")
    
    @classmethod
    def register_sink(
        cls, 
        name: str, 
        sink_class: Type[DataSink],
        metadata: Dict[str, Any] = None
    ) -> None:
        """
        注册输出插件
        
        Args:
            name: 插件名称
            sink_class: 输出类
            metadata: 元数据
        """
        if name in cls._sinks:
            logger.warning(f"Sink '{name}' already registered, overwriting")
        
        cls._sinks[name] = sink_class
        cls._sink_metadata[name] = metadata or {}
        logger.info(f"Registered sink: {name} -> {sink_class.__name__}")
    
    @classmethod
    def get_data_source(cls, name: str, config: Dict[str, Any] = None) -> Optional[DataSource]:
        """
        获取数据源实例
        
        Args:
            name: 插件名称
            config: 配置
            
        Returns:
            DataSource 实例，如果不存在返回 None
        """
        data_source_class = cls._data_sources.get(name)
        if data_source_class:
            return data_source_class(config or {})
        logger.warning(f"Data source '{name}' not found")
        return None
    
    @classmethod
    def get_processor(cls, name: str, config: Dict[str, Any] = None) -> Optional[DataProcessor]:
        """
        获取处理器实例
        
        Args:
            name: 插件名称
            config: 配置
            
        Returns:
            DataProcessor 实例，如果不存在返回 None
        """
        processor_class = cls._processors.get(name)
        if processor_class:
            return processor_class(config or {})
        logger.warning(f"Processor '{name}' not found")
        return None
    
    @classmethod
    def get_sink(cls, name: str, config: Dict[str, Any] = None) -> Optional[DataSink]:
        """
        获取输出实例
        
        Args:
            name: 插件名称
            config: 配置
            
        Returns:
            DataSink 实例，如果不存在返回 None
        """
        sink_class = cls._sinks.get(name)
        if sink_class:
            return sink_class(config or {})
        logger.warning(f"Sink '{name}' not found")
        return None
    
    @classmethod
    def list_data_sources(cls) -> Dict[str, Dict[str, Any]]:
        """列出所有注册的数据源"""
        return {
            name: {
                "class": cls._data_sources[name].__name__,
                "metadata": cls._data_source_metadata.get(name, {})
            }
            for name in cls._data_sources
        }
    
    @classmethod
    def list_processors(cls) -> Dict[str, Dict[str, Any]]:
        """列出所有注册的处理器"""
        return {
            name: {
                "class": cls._processors[name].__name__,
                "metadata": cls._processor_metadata.get(name, {})
            }
            for name in cls._processors
        }
    
    @classmethod
    def list_sinks(cls) -> Dict[str, Dict[str, Any]]:
        """列出所有注册的输出"""
        return {
            name: {
                "class": cls._sinks[name].__name__,
                "metadata": cls._sink_metadata.get(name, {})
            }
            for name in cls._sinks
        }
    
    @classmethod
    def has_data_source(cls, name: str) -> bool:
        """检查数据源是否存在"""
        return name in cls._data_sources
    
    @classmethod
    def has_processor(cls, name: str) -> bool:
        """检查处理器是否存在"""
        return name in cls._processors
    
    @classmethod
    def has_sink(cls, name: str) -> bool:
        """检查输出是否存在"""
        return name in cls._sinks
    
    @classmethod
    def clear(cls) -> None:
        """清空所有注册（主要用于测试）"""
        cls._data_sources.clear()
        cls._processors.clear()
        cls._sinks.clear()
        cls._data_source_metadata.clear()
        cls._processor_metadata.clear()
        cls._sink_metadata.clear()
        logger.info("Plugin registry cleared")


def register_data_source(name: str, metadata: Dict[str, Any] = None):
    """
    数据源注册装饰器
    
    使用示例：
    ```python
    @register_data_source("my_source", metadata={"version": "1.0"})
    class MyDataSource(DataSource):
        pass
    ```
    """
    def decorator(cls: Type[DataSource]):
        PluginRegistry.register_data_source(name, cls, metadata)
        return cls
    return decorator


def register_processor(name: str, metadata: Dict[str, Any] = None):
    """
    处理器注册装饰器
    
    使用示例：
    ```python
    @register_processor("my_processor", metadata={"version": "1.0"})
    class MyProcessor(DataProcessor):
        pass
    ```
    """
    def decorator(cls: Type[DataProcessor]):
        PluginRegistry.register_processor(name, cls, metadata)
        return cls
    return decorator


def register_sink(name: str, metadata: Dict[str, Any] = None):
    """
    输出注册装饰器
    
    使用示例：
    ```python
    @register_sink("my_sink", metadata={"version": "1.0"})
    class MySink(DataSink):
        pass
    ```
    """
    def decorator(cls: Type[DataSink]):
        PluginRegistry.register_sink(name, cls, metadata)
        return cls
    return decorator
