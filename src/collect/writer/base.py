"""Writer基类定义"""
from abc import ABC, abstractmethod

import pandas as pd

from ..context import ExecutionContext, WriterStepContext


class WriteMode:
    INSERT = "insert"
    UPSERT = "upsert"
    REPLACE = "replace"


class BaseWriter(ABC):
    """Writer抽象基类"""

    def __init__(self, source: str, writer_subtype: str, config: dict):
        self.source = source
        self.writer_subtype = writer_subtype
        self.config = config
        self.batch_size = config.get("batch_size", 5000)

    @abstractmethod
    def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
        pass

    @staticmethod
    def chunk_dataframe(df: pd.DataFrame, batch_size: int):
        if batch_size <= 0 or len(df) <= batch_size:
            yield df
            return
        for start in range(0, len(df), batch_size):
            yield df.iloc[start : start + batch_size]


class WriterFactory:
    """Writer工厂类"""

    _sources = {}

    @classmethod
    def register(cls, source: str, writer_class: type):
        cls._sources[source] = writer_class

    @classmethod
    def get(cls, writer_type: str, config: dict) -> BaseWriter:
        if "/" in writer_type:
            source, writer_subtype = writer_type.split("/", 1)
        else:
            source = writer_type
            writer_subtype = config.get("type", "")

        if source == "pg" and writer_subtype == "daily_index":
            from .daily.index_writer import IndexWriter

            return IndexWriter(source, writer_subtype, config)

        if source not in cls._sources:
            if source in {"pg", "postgresql"}:
                from .pg.pg_writer import PostgresWriter

                cls._sources["pg"] = PostgresWriter
            else:
                raise ValueError(f"Unknown writer source: {source}")

        return cls._sources[source](source, writer_subtype, config)
