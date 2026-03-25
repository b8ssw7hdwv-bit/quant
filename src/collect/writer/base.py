"""
Writer 基类 - 模板方法模式

设计原则：
1. 模板方法定义流程框架（write 方法）
2. 抽象方法由子类实现核心写入逻辑（_write_internal）
3. 通用逻辑（数据准备/批量分块/临时文件）在父类实现
4. 子类只关注数据源特定的写入逻辑

使用示例：
```python
class PostgresWriter(BaseWriter):
    def _write_internal(self, df, table_name):
        # 只负责实际写入数据库
        with self._db.get_cursor() as cursor:
            cursor.copy_expert(f"COPY {table_name} FROM STDIN", f)
        return len(df)
```
"""
import os
import uuid
import tempfile
import shutil
import atexit
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

import pandas as pd

from ..context import ExecutionContext, WriterStepContext
from ..database import Database
from ..exceptions import DatabaseWriteError, DatabaseConnectionError

logger = logging.getLogger(__name__)


class WriteMode:
    """写入模式常量"""
    INSERT = "insert"
    UPSERT = "upsert"
    REPLACE = "replace"


class BaseWriter(ABC):
    """
    Writer 抽象基类（模板方法模式）
    
    模板方法定义流程：
    1. write() - 模板方法（final），定义整体流程
    2. _write_internal() - 抽象方法，子类实现核心写入逻辑
    3. _prepare_data() - 钩子方法，可选覆盖
    4. _validate_before_write() - 钩子方法，可选覆盖
    
    通用功能：
    - 数据准备
    - 批量分块
    - 临时文件管理
    - 错误处理
    """

    def __init__(self, source: str, writer_subtype: str, config: dict):
        self.source = source
        self.writer_subtype = writer_subtype
        self.config = config
        self.batch_size = config.get("batch_size", 5000)
        
        # 临时文件管理
        self._temp_dir = config.get("temp_dir")
        if not self._temp_dir:
            self._temp_dir = tempfile.mkdtemp(prefix='quant_writer_')
            atexit.register(self._cleanup)
        
        logger.info(f"Writer initialized: {self.__class__.__name__}, source={source}")

    # ========================================================================
    # 模板方法（final）- 定义整体流程
    # ========================================================================
    
    def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
        """
        写入数据（模板方法，final）
        
        流程：
        1. 获取映射后的数据
        2. 空数据检查
        3. 数据准备
        4. 写入前验证
        5. 核心写入（_write_internal）
        6. 标记完成
        
        子类不需要覆盖此方法，只需实现 _write_internal()
        """
        # 1. 获取映射后的数据
        df = writer_step_ctx.get_mapped_data_frame()
        
        # 2. 空数据检查
        if df.empty:
            logger.debug("Empty data, skipping write")
            writer_step_ctx.ready(0)
            return
        
        logger.info(f"Writing data: {len(df)} rows")
        
        try:
            # 3. 数据准备
            prepared_df = self._prepare_data(df)
            
            # 4. 写入前验证
            self._validate_before_write(prepared_df)
            
            # 5. 核心写入
            table_name = self._get_table_name()
            count = self._write_internal(prepared_df, table_name)
            
            # 6. 标记完成
            writer_step_ctx.ready(count)
            
            logger.info(f"Write completed: {count} rows")
            
        except Exception as e:
            logger.error(f"Write failed: {e}", exc_info=True)
            writer_step_ctx.fail(str(e))
            raise

    # ========================================================================
    # 抽象方法 - 子类必须实现
    # ========================================================================
    
    @abstractmethod
    def _write_internal(self, df: pd.DataFrame, table_name: str) -> int:
        """
        实际数据写入逻辑（子类实现）
        
        只负责将数据写入目标存储，不包含：
        - 数据准备（父类 _prepare_data 处理）
        - 验证（父类 _validate_before_write 处理）
        - 错误处理（父类 write 方法处理）
        
        Args:
            df: 准备好的 DataFrame
            table_name: 目标表名
            
        Returns:
            int: 写入的记录数
        """
        pass

    # ========================================================================
    # 钩子方法 - 子类可选覆盖
    # ========================================================================
    
    def _prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        数据准备（钩子方法，可选覆盖）
        
        默认实现：返回原始数据
        
        Args:
            df: 原始 DataFrame
            
        Returns:
            pd.DataFrame: 准备好的数据
        """
        return df
    
    def _validate_before_write(self, df: pd.DataFrame) -> None:
        """
        写入前验证（钩子方法，可选覆盖）
        
        默认实现：不做验证
        
        Args:
            df: 准备好的 DataFrame
        """
        pass
    
    def _get_table_name(self) -> str:
        """
        获取目标表名（钩子方法，可选覆盖）
        
        默认实现：从配置读取
        
        Returns:
            表名
        """
        return self.config.get("table_name", f"t_{self.writer_subtype}")

    # ========================================================================
    # 通用方法 - 模板方法调用
    # ========================================================================
    
    def _cleanup(self):
        """清理临时文件"""
        if os.path.exists(self._temp_dir):
            try:
                shutil.rmtree(self._temp_dir)
                logger.debug(f"Cleaned up temp directory: {self._temp_dir}")
            except Exception as e:
                logger.warning(f"Failed to cleanup temp directory: {e}")
    
    @staticmethod
    def chunk_dataframe(df: pd.DataFrame, batch_size: int):
        """
        分块 DataFrame
        
        Args:
            df: DataFrame
            batch_size: 每块大小
            
        Yields:
            DataFrame 块
        """
        if batch_size <= 0 or len(df) <= batch_size:
            yield df
            return
        
        for start in range(0, len(df), batch_size):
            yield df.iloc[start : start + batch_size]


class WriterFactory:
    """Writer 工厂类"""
    
    _sources = {}

    @classmethod
    def register(cls, source: str, writer_class: type):
        """注册 Writer 类"""
        cls._sources[source] = writer_class
        logger.info(f"Registered writer: {source} -> {writer_class.__name__}")

    @classmethod
    def get(cls, writer_type: str, config: dict) -> BaseWriter:
        """
        获取 Writer 实例
        
        Args:
            writer_type: Writer 类型
            config: 配置
            
        Returns:
            Writer 实例
        """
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
