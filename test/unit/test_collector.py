"""Collector 模块测试用例"""
import pytest
from unittest.mock import Mock, MagicMock, patch, PropertyMock
from datetime import date
import pandas as pd
import os
import tempfile

from collect.collector import Collector, CollectorFactory
from collect.context import ExecutionContext, PlanInfo, StepInfo
from collect.database import Database, PlanDao, StepDao


class TestCollector:
    """Collector 测试"""

    @pytest.fixture
    def mock_config(self):
        """配置"""
        return {
            "name": "test_collector",
            "mode": "sync",
            "work_dir": "/tmp/test_work",
            "strategy": {
                "matching": "timeline",
                "code_pattern": "*",
                "trade_date_pattern": "today",
                "timeline_cut": "day",
                "business_type": "行情"
            },
            "reader": {
                "source": "baostock",
                "type": "daily_stock",
                "mock_mode": True,
                "mock_data_dir": "/tmp/mock"
            },
            "mapper": {
                "type": "baostock_daily"
            },
            "writer": {
                "type": "pg",
                "table_name": "test_table"
            },
            "database": {
                "host": "localhost",
                "port": 5432,
                "database": "test",
                "user": "test",
                "password": "test"
            }
        }

    @pytest.fixture
    def collector(self, mock_config):
        """创建 Collector 实例"""
        return Collector(mock_config)

    def test_init(self, collector, mock_config):
        """测试初始化"""
        assert collector.task_name == "test_collector"
        assert collector.mode == "sync"
        assert collector.work_dir_root == "/tmp/test_work"

    def test_get_work_dir(self, collector):
        """测试获取工作目录"""
        work_dir = collector._get_work_dir()
        assert "test_collector" in work_dir
        assert "baostock" in work_dir


class TestCollectorFactory:
    """CollectorFactory 测试"""

    def test_create(self):
        """测试创建 Collector"""
        config = {
            "name": "test",
            "mode": "sync",
            "reader": {"source": "baostock", "type": "daily_stock"},
            "mapper": {"type": "baostock_daily"},
            "writer": {"type": "pg"},
            "database": {"host": "localhost", "port": 5432, "database": "test", "user": "test", "password": ""}
        }
        collector = CollectorFactory.create(config)
        assert isinstance(collector, Collector)


class TestDatePattern:
    """日期模式解析测试"""

    @pytest.fixture
    def collector(self):
        """创建 Collector 实例"""
        config = {
            "name": "test",
            "mode": "sync",
            "strategy": {},
            "reader": {"source": "baostock"},
            "mapper": {"type": "baostock_daily"},
            "writer": {"type": "pg"},
            "database": {}
        }
        return Collector(config)

    def test_parse_today(self, collector):
        """测试解析 today"""
        start, end = collector._parse_date_pattern("today")
        assert start == end

    def test_parse_range(self, collector):
        """测试解析范围日期"""
        start, end = collector._parse_date_pattern("20240101~20241231")
        assert start.year == 2024
        assert start.month == 1
        assert start.day == 1
        assert end.year == 2024
        assert end.month == 12
        assert end.day == 31

    def test_parse_toyear_today(self, collector):
        """测试解析 toyear~today"""
        start, end = collector._parse_date_pattern("toyear~today")
        assert start.year == date.today().year
        assert start.month == 1
        assert start.day == 1

    def test_parse_toyear_today_minus_1(self, collector):
        """测试解析 toyear~today-1"""
        start, end = collector._parse_date_pattern("toyear~today-1")
        assert start.year == date.today().year
        assert start.month == 1
        assert start.day == 1
        assert end < date.today()

    def test_parse_single_date(self, collector):
        """测试解析单日"""
        start, end = collector._parse_date_pattern("20240101")
        assert start == end
        assert start.year == 2024


class TestCodePattern:
    """代码模式解析测试"""

    @pytest.fixture
    def collector(self):
        """创建 Collector 实例"""
        config = {
            "name": "test",
            "mode": "sync",
            "strategy": {},
            "reader": {"source": "baostock"},
            "mapper": {"type": "baostock_daily"},
            "writer": {"type": "pg"},
            "database": {}
        }
        return Collector(config)

    def test_resolve_asterisk(self, collector):
        """测试解析 *"""
        codes = collector._resolve_code_pattern("*")
        assert len(codes) > 0

    def test_resolve_specific(self, collector):
        """测试解析特定代码"""
        codes = collector._resolve_code_pattern("600000.SH")
        assert codes == ["600000.SH"]


class TestDateGeneration:
    """日期生成测试"""

    @pytest.fixture
    def collector(self):
        """创建 Collector 实例"""
        config = {
            "name": "test",
            "mode": "sync",
            "strategy": {},
            "reader": {"source": "baostock"},
            "mapper": {"type": "baostock_daily"},
            "writer": {"type": "pg"},
            "database": {}
        }
        return Collector(config)

    def test_generate_day(self, collector):
        """测试生成日期间隔 - day"""
        start = date(2024, 1, 1)
        end = date(2024, 1, 10)
        dates = collector._generate_dates(start, end, "day")
        assert len(dates) == 10

    def test_generate_week(self, collector):
        """测试生成周间隔"""
        start = date(2024, 1, 1)
        end = date(2024, 2, 1)
        dates = collector._generate_dates(start, end, "week")
        assert len(dates) < 35

    def test_generate_month(self, collector):
        """测试生成月间隔"""
        start = date(2024, 1, 1)
        end = date(2024, 12, 31)
        dates = collector._generate_dates(start, end, "month")
        assert len(dates) == 12

    def test_generate_quarter(self, collector):
        """测试生成季度间隔"""
        start = date(2024, 1, 1)
        end = date(2024, 12, 31)
        dates = collector._generate_dates(start, end, "quarter")
        assert len(dates) == 4

    def test_generate_year(self, collector):
        """测试生成年间隔"""
        start = date(2020, 1, 1)
        end = date(2024, 12, 31)
        dates = collector._generate_dates(start, end, "year")
        assert len(dates) == 5


class TestStepGeneration:
    """步骤生成测试"""

    @pytest.fixture
    def collector(self):
        """创建 Collector 实例"""
        config = {
            "name": "test",
            "mode": "sync",
            "strategy": {},
            "reader": {"source": "baostock"},
            "mapper": {"type": "baostock_daily"},
            "writer": {"type": "pg"},
            "database": {}
        }
        return Collector(config)

    @pytest.fixture
    def timeline_plan(self):
        """时间线计划"""
        return PlanInfo(
            id=1,
            name="test",
            source="baostock",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day",
            status="running"
        )

    @pytest.fixture
    def code_plan(self):
        """代码计划"""
        return PlanInfo(
            id=1,
            name="test",
            source="baostock",
            business_type="行情",
            matching_strategy="code",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day",
            status="running"
        )

    def test_generate_timeline_steps(self, collector, timeline_plan):
        """测试生成时间线步骤"""
        steps = collector._generate_timeline_steps(timeline_plan)
        assert len(steps) > 0
        assert "period" in steps[0]

    def test_generate_code_steps_day(self, collector, code_plan):
        """测试生成代码步骤 - day"""
        code_plan.timeline_cut_strategy = "day"
        steps = collector._generate_code_steps(code_plan)
        assert len(steps) > 0
        assert "code" in steps[0]
        assert "period" in steps[0]

    def test_generate_code_steps_min(self, collector, code_plan):
        """测试生成代码步骤 - 分钟"""
        code_plan.timeline_cut_strategy = "5m"
        steps = collector._generate_code_steps(code_plan)
        assert len(steps) > 0
        assert "freq" in steps[0]
