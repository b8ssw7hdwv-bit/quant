"""Reader 模块测试用例"""
import pytest
from unittest.mock import Mock, MagicMock, patch, PropertyMock
from datetime import date
import pandas as pd
import os
import tempfile
import sys

sys.modules['baostock'] = Mock()
sys.modules['tushare'] = Mock()

from collect.reader.base import BaseReader, ReaderFactory
from collect.context import ExecutionContext, ReaderStepContext


class MockReader(BaseReader):
    """用于测试的 Mock Reader"""

    def __init__(self, config: dict):
        super().__init__("test_source", "test_type", config)
        self.read_count = 0

    def read(self, exec_ctx: ExecutionContext) -> None:
        self.read_count += 1
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return


class TestBaseReader:
    """BaseReader 测试"""

    @pytest.fixture
    def config(self):
        """配置"""
        return {
            "source": "test",
            "type": "test_type",
            "mock_mode": True,
            "mock_data_dir": "/tmp/mock"
        }

    @pytest.fixture
    def reader(self, config):
        """创建 BaseReader 实例"""
        return MockReader(config)

    def test_init(self, reader):
        """测试初始化"""
        assert reader.source == "test_source"
        assert reader.reader_type == "test_type"
        assert reader.mock_mode is True
        assert reader.mock_data_dir == "/tmp/mock"

    def test_init_defaults(self):
        """测试默认初始化"""
        reader = MockReader({})
        assert reader.mock_mode is False
        assert reader.mock_data_dir == "data/input/daily"


class TestBaostockReader:
    """BaostockReader 测试"""

    @pytest.fixture
    def BaostockReader(self):
        """延迟导入"""
        from collect.reader.baostock.reader import BaostockReader
        return BaostockReader

    @pytest.fixture
    def config(self):
        """配置"""
        return {
            "source": "baostock",
            "type": "daily_stock",
            "mock_mode": True,
            "mock_data_dir": "data/input/daily"
        }

    @pytest.fixture
    def reader(self, BaostockReader, config):
        """创建 BaostockReader 实例"""
        return BaostockReader("baostock", "daily_stock", config)

    def test_init(self, reader):
        """测试初始化"""
        assert reader.source == "baostock"
        assert reader.reader_type == "daily_stock"
        assert reader.mock_mode is True

    @pytest.fixture
    def mock_exec_ctx(self):
        """Mock ExecutionContext"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_reader_step_ctx = Mock(spec=ReaderStepContext)
        mock_ctx.begin_step.return_value = mock_reader_step_ctx
        return mock_ctx, mock_reader_step_ctx

    def test_read_success(self, reader, mock_exec_ctx):
        """测试读取成功"""
        mock_ctx, mock_reader_step_ctx = mock_exec_ctx
        mock_reader_step_ctx.get_step_info.return_value = Mock(
            code="600000.SH",
            period="D",
            freq=None,
            timeline_date=date.today(),
            timeline_start=date.today(),
            timeline_end=date.today()
        )

        reader.read(mock_ctx)
        mock_ctx.begin_step.assert_called_once()

    def test_read_no_pending(self, reader):
        """测试无待处理步骤"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_ctx.begin_step.return_value = None

        reader.read(mock_ctx)
        mock_ctx.begin_step.assert_called_once()

    def test_build_params_with_code(self, reader):
        """测试构建参数 - 带代码"""
        step_info = Mock()
        step_info.code = "600000.SH"
        step_info.period = "D"
        step_info.freq = None
        step_info.timeline_date = date.today()
        step_info.timeline_start = date.today()
        step_info.timeline_end = date.today()

        params = reader._build_params(step_info)
        assert params["code"] == "600000.SH"
        assert params["period"] == "D"

    def test_build_params_with_freq(self, reader):
        """测试构建参数 - 带频率"""
        step_info = Mock()
        step_info.code = "600000.SH"
        step_info.period = None
        step_info.freq = 5
        step_info.timeline_date = date.today()
        step_info.timeline_start = date.today()
        step_info.timeline_end = date.today()

        params = reader._build_params(step_info)
        assert params["code"] == "600000.SH"
        assert params["freq"] == 5

    def test_read_from_mock_empty_dir(self, reader):
        """测试从不存在的目录读取"""
        reader.mock_data_dir = "/nonexistent"
        # 创建 mock 的 plan_info
        mock_plan_info = Mock()
        mock_plan_info.business_type = "行情"
        mock_plan_info.matching_strategy = "timeline"
        mock_plan_info.timeline_cut_strategy = "day"
        with pytest.raises(FileNotFoundError):
            reader._read_from_mock({}, mock_plan_info)


