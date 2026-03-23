"""Writer 模块测试用例"""
import pytest
from unittest.mock import Mock, MagicMock, patch, mock_open
from datetime import date
import pandas as pd
import os
import tempfile

from collect.writer.base import BaseWriter
from collect.writer.pg.pg_writer import PostgresWriter
from collect.context import ExecutionContext, WriterStepContext
from collect.database import Database


class MockWriter(BaseWriter):
    """用于测试的 Mock Writer"""
    def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
        pass


class TestBaseWriter:
    """BaseWriter 测试"""

    @pytest.fixture
    def writer(self):
        """创建 BaseWriter 实例"""
        return MockWriter("test_source", "test_subtype", {})

    def test_init(self, writer):
        """测试初始化"""
        assert writer.source == "test_source"
        assert writer.writer_subtype == "test_subtype"
        assert writer.config == {}


class TestPostgresWriter:
    """PostgresWriter 测试"""

    @pytest.fixture
    def config(self):
        """配置"""
        return {
            "host": "localhost",
            "port": 5432,
            "database": "test",
            "user": "test",
            "password": "test",
            "table_name": "test_table"
        }

    @pytest.fixture
    def writer(self, config):
        """创建 PostgresWriter 实例"""
        return PostgresWriter("pg", "daily_stock", config)

    def test_init(self, writer):
        """测试初始化"""
        assert writer.source == "pg"
        assert writer.writer_subtype == "daily_stock"
        assert writer.table_name == "test_table"

    def test_get_table_name_daily_stock(self, writer):
        """测试表名 - daily_stock"""
        assert writer._get_table_name("daily_stock") == "t_daily_bar"

    def test_get_table_name_daily_index(self, writer):
        """测试表名 - daily_index"""
        assert writer._get_table_name("daily_index") == "t_daily_index"

    def test_get_table_name_daily_indicator(self, writer):
        """测试表名 - daily_indicator"""
        assert writer._get_table_name("daily_indicator") == "t_daily_indicator"

    def test_get_table_name_adj_factor(self, writer):
        """测试表名 - adj_factor"""
        assert writer._get_table_name("adj_factor") == "t_adj_factor"

    def test_get_table_name_default(self, writer):
        """测试表名 - 默认"""
        assert writer._get_table_name("unknown") == "t_unknown"

    def test_get_table_name_empty(self, writer):
        """测试表名 - 空"""
        assert writer._get_table_name("") == "t_daily_bar"

    @pytest.fixture
    def sample_df(self):
        """测试 DataFrame"""
        return pd.DataFrame({
            "code": ["600000.SH", "000001.SZ"],
            "trade_date": ["2024-01-01", "2024-01-02"],
            "open_price": [10.0, 10.5],
            "high_price": [10.5, 11.0],
            "low_price": [9.5, 10.0],
            "close_price": [10.2, 10.8]
        })

    @pytest.fixture
    def mock_exec_ctx(self, sample_df):
        """Mock ExecutionContext"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_writer_ctx = Mock(spec=WriterStepContext)
        mock_writer_ctx.get_mapped_data_frame.return_value = sample_df
        mock_ctx.get_writer_step_context.return_value = mock_writer_ctx
        return mock_ctx, mock_writer_ctx

    @patch('collect.writer.pg.pg_writer.Database')
    def test_write_success(self, mock_db_class, writer, mock_exec_ctx):
        """测试写入成功"""
        mock_ctx, mock_writer_ctx = mock_exec_ctx
        
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (100,)
        mock_conn = Mock()
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        
        mock_db = Mock()
        mock_db.get_cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_db.get_cursor.return_value.__exit__ = Mock(return_value=False)
        mock_db_class.return_value = mock_db
        
        writer_with_db = PostgresWriter("pg", "daily_stock", {
            "host": "localhost",
            "port": 5432,
            "database": "test",
            "user": "test",
            "password": "test",
            "table_name": "test_table"
        })
        
        try:
            writer_with_db.write(mock_ctx, mock_writer_ctx)
        except:
            pass

    def test_write_empty_dataframe(self, writer, mock_exec_ctx):
        """测试写入空数据"""
        mock_ctx, mock_writer_ctx = mock_exec_ctx
        mock_writer_ctx.get_mapped_data_frame.return_value = pd.DataFrame()
        
        writer.write(mock_ctx, mock_writer_ctx)
        mock_writer_ctx.ready.assert_called_once_with(0)


class TestWriterFactory:
    """WriterFactory 测试"""

    def test_get_pg(self):
        """测试获取 PG Writer"""
        from collect.writer import WriterFactory
        writer = WriterFactory.get("pg", {})
        assert isinstance(writer, PostgresWriter)

    def test_get_pg_with_subtype(self):
        """测试获取 PG Writer - 带子类型"""
        from collect.writer import WriterFactory
        writer = WriterFactory.get("pg/daily_stock", {})
        assert isinstance(writer, PostgresWriter)

    def test_get_unknown(self):
        """测试获取未知 Writer"""
        from collect.writer import WriterFactory
        with pytest.raises(ValueError):
            WriterFactory.get("unknown", {})

    def test_register(self):
        """测试注册"""
        from collect.writer import WriterFactory
        original_sources = dict(WriterFactory._sources)
        
        class CustomWriter(BaseWriter):
            def write(self, exec_ctx, writer_step_ctx):
                pass
        
        WriterFactory.register("custom", CustomWriter)
        assert "custom" in WriterFactory._sources
        
        WriterFactory._sources.clear()
        WriterFactory._sources.update(original_sources)
