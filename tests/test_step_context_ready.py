"""
测试 StepContext 的 ready 方法必须由子类手动调用
"""
import pytest
import pandas as pd
from datetime import date
from src.collect.context import ExecutionContext, PlanInfo, StepInfo, Database, StepDao
from src.collect.reader.base import BaseReader
from src.collect.mapper.base import BaseMapper
from src.collect.writer.base import BaseWriter


class TestReaderSubclass(BaseReader):
    """测试用的 Reader 子类"""
    def _read_internal(self, exec_ctx):
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        
        # 模拟读取数据
        df = pd.DataFrame({
            'code': ['600000'],
            'date': ['2024-01-01'],
            'open': [10.0],
            'close': [10.5]
        })
        # 必须调用 ready()
        reader_step_ctx.ready(df)


class TestMapperSubclass(BaseMapper):
    """测试用的 Mapper 子类"""
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped):
        # 简单映射
        mapped_df = mapped.rename(columns={'open': 'open_price', 'close': 'close_price'})
        # 必须调用 ready()
        mapper_step_ctx.ready(mapped_df)


class TestWriterSubclass(BaseWriter):
    """测试用的 Writer 子类"""
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df):
        # 模拟写入
        count = len(prepared_df)
        # 必须调用 ready()
        writer_step_ctx.ready(count)


class TestNoReadyCallReader(BaseReader):
    """测试不调用 ready() 的情况"""
    def _read_internal(self, exec_ctx):
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return
        # 故意不调用 ready()
        pass


class TestNoReadyCallMapper(BaseMapper):
    """测试不调用 ready() 的情况"""
    def _map_internal(self, exec_ctx, mapper_step_ctx, mapped):
        # 故意不调用 ready()
        pass


class TestNoReadyCallWriter(BaseWriter):
    """测试不调用 ready() 的情况"""
    def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df):
        # 故意不调用 ready()
        pass


def test_reader_must_call_ready(monkeypatch):
    """测试 Reader 子类必须调用 ready()"""
    # 模拟 step 数据
    step_info = StepInfo(
        id=1,
        plan_id=1,
        code='600000',
        timeline_date=date(2024, 1, 1)
    )
    
    # 模拟 begin_step 返回一个步骤
    class MockReaderStepContext:
        def __init__(self):
            self.ready_called = False
            self.ready_args = None
        def get_step_info(self):
            return step_info
        def ready(self, *args, **kwargs):
            self.ready_called = True
            self.ready_args = (args, kwargs)
        def fail(self, error_msg):
            pass
    
    mock_reader_step_ctx = MockReaderStepContext()
    
    class MockExecutionContext:
        def begin_step(self):
            return mock_reader_step_ctx
        def get_plan(self):
            return PlanInfo(
                id=1,
                name='test',
                source='test',
                business_type='行情',
                matching_strategy='timeline',
                code_pattern='*',
                trade_date_pattern='2024-01-01',
                timeline_cut_strategy='day'
            )
    
    mock_exec_ctx = MockExecutionContext()
    
    # 测试正常情况
    reader = TestReaderSubclass({'source': 'test', 'type': 'test'})
    reader.read(mock_exec_ctx)
    
    # 验证 ready 被调用
    assert mock_reader_step_ctx.ready_called


def test_mapper_must_call_ready(monkeypatch):
    """测试 Mapper 子类必须调用 ready()"""
    # 模拟数据
    test_df = pd.DataFrame({
        'code': ['600000'],
        'date': ['2024-01-01'],
        'open': [10.0],
        'close': [10.5]
    })
    
    # 模拟 step context
    class MockMapperStepContext:
        def __init__(self):
            self.ready_called = False
            self.ready_args = None
            self.mapped_data_frame = None
        def get_data_frame(self):
            return test_df
        def set_mapped_data_frame(self, df):
            self.mapped_data_frame = df
        def get_mapped_data_frame(self):
            return self.mapped_data_frame
        def ready(self, *args, **kwargs):
            self.ready_called = True
            self.ready_args = (args, kwargs)
        def fail(self, error_msg):
            pass
    
    mock_mapper_step_ctx = MockMapperStepContext()
    
    class MockExecutionContext:
        pass
    
    mock_exec_ctx = MockExecutionContext()
    
    # 测试正常情况
    mapper = TestMapperSubclass({})
    mapper.map(mock_exec_ctx, mock_mapper_step_ctx)
    
    # 验证 ready 被调用
    assert mock_mapper_step_ctx.ready_called


def test_writer_must_call_ready(monkeypatch):
    """测试 Writer 子类必须调用 ready()"""
    # 模拟数据
    test_df = pd.DataFrame({
        'code': ['600000'],
        'date': ['2024-01-01'],
        'open_price': [10.0],
        'close_price': [10.5]
    })
    
    # 模拟 step context
    class MockWriterStepContext:
        def __init__(self):
            self.ready_called = False
            self.ready_args = None
            self.mapped_data_frame = None
        def get_mapped_data_frame(self):
            return test_df
        def set_mapped_data_frame(self, df):
            self.mapped_data_frame = df
        def ready(self, *args, **kwargs):
            self.ready_called = True
            self.ready_args = (args, kwargs)
        def fail(self, error_msg):
            pass
    
    mock_writer_step_ctx = MockWriterStepContext()
    
    class MockExecutionContext:
        pass
    
    mock_exec_ctx = MockExecutionContext()
    
    # 测试正常情况
    writer = TestWriterSubclass({'source': 'test', 'type': 'test'})
    writer.write(mock_exec_ctx, mock_writer_step_ctx)
    
    # 验证 ready 被调用
    assert mock_writer_step_ctx.ready_called


def test_abstract_internal_methods():
    """测试抽象的 internal 方法"""
    # 测试 Reader - 使用子类实例
    class TestReader(BaseReader):
        def _read_internal(self, exec_ctx):
            # 获取步骤上下文
            reader_step_ctx = exec_ctx.begin_step()
            if reader_step_ctx is None:
                return
            # 必须调用 ready()
            reader_step_ctx.ready(pd.DataFrame())
    
    reader = TestReader({'source': 'test', 'type': 'test'})
    
    # 测试 Mapper - 使用子类实例
    class TestMapper(BaseMapper):
        def _map_internal(self, exec_ctx, mapper_step_ctx, mapped):
            # 必须调用 ready()
            mapper_step_ctx.ready(pd.DataFrame())
    
    mapper = TestMapper({})
    
    # 测试 Writer - 使用子类实例
    class TestWriter(BaseWriter):
        def _write_internal(self, exec_ctx, writer_step_ctx, prepared_df):
            # 必须调用 ready()
            writer_step_ctx.ready(0)
    
    writer = TestWriter({'source': 'test', 'type': 'test'})
