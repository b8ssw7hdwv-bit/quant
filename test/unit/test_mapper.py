"""Mapper 模块测试用例"""
import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import date
import pandas as pd

from collect.mapper.base import BaseMapper
from collect.mapper.baostock.daily import BaostockDailyMapper
from collect.mapper.tushare.daily import TushareDailyMapper
from collect.context import ExecutionContext, MapperStepContext


class MockMapper(BaseMapper):
    """用于测试的 Mock Mapper"""
    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        pass


class TestBaseMapper:
    """BaseMapper 测试"""

    @pytest.fixture
    def config(self):
        """配置"""
        return {
            "field_mapping": {"old": "new"},
            "type_converters": {"str": "int"}
        }

    @pytest.fixture
    def mapper(self, config):
        """创建 BaseMapper 实例"""
        return MockMapper(config)

    def test_init(self, mapper):
        """测试初始化"""
        assert mapper.config == mapper.config
        assert mapper._field_mapping == {"old": "new"}
        assert mapper._type_converters == {"str": "int"}

    def test_init_defaults(self):
        """测试默认初始化"""
        mapper = MockMapper({})
        assert mapper._field_mapping == {}
        assert mapper._type_converters == {}


class TestBaostockDailyMapper:
    """BaostockDailyMapper 测试"""

    @pytest.fixture
    def config(self):
        """配置"""
        return {}

    @pytest.fixture
    def mapper(self, config):
        """创建 BaostockDailyMapper 实例"""
        return BaostockDailyMapper(config)

    @pytest.fixture
    def sample_input_df(self):
        """测试输入 DataFrame"""
        return pd.DataFrame({
            "date": ["2024-01-01", "2024-01-02"],
            "code": ["sh.600000", "sh.600000"],
            "open": [10.0, 10.5],
            "high": [10.5, 11.0],
            "low": [9.5, 10.0],
            "close": [10.2, 10.8],
            "preclose": [10.0, 10.2],
            "volume": [1000000, 1100000],
            "amount": [10000000, 11000000],
            "adjustflag": ["3", "3"],
            "turn": [0.5, 0.6],
            "tradestatus": ["1", "1"],
            "pctChg": [2.0, 2.5],
            "peTTM": [10.0, 10.5],
            "pbMRQ": [1.0, 1.1],
            "psTTM": [1.5, 1.6],
            "pcfNcfTTM": [2.0, 2.1],
            "isST": ["0", "0"]
        })

    @pytest.fixture
    def mock_exec_ctx(self, sample_input_df):
        """Mock ExecutionContext"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_mapper_ctx = Mock(spec=MapperStepContext)
        mock_mapper_ctx.get_data_frame.return_value = sample_input_df
        mock_ctx.get_mapper_step_context.return_value = mock_mapper_ctx
        return mock_ctx, mock_mapper_ctx

    def test_init(self, mapper):
        """测试初始化"""
        assert mapper.config == {}

    def test_map_success(self, mapper, mock_exec_ctx):
        """测试映射成功"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        mock_mapper_ctx.set_mapped_data_frame.assert_called_once()
        mock_mapper_ctx.ready.assert_called_once()

    def test_map_empty_dataframe(self, mapper, mock_exec_ctx):
        """测试映射空数据"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        mock_mapper_ctx.get_data_frame.return_value = pd.DataFrame()
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        mock_mapper_ctx.ready.assert_called_once_with(0)

    def test_map_column_rename(self, mapper, sample_input_df, mock_exec_ctx):
        """测试列重命名"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert "trade_date" in called_df.columns
        assert "open_price" in called_df.columns
        assert "close_price" in called_df.columns

    def test_map_code_conversion(self, mapper, sample_input_df, mock_exec_ctx):
        """测试代码转换"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert "600000.SH" in called_df["code"].values

    def test_map_change_price(self, mapper, sample_input_df, mock_exec_ctx):
        """测试涨跌价计算"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert "change_price" in called_df.columns

    def test_map_data_source(self, mapper, sample_input_df, mock_exec_ctx):
        """测试数据源标记"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert "data_source" in called_df.columns
        assert called_df["data_source"].iloc[0] == "baostock"

    def test_convert_code(self, mapper):
        """测试代码转换函数"""
        assert mapper._convert_code("sh.600000") == "600000.SH"
        assert mapper._convert_code("sz.000001") == "000001.SZ"
        assert mapper._convert_code("600000") == "600000"


class TestTushareDailyMapper:
    """TushareDailyMapper 测试"""

    @pytest.fixture
    def config(self):
        """配置"""
        return {}

    @pytest.fixture
    def mapper(self, config):
        """创建 TushareDailyMapper 实例"""
        return TushareDailyMapper(config)

    @pytest.fixture
    def sample_input_df(self):
        """测试输入 DataFrame"""
        return pd.DataFrame({
            "ts_code": ["600000.SH", "000001.SZ"],
            "trade_date": ["20240101", "20240102"],
            "open": [10.0, 10.5],
            "high": [10.5, 11.0],
            "low": [9.5, 10.0],
            "close": [10.2, 10.8],
            "pre_close": [10.0, 10.2],
            "vol": [1000000, 1100000],
            "amount": [10000000, 11000000],
            "change": [0.2, 0.6],
            "pct_chg": [2.0, 2.5],
            "turnover_rate": [0.5, 0.6]
        })

    @pytest.fixture
    def mock_exec_ctx(self, sample_input_df):
        """Mock ExecutionContext"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_mapper_ctx = Mock(spec=MapperStepContext)
        mock_mapper_ctx.get_data_frame.return_value = sample_input_df
        mock_ctx.get_mapper_step_context.return_value = mock_mapper_ctx
        return mock_ctx, mock_mapper_ctx

    def test_init(self, mapper):
        """测试初始化"""
        assert mapper.config == {}

    def test_map_success(self, mapper, mock_exec_ctx):
        """测试映射成功"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        mock_mapper_ctx.set_mapped_data_frame.assert_called_once()
        mock_mapper_ctx.ready.assert_called_once()

    def test_map_empty_dataframe(self, mapper, mock_exec_ctx):
        """测试映射空数据"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        mock_mapper_ctx.get_data_frame.return_value = pd.DataFrame()
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        mock_mapper_ctx.ready.assert_called_once_with(0)

    def test_map_column_rename(self, mapper, sample_input_df, mock_exec_ctx):
        """测试列重命名"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert "stock_code" in called_df.columns
        assert "open_price" in called_df.columns

    def test_map_volume_conversion(self, mapper, sample_input_df, mock_exec_ctx):
        """测试成交量类型转换"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert called_df["volume_qty"].dtype in [pd.Int64Dtype(), "int64"]

    def test_map_data_source(self, mapper, sample_input_df, mock_exec_ctx):
        """测试数据源标记"""
        mock_ctx, mock_mapper_ctx = mock_exec_ctx
        
        mapper.map(mock_ctx, mock_mapper_ctx)
        
        called_df = mock_mapper_ctx.set_mapped_data_frame.call_args[0][0]
        assert "data_source" in called_df.columns
        assert called_df["data_source"].iloc[0] == "tushare"


class TestMapperFactory:
    """MapperFactory 测试"""

    def test_get_baostock_daily(self):
        """测试获取 Baostock Daily Mapper"""
        from collect.mapper import MapperFactory
        mapper = MapperFactory.get("baostock_daily", {})
        assert isinstance(mapper, BaostockDailyMapper)

    def test_get_tushare_daily(self):
        """测试获取 Tushare Daily Mapper"""
        from collect.mapper import MapperFactory
        mapper = MapperFactory.get("tushare_daily", {})
        assert isinstance(mapper, TushareDailyMapper)
