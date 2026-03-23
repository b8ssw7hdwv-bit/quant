"""Reader基类"""
from abc import ABC, abstractmethod

from ..context import ExecutionContext


class BaseReader(ABC):
    """Reader抽象基类"""

    def __init__(self, source: str, reader_type: str, config: dict):
        self.source = source
        self.reader_type = reader_type
        self.config = config
        self.mock_mode = config.get("mock_mode", False)
        self.mock_data_dir = config.get("mock_data_dir", "data/input/daily")

    @abstractmethod
    def read(self, exec_ctx: ExecutionContext) -> None:
        """
        读取数据 - 由 Collector 调用

        内部逻辑：
        1. 调用 exec_ctx.begin_step() 获取下一个待处理步骤
        2. 根据步骤信息构造请求参数
        3. 调用远程数据源获取数据
        4. 通过 ReaderStepContext 设置数据

        所有信息交互通过 context 完成，无返回值

        Args:
            exec_ctx: ExecutionContext
        """
        pass


class ReaderFactory:
    """Reader工厂类"""

    _readers = {}

    @classmethod
    def register(cls, source: str, reader_class: type):
        cls._readers[source] = reader_class

    @classmethod
    def get(cls, source: str, reader_type: str, config: dict) -> 'BaseReader':
        if source not in cls._readers:
            if source == "baostock":
                from .baostock.reader import BaostockReader
                cls._readers[source] = BaostockReader
            elif source == "tushare":
                from .tushare.reader import TushareReader
                cls._readers[source] = TushareReader
            else:
                raise ValueError(f"Unknown reader source: {source}")

        return cls._readers[source](source, reader_type, config)
