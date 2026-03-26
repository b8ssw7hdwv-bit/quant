"""
测试用的虚假实现（mock implementations）

为了测试整个采集模块的闭环流程，我们需要创建虚假的 reader、mapper、writer 实现。
"""
import pandas as pd
import logging
from datetime import datetime

from src.collect.reader.base import BaseReader, ReaderFactory
from src.collect.mapper.base import BaseMapper, MapperFactory
from src.collect.writer.base import BaseWriter, WriterFactory
from src.collect.exceptions import DataValidationError, DatabaseWriteError

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# 虚假的 Reader 实现
# ============================================================================

class MockReader(BaseReader):
    """虚假的 Reader 实现"""
    
    def __init__(self, config):
        super().__init__(config)
    
    def _read_internal(self, exec_ctx):
        """生成虚假数据"""
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        
        step_info = reader_step_ctx.get_step_info()
        logger.info(f"MockReader reading for step: {step_info.code} {step_info.timeline_date}")
        
        # 生成虚假数据
        data = {
            "ts_code": ["600000.SH", "600001.SH", "600002.SH"],
            "trade_date": ["20260325", "20260325", "20260325"],
            "open": [10.0, 20.0, 30.0],
            "high": [10.5, 20.5, 30.5],
            "low": [9.5, 19.5, 29.5],
            "close": [10.2, 20.3, 30.4],
            "volume": [1000000, 2000000, 3000000]
        }
        
        df = pd.DataFrame(data)
        reader_step_ctx.ready(df)


class MockErrorReader(BaseReader):
    """会抛出错误的虚假 Reader 实现"""
    
    def __init__(self, config):
        super().__init__(config)
    
    def _read_internal(self, exec_ctx):
        """抛出异常"""
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        
        step_info = reader_step_ctx.get_step_info()
        logger.info(f"MockErrorReader reading for step: {step_info.code} {step_info.timeline_date}")
        raise Exception("Mock reader error")


class MockEmptyReader(BaseReader):
    """返回空数据的虚假 Reader 实现"""
    
    def __init__(self, config):
        super().__init__(config)
    
    def _read_internal(self, exec_ctx):
        """返回空 DataFrame"""
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        
        step_info = reader_step_ctx.get_step_info()
        logger.info(f"MockEmptyReader reading for step: {step_info.code} {step_info.timeline_date}")
        df = pd.DataFrame()
        reader_step_ctx.ready(df)


# 注册 Reader
ReaderFactory.register("mock", MockReader)
ReaderFactory.register("mock_error", MockErrorReader)
ReaderFactory.register("mock_empty", MockEmptyReader)


# ============================================================================
# 虚假的 Mapper 实现
# ============================================================================

class MockMapper(BaseMapper):
    """虚假的 Mapper 实现"""
    
    def __init__(self, config):
        super().__init__(config)
    
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped):
        """映射数据"""
        # 使用传入的 mapped 数据
        logger.info(f"MockMapper mapping {len(mapped)} rows")
        
        # 简单的字段映射
        mapped_df = mapped.rename(columns={
            "ts_code": "stock_code",
            "trade_date": "trading_date",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price",
            "volume": "volume"
        })
        
        # 添加一个额外的字段
        mapped_df["created_at"] = datetime.now()
        
        mapper_step_ctx.ready(mapped_df)


class MockErrorMapper(BaseMapper):
    """会抛出错误的虚假 Mapper 实现"""
    
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped):
        """抛出异常"""
        # 使用传入的 mapped 数据
        logger.info(f"MockErrorMapper mapping {len(mapped)} rows")
        raise DataValidationError("Mock mapper error")


class MockNoopMapper(BaseMapper):
    """不做任何映射的 Mapper 实现"""
    
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped):
        """直接返回原始数据"""
        # 使用传入的 mapped 数据
        logger.info(f"MockNoopMapper mapping {len(mapped)} rows")
        mapper_step_ctx.ready(mapped)


# 注册 Mapper
MapperFactory.register("mock", MockMapper)
MapperFactory.register("mock_error", MockErrorMapper)
MapperFactory.register("mock_noop", MockNoopMapper)


# ============================================================================
# 虚假的 Writer 实现
# ============================================================================

class MockWriter(BaseWriter):
    """虚假的 Writer 实现"""
    
    def __init__(self, config):
        super().__init__(config)
        self.written_data = []
        self.write_count = 0
    
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df):
        """记录写入的数据"""
        # 使用传入的 prepared_df 数据
        table_name = self.config.get("table_name", "default_table")
        logger.info(f"MockWriter writing {len(prepared_df)} rows to {table_name}")
        
        # 记录写入的数据
        self.written_data.append((table_name, prepared_df.copy()))
        self.write_count += 1
        
        writer_step_ctx.ready(len(prepared_df))
    
    def get_written_data(self):
        """获取写入的数据"""
        return self.written_data
    
    def get_write_count(self):
        """获取写入次数"""
        return self.write_count


class MockErrorWriter(BaseWriter):
    """会抛出错误的虚假 Writer 实现"""
    
    def __init__(self, config):
        super().__init__(config)
    
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df):
        """抛出异常"""
        # 使用传入的 prepared_df 数据
        logger.info(f"MockErrorWriter writing {len(prepared_df)} rows")
        raise DatabaseWriteError("Mock writer error")


class MockNoopWriter(BaseWriter):
    """不做任何写入的 Writer 实现"""
    
    def __init__(self, config):
        super().__init__(config)
    
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df):
        """直接返回行数"""
        # 使用传入的 prepared_df 数据
        logger.info(f"MockNoopWriter writing {len(prepared_df)} rows")
        writer_step_ctx.ready(len(prepared_df))


# 注册 Writer
WriterFactory.register("mock", MockWriter)
WriterFactory.register("mock_error", MockErrorWriter)
WriterFactory.register("mock_noop", MockNoopWriter)


# 全局实例缓存
_mock_writers = {}

def get_mock_writer_instance(writer_type):
    """获取 MockWriter 实例"""
    if writer_type not in _mock_writers:
        from src.collect.writer.base import WriterFactory
        config = {}
        _mock_writers[writer_type] = WriterFactory.get(writer_type, config)
    return _mock_writers[writer_type]


def clear_mock_writers():
    """清空 MockWriter 实例缓存"""
    global _mock_writers
    _mock_writers = {}
