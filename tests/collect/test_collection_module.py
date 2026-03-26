import pytest
import pandas as pd
from datetime import datetime
from typing import Dict, Any, Optional

from src.collect.reader.base import BaseReader, ReaderFactory
from src.collect.mapper.base import BaseMapper, MapperFactory
from src.collect.writer.base import BaseWriter, WriterFactory
from src.collect.context import ExecutionContext, PlanInfo, StepInfo
from src.collect.exceptions import DataFetchError, DataValidationError, DatabaseWriteError


# Mock 数据库和 StepDao 类
class MockStepDao:
    def __init__(self):
        self.steps = []
        self.current_step = None
    
    def claim_step(self, plan_id, table_name, max_retries):
        if not self.steps:
            # 如果没有步骤信息，返回当前步骤（用于测试）
            return self.current_step
        # 保存当前步骤并返回
        self.current_step = self.steps.pop(0)
        return self.current_step
    
    def update_step(self, step_id, table_name, status, record_read, csv_file_path):
        pass
    
    def update_status(self, step_id, table_name, status, record_count, is_start=False, is_finish=False):
        pass
    
    def mark_error(self, step_id, table_name, error_msg):
        pass
    
    def count_pending(self, plan_id, table_name):
        return len(self.steps) if self.steps else 1  # 确保有一个待处理步骤


class MockDatabase:
    def __init__(self):
        pass
    
    def get_cursor(self):
        pass
    
    def close(self):
        pass


# ========================================================================
# 虚假的 Reader 实现
# ========================================================================
class MockReader(BaseReader):
    """虚假的 Reader 实现"""
    
    def __init__(self, config: dict):
        super().__init__(config)
    
    def _read_internal(self, exec_ctx) -> None:
        """生成虚假数据"""
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        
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
        # 标记完成并传递读取的数据
        reader_step_ctx.ready(df)


class MockErrorReader(BaseReader):
    """会抛出错误的 Reader 实现"""
    
    def __init__(self, config: dict):
        super().__init__(config)
    
    def _read_internal(self, exec_ctx) -> None:
        """抛出数据获取错误"""
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        
        raise DataFetchError("Mock data fetch error")



# 虚假的 Mapper 实现
# ========================================================================
class MockMapper(BaseMapper):
    """虚假的 Mapper 实现"""
    
    def __init__(self, config: dict):
        super().__init__(config)
    
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped) -> None:
        """简单的字段映射"""
        # 复制数据以避免修改原始数据
        mapped = mapped.copy()
        
        # 字段映射
        mapped = mapped.rename(columns={
            "ts_code": "stock_code",
            "trade_date": "trading_date",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price"
        })
        # 添加一些额外的字段
        mapped["created_at"] = datetime.now()
        mapped["source"] = "mock"
        
        # 标记完成并传递映射后的数据
        mapper_step_ctx.ready(mapped)


class MockErrorMapper(BaseMapper):
    """会抛出错误的 Mapper 实现"""
    
    def __init__(self, config: dict):
        super().__init__(config)
    
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped) -> None:
        """抛出数据验证错误"""
        raise DataValidationError("Mock data validation error")


# ========================================================================
# 虚假的 Writer 实现
# ========================================================================
class MockWriter(BaseWriter):
    """虚假的 Writer 实现"""
    
    def __init__(self, config: dict):
        super().__init__(config)
        self.written_data = []
    
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df) -> None:
        """记录写入的数据"""
        table_name = self.config.get("table_name", "default_table")
        self.written_data.append((table_name, prepared_df.copy()))
        # 标记完成并传递写入的记录数
        writer_step_ctx.ready(len(prepared_df))
    
    def get_written_data(self):
        """获取写入的数据"""
        return self.written_data


class MockErrorWriter(BaseWriter):
    """会抛出错误的 Writer 实现"""
    
    def __init__(self, config: dict):
        super().__init__(config)
    
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df) -> None:
        """抛出数据库写入错误"""
        raise DatabaseWriteError("Mock database write error")


# 注册虚假实现
ReaderFactory.register("mock", MockReader)
ReaderFactory.register("mock_error", MockErrorReader)
MapperFactory.register("mock", MockMapper)
MapperFactory.register("mock_error", MockErrorMapper)
WriterFactory.register("mock", MockWriter)
WriterFactory.register("mock_error", MockErrorWriter)


