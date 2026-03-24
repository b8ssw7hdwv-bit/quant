"""Reader基类"""
import os
import pandas as pd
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

    def _read_from_mock(self, params: dict, plan_info, date_key: str = 'date') -> pd.DataFrame:
        """
        从配置的 mock 目录读取文件
        
        Args:
            params: 请求参数
            plan_info: 计划信息
            date_key: 日期参数的键名，默认为 'date'（Baostock 使用 'date'，Tushare 使用 'trade_date'）
            
        Returns:
            pd.DataFrame: 读取的数据
        """
        mock_dir = self.mock_data_dir
        
        if not os.path.exists(mock_dir):
            raise FileNotFoundError(f"Mock directory not found: {mock_dir}")
        
        if os.path.isfile(mock_dir):
            return pd.read_csv(mock_dir)
        
        # 构建预期的文件名：$business_type_$matching_$timeline_cut.csv
        business_type = plan_info.business_type
        matching = plan_info.matching_strategy
        timeline_cut = plan_info.timeline_cut_strategy
        
        # 对于 timeline 策略，添加日期
        if matching == 'timeline' and date_key in params:
            date_str = params[date_key].replace('-', '') if isinstance(params[date_key], str) else str(params[date_key])
            expected_filename = f"{business_type}_{matching}_{timeline_cut}_{date_str}.csv"
        # 对于 code 策略，添加代码
        elif matching == 'code' and 'code' in params:
            code = params['code']
            expected_filename = f"{business_type}_{matching}_{timeline_cut}_{code}.csv"
        else:
            expected_filename = f"{business_type}_{matching}_{timeline_cut}.csv"
        
        expected_file_path = os.path.join(mock_dir, expected_filename)
        
        # 检查预期文件是否存在
        if os.path.exists(expected_file_path):
            return pd.read_csv(expected_file_path)
        
        # 如果预期文件不存在，尝试读取目录中的第一个 CSV 文件
        csv_files = [f for f in os.listdir(mock_dir) if f.endswith('.csv')]
        if csv_files:
            file_path = os.path.join(mock_dir, csv_files[0])
            return pd.read_csv(file_path)
        
        return pd.DataFrame()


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