class TestTushareReader:
    """TushareReader 测试"""

    @pytest.fixture
    def TushareReader(self):
        """延迟导入"""
        from collect.reader.tushare.reader import TushareReader
        return TushareReader

    @pytest.fixture
    def config(self):
        """配置"""
        return {
            "source": "tushare",
            "type": "daily_stock",
            "mock_mode": True,
            "mock_data_dir": "data/input/daily",
            "token": "test_token"
        }

    @pytest.fixture
    def reader(self, TushareReader, config):
        """创建 TushareReader 实例"""
        return TushareReader("tushare", "daily_stock", config)

    def test_init(self, reader):
        """测试初始化"""
        assert reader.source == "tushare"
        assert reader.reader_type == "daily_stock"
        assert reader.mock_mode is True

    @pytest.fixture
    def mock_exec_ctx(self):
        """Mock ExecutionContext"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_reader_step_ctx = Mock(spec=ReaderStepContext)
        mock_ctx.begin_step.return_value = mock_reader_step_ctx
        return mock_ctx, mock_reader_step_ctx

    def test_read_success(self, reader, mock_exec_ctx):
        """测试读取成功"""
        mock_ctx, mock_reader_step_ctx = mock_exec_ctx
        mock_reader_step_ctx.get_step_info.return_value = Mock(
            code="600000.SH",
            period="D",
            freq=None,
            timeline_date=date.today(),
            timeline_start=date.today(),
            timeline_end=date.today()
        )

        reader.read(mock_ctx)
        mock_ctx.begin_step.assert_called_once()

    def test_read_no_pending(self, reader):
        """测试无待处理步骤"""
        mock_ctx = Mock(spec=ExecutionContext)
        mock_ctx.begin_step.return_value = None

        reader.read(mock_ctx)
        mock_ctx.begin_step.assert_called_once()

    def test_build_params(self, reader):
        """测试构建参数"""
        step_info = Mock()
        step_info.code = "600000.SH"
        step_info.period = "D"
        step_info.freq = None
        step_info.timeline_date = date.today()
        step_info.timeline_start = date.today()
        step_info.timeline_end = date.today()

        params = reader._build_params(step_info)
        assert params["code"] == "600000.SH"

    def test_read_from_mock(self, reader):
        """测试从mock读取"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("date,code,open,high,low,close\n")
            f.write("2024-01-01,sh.600000,10.0,10.5,9.5,10.2\n")
            temp_path = f.name

        reader.mock_data_dir = temp_path
        # 创建 mock 的 plan_info
        mock_plan_info = Mock()
        mock_plan_info.business_type = "行情"
        mock_plan_info.matching_strategy = "timeline"
        mock_plan_info.timeline_cut_strategy = "day"
        result = reader._read_from_mock({}, mock_plan_info)
        os.unlink(temp_path)
        assert not result.empty


class TestReaderFactory:
    """ReaderFactory 测试"""

    def test_get_baostock(self):
        """测试获取 Baostock Reader"""
        from collect.reader.baostock.reader import BaostockReader
        reader = ReaderFactory.get("baostock", "daily_stock", {"type": "daily_stock"})
        assert isinstance(reader, BaostockReader)

    def test_get_tushare(self):
        """测试获取 Tushare Reader"""
        from collect.reader.tushare.reader import TushareReader
        reader = ReaderFactory.get("tushare", "daily_stock", {"type": "daily_stock"})
        assert isinstance(reader, TushareReader)