# ========================================================================
# 测试用例
# ========================================================================
class TestCollectionModule:
    """测试整个采集模块的闭环流程"""
    
    def setup_method(self):
        """设置测试环境"""
        # 创建计划信息
        self.plan_info = PlanInfo(
            id=1,
            name="test_plan",
            source="mock",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="600000.SH",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        
        # 创建 Mock 数据库和 StepDao
        self.mock_db = MockDatabase()
        self.mock_step_dao = MockStepDao()
        
        # 创建测试步骤
        step_info_dict = {
            "id": 1,
            "plan_id": 1,
            "code": "600000.SH",
            "period": "daily",
            "timeline_date": datetime.now().date(),
            "timeline_start": datetime.now().date(),
            "timeline_end": datetime.now().date(),
            "status": "pending"
        }
        self.mock_step_dao.steps.append(step_info_dict)
        
        # 创建执行上下文
        self.exec_ctx = ExecutionContext(
            plan_info=self.plan_info,
            database=self.mock_db,
            step_dao=self.mock_step_dao,
            mode="sync"
        )
    
    def test_normal_flow(self):
        """测试正常流程"""
        # 配置
        reader_config = {"mock_mode": False}
        mapper_config = {}
        writer_config = {"table_name": "test_table"}
        
        # 创建实例
        reader = ReaderFactory.get("mock", "daily", reader_config)
        mapper = MapperFactory.get("mock", mapper_config)
        writer = WriterFactory.get("mock", writer_config)
        
        # 执行读取
        reader.read(self.exec_ctx)
        
        # 直接获取映射和写入上下文（使用同一个步骤上下文）
        mapper_ctx = self.exec_ctx.get_mapper_step_context()
        if mapper_ctx:
            mapper.map(self.exec_ctx, mapper_ctx)
        
        writer_ctx = self.exec_ctx.get_writer_step_context()
        if writer_ctx:
            writer.write(self.exec_ctx, writer_ctx)
        
        # 验证结果
        written_data = writer.get_written_data()
        assert len(written_data) == 1
        assert written_data[0][0] == "test_table"
        assert len(written_data[0][1]) == 3
        assert "stock_code" in written_data[0][1].columns
        assert "trading_date" in written_data[0][1].columns
    
    def test_reader_error(self):
        """测试 Reader 错误流程"""
        # 配置
        reader_config = {"mock_mode": False, "retry_count": 1}
        
        # 创建实例
        reader = ReaderFactory.get("mock_error", "daily", reader_config)
        
        # 执行读取（应该抛出错误）
        with pytest.raises(Exception):
            reader.read(self.exec_ctx)
    
    def test_mapper_error(self):
        """测试 Mapper 错误流程"""
        # 配置
        reader_config = {"mock_mode": False}
        mapper_config = {}
        
        # 创建实例
        reader = ReaderFactory.get("mock", "daily", reader_config)
        mapper = MapperFactory.get("mock_error", mapper_config)
        
        # 执行读取
        reader.read(self.exec_ctx)
        
        # 执行映射（应该抛出错误）
        mapper_ctx = self.exec_ctx.get_mapper_step_context()
        if mapper_ctx:
            with pytest.raises(DataValidationError):
                mapper.map(self.exec_ctx, mapper_ctx)
    
    def test_writer_error(self):
        """测试 Writer 错误流程"""
        # 配置
        reader_config = {"mock_mode": False}
        mapper_config = {}
        writer_config = {"table_name": "test_table"}
        
        # 创建实例
        reader = ReaderFactory.get("mock", "daily", reader_config)
        mapper = MapperFactory.get("mock", mapper_config)
        writer = WriterFactory.get("mock_error", writer_config)
        
        # 执行读取
        reader.read(self.exec_ctx)
        
        # 执行映射
        mapper_ctx = self.exec_ctx.get_mapper_step_context()
        if mapper_ctx:
            mapper.map(self.exec_ctx, mapper_ctx)
        
        # 执行写入（应该抛出错误）
        writer_ctx = self.exec_ctx.get_writer_step_context()
        if writer_ctx:
            with pytest.raises(DatabaseWriteError):
                writer.write(self.exec_ctx, writer_ctx)
    
    def test_empty_data(self):
        """测试空数据流程"""
        # 创建返回空数据的 Reader
        class EmptyReader(BaseReader):
            def _read_internal(self, exec_ctx) -> None:
                # 获取步骤上下文
                reader_step_ctx = exec_ctx.begin_step()
                if reader_step_ctx is None:
                    return
                
                df = pd.DataFrame()
                # 标记完成并传递读取的数据
                reader_step_ctx.ready(df)
        
        # 注册
        ReaderFactory.register("empty", EmptyReader)
        
        # 配置
        reader_config = {"mock_mode": False}
        mapper_config = {}
        writer_config = {"table_name": "test_table"}
        
        # 创建实例
        reader = ReaderFactory.get("empty", "daily", reader_config)
        mapper = MapperFactory.get("mock", mapper_config)
        writer = WriterFactory.get("mock", writer_config)
        
        # 执行读取
        reader.read(self.exec_ctx)
        
        # 执行映射
        mapper_ctx = self.exec_ctx.get_mapper_step_context()
        if mapper_ctx:
            mapper.map(self.exec_ctx, mapper_ctx)
        
        # 执行写入
        writer_ctx = self.exec_ctx.get_writer_step_context()
        if writer_ctx:
            writer.write(self.exec_ctx, writer_ctx)
        
        # 验证结果
        written_data = writer.get_written_data()
        assert len(written_data) == 0
    
    def test_async_mode(self):
        """测试异步模式"""
        # 创建 Mock 数据库和 StepDao
        mock_db = MockDatabase()
        mock_step_dao = MockStepDao()
        
        # 创建测试步骤
        step_info_dict = {
            "id": 2,
            "plan_id": 1,
            "code": "600000.SH",
            "period": "daily",
            "timeline_date": datetime.now().date(),
            "timeline_start": datetime.now().date(),
            "timeline_end": datetime.now().date(),
            "status": "pending"
        }
        mock_step_dao.steps.append(step_info_dict)
        
        # 创建执行上下文（异步模式）
        exec_ctx = ExecutionContext(
            plan_info=self.plan_info,
            database=mock_db,
            step_dao=mock_step_dao,
            mode="async"
        )
        
        # 配置
        reader_config = {"mock_mode": False}
        mapper_config = {}
        writer_config = {"table_name": "test_table"}
        
        # 创建实例
        reader = ReaderFactory.get("mock", "daily", reader_config)
        mapper = MapperFactory.get("mock", mapper_config)
        writer = WriterFactory.get("mock", writer_config)
        
        # 执行读取
        reader.read(exec_ctx)
        
        # 直接获取映射和写入上下文（使用同一个步骤上下文）
        mapper_ctx = exec_ctx.get_mapper_step_context()
        if mapper_ctx:
            mapper.map(exec_ctx, mapper_ctx)
        
        writer_ctx = exec_ctx.get_writer_step_context()
        if writer_ctx:
            writer.write(exec_ctx, writer_ctx)
        
        # 验证结果
        written_data = writer.get_written_data()
        assert len(written_data) == 1
