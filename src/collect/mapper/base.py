"""Mapper基类"""
from abc import ABC, abstractmethod
import pandas as pd

from ..context import ExecutionContext, MapperStepContext


class BaseMapper(ABC):
    """Mapper抽象基类"""

    def __init__(self, config: dict):
        self.config = config
        self._field_mapping = config.get("field_mapping", {})
        self._type_converters = config.get("type_converters", {})

    @abstractmethod
    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        """
        映射数据

        所有信息交互通过 context 完成，无返回值

        Args:
            exec_ctx: ExecutionContext
            mapper_step_ctx: MapperStepContext，包含原始数据，只暴露 Mapper 可用的方法
        """
        pass


class MapperFactory:
    """Mapper工厂类"""

    _mappers = {}

    @classmethod
    def register(cls, mapper_type: str, mapper_class: type):
        cls._mappers[mapper_type] = mapper_class

    @classmethod
    def get(cls, mapper_type: str, config: dict = None) -> BaseMapper:
        config = config or {}

        if mapper_type not in cls._mappers:
            if "baostock" in mapper_type:
                if "index" in mapper_type:
                    from .baostock.index import BaostockIndexMapper
                    cls._mappers[mapper_type] = BaostockIndexMapper
                else:
                    from .baostock.daily import BaostockDailyMapper
                    cls._mappers[mapper_type] = BaostockDailyMapper
            elif "tushare" in mapper_type:
                from .tushare.daily import TushareDailyMapper
                cls._mappers[mapper_type] = TushareDailyMapper
            else:
                from .baostock.daily import BaostockDailyMapper
                cls._mappers[mapper_type] = BaostockDailyMapper

        return cls._mappers[mapper_type](config)
