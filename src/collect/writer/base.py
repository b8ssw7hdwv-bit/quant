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
import tempfile
import shutil
import atexit
import logging
from abc import ABC, abstractmethod

import pandas as pd

from ..context import ExecutionContext, WriterStepContext
from src.config import WriterConfig

logger = logging.getLogger(__name__)


class WriteMode:
    """写入模式常量"""
    INSERT = "insert"
    UPSERT = "upsert"
    REPLACE = "replace"


class BaseWriter(ABC):
    """
    Writer 抽象基类（模板方法模式）
    
    设计原则：
    1. 父类负责通用逻辑，子类负责核心业务逻辑
    2. 模板方法定义整体流程，抽象方法由子类实现
    3. 明确职责边界，避免子类干预父类逻辑
    
    模板方法定义流程：
    1. write() - 模板方法（final），定义整体流程
    2. _write_internal() - 抽象方法，子类实现核心写入逻辑
    3. _prepare_data() - 钩子方法，可选覆盖
    4. _validate_before_write() - 钩子方法，可选覆盖
    
    通用功能（父类自动处理）：
    - 空数据检查：自动跳过空数据
    - 数据准备：默认实现返回原始数据
    - 写入前验证：默认实现不做验证
    - 临时文件管理：自动创建和清理临时目录
    - 错误处理：统一捕获和传播异常
    
    使用方式：
    1. 子类必须实现 _write_internal() 方法
    2. 子类在 _write_internal() 中必须：
       - 接收 prepared_df 参数（经过数据准备后的数据）
       - 实现具体的写入逻辑
       - 调用 writer_step_ctx.ready(records_written) 标记完成并传递写入的记录数
    3. 子类不应重写 write() 方法
    4. 子类可选择性覆盖：
       - _prepare_data()：自定义数据准备逻辑
       - _validate_before_write()：自定义写入前验证逻辑
       - _get_table_name()：自定义表名获取逻辑
    
    配置说明：
    - batch_size: 批量分块大小
    - temp_dir: 临时文件目录
    - table_name: 目标表名
    
    自动逻辑与子类接管边界：
    - 自动逻辑：空数据检查、数据准备、临时文件管理
    - 子类接管：实际数据写入逻辑、特定数据验证
    """

    def __init__(self, config: dict):
        # 验证必要参数
        if config is None:
            raise ValueError("Writer config is required")
        if not isinstance(config, dict):
            raise ValueError("Writer config must be a dictionary")
        
        # 使用 WriterConfig 验证配置
        writer_config = WriterConfig.from_dict(config)
        errors = writer_config.validate()
        if errors:
            raise ValueError(f"Invalid writer config: {errors}")
        
        # 从 config 中提取参数
        self.source = config.get("source")
        self.writer_subtype = config.get("type", "default")
        self.config = config
        self.batch_size = config.get("batch_size", 5000)
        
        # 临时文件管理
        self._temp_dir = config.get("temp_dir")
        if not self._temp_dir:
            self._temp_dir = tempfile.mkdtemp(prefix='quant_writer_')
            atexit.register(self._cleanup)
        
        logger.info(f"Writer initialized: {self.__class__.__name__}, source={self.source}")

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
        
        子类需要在 _write_internal 中手动调用 writer_step_ctx.ready(records_written) 来标记完成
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
            
            # 5. 核心写入（子类必须在其中调用 ready(records_written)）
            self._write_internal(exec_ctx, writer_step_ctx, prepared_df)
            
        except Exception as e:
            logger.error(f"Write failed: {e}", exc_info=True)
            raise

    # ========================================================================
    # 抽象方法 - 子类必须实现
    # ========================================================================
    
    @abstractmethod
    def _write_internal(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext, prepared_df: pd.DataFrame) -> None:
        """
        实际数据写入逻辑（子类实现）
        
        只负责将数据写入目标存储，不包含：
        - 数据准备（父类 _prepare_data 处理）
        - 验证（父类 _validate_before_write 处理）
        - 错误处理（父类 write 方法处理）
        
        子类必须在方法结束前调用 writer_step_ctx.ready(records_written) 来标记完成
        
        Args:
            exec_ctx: 执行上下文
            writer_step_ctx: Writer 步骤上下文
            prepared_df: 经过数据准备后的数据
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
            writer_subtype = config.get("type", "default")

        # 确保 config 中包含 source 和 type
        config_with_source = config.copy()
        config_with_source["source"] = source
        config_with_source["type"] = writer_subtype

        # 首先检查注册的类
        if source in cls._sources:
            return cls._sources[source](config_with_source)
        
        if source == "pg" and writer_subtype == "daily_index":
            from .daily.index_writer import IndexWriter
            return IndexWriter(config_with_source)

        if source in {"pg", "postgresql"}:
            from .pg.pg_writer import PostgresWriter
            return PostgresWriter(config_with_source)
        else:
            raise ValueError(f"Unknown writer source: {source}")
