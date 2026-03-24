"""Writer基类定义"""
from abc import ABC, abstractmethod

from ..context import ExecutionContext, WriterStepContext


class BaseWriter(ABC):
    """Writer抽象基类"""

    def __init__(self, source: str, writer_subtype: str, config: dict):
        self.source = source
        self.writer_subtype = writer_subtype
        self.config = config

    @abstractmethod
    def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
        """
        写入数据

        所有信息交互通过 context 完成，无返回值

        Args:
            exec_ctx: ExecutionContext
            writer_step_ctx: WriterStepContext，包含映射后的数据，只暴露 Writer 可用的方法
        """
        pass


class WriterFactory:
    """Writer工厂类"""

    _sources = {}

    @classmethod
    def register(cls, source: str, writer_class: type):
        cls._sources[source] = writer_class

    @classmethod
    def get(cls, writer_type: str, config: dict) -> BaseWriter:
        if '/' in writer_type:
            source, writer_subtype = writer_type.split('/', 1)
        else:
            source = writer_type
            writer_subtype = config.get("type", "")

        # 对于指数数据，使用专门的IndexWriter
        if source == "pg" and writer_subtype == "daily_index":
            from .daily.index_writer import IndexWriter
            return IndexWriter(source, writer_subtype, config)
        
        if source not in cls._sources:
            if source == "pg" or source == "postgresql":
                from .pg.pg_writer import PostgresWriter
                cls._sources["pg"] = PostgresWriter
            else:
                raise ValueError(f"Unknown writer source: {source}")

        return cls._sources[source](source, writer_subtype, config)
