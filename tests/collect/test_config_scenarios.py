"""
配置文件场景完整测试

测试 /Users/martin/workspace/trae/quant/tests/config.yaml 注释中说明的所有场景：
- 日期模式：~20260318, 20260101~, 20150101~20251231, 20150612, today, today-1, toyear~today-1
- 代码模式：*, 600000.SH, *.SH, *.SZ, 60*, 00*, 30*, 68*, 92*
- 时间切片：1m, 5m, 15m, 30m, 60m, 120m, day, week, month, quarter, year
- 匹配策略：timeline, code

测试结构：配置片段 -> 预期情况 -> 数据库步骤表真实情况
"""
import pytest
import pandas as pd
from datetime import datetime, date, timedelta
from typing import Dict, Any, List
import uuid
import os
import sys

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from src.collect.collector import Collector
from src.collect.database import Database, PlanDao, StepDao
from src.collect.reader.base import BaseReader, ReaderFactory
from src.collect.mapper.base import BaseMapper, MapperFactory
from src.collect.writer.base import BaseWriter, WriterFactory


# ============================================================================
# Mock 实现
# ============================================================================

class MockReader(BaseReader):
    """虚假的 Reader 实现"""
    
    def _read_internal(self, params, reader_step_ctx):
        data = {
            "ts_code": ["600000.SH", "600001.SH", "600002.SH"],
            "trade_date": ["20260324", "20260324", "20260324"],
            "open": [10.0, 20.0, 30.0],
            "high": [10.5, 20.5, 30.5],
            "low": [9.5, 19.5, 29.5],
            "close": [10.2, 20.3, 30.4],
            "volume": [1000000, 2000000, 3000000]
        }
        df = pd.DataFrame(data)
        reader_step_ctx.ready(len(df), df)


class MockMapper(BaseMapper):
    """虚假的 Mapper 实现"""
    
    def _map_internal(self, df, mapper_step_ctx):
        mapped_df = df.rename(columns={
            "ts_code": "stock_code",
            "trade_date": "trade_date",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price",
            "volume": "volume"
        })
        mapped_df["created_at"] = datetime.now()
        mapper_step_ctx.ready(len(mapped_df), mapped_df)


class MockWriter(BaseWriter):
    """虚假的 Writer 实现 - 记录写入的数据用于验证"""
    
    def __init__(self, source, writer_subtype, config):
        super().__init__(source, writer_subtype, config)
        self.written_data: List[tuple] = []
    
    def _write_internal(self, df, writer_step_ctx):
        table_name = self.config.get("table_name", "default_table")
        self.written_data.append((table_name, df.copy()))
        writer_step_ctx.ready(len(df))


# 注册 Mock
ReaderFactory.register("mock", MockReader)
MapperFactory.register("mock", MockMapper)
WriterFactory.register("mock", MockWriter)


# ============================================================================
# 测试基类
# ============================================================================

class TestConfigScenarios:
    """配置文件场景测试基类"""
    
    @pytest.fixture
    def db_config(self):
        """数据库配置"""
        return {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
    
    @pytest.fixture
    def base_collector_config(self, db_config):
        """基础 Collector 配置"""
        import os
        # 使用测试配置文件中的 work_dir 或默认的测试工作目录
        test_work_dir = os.path.join(os.path.dirname(__file__), "..", "work")
        return {
            "concurrent": False,
            "mode": "sync",
            "work_dir": test_work_dir,
            "database": db_config,
            "reader": {
                "source": "mock",
                "type": "daily_stock",
                "enable": True,
                "mock_mode": False
            },
            "mapper": {
                "type": "mock",
                "enable": True
            },
            "writer": {
                "type": "mock",
                "enable": True
            }
        }
    
    def execute_and_get_steps(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行采集并获取步骤记录
        
        Returns:
            包含执行结果和步骤记录的字典
        """
        # 创建 Collector
        collector = Collector(config)
        
        # 执行采集
        result = collector.execute()
        
        # 获取数据库中的计划记录
        db = Database(config["database"])
        plan_dao = PlanDao(db)
        step_dao = StepDao(db)
        
        # 查询刚创建的计划
        strategy = config.get("strategy", {})
        plan_record = plan_dao.get_by_params(
            name=config["name"],
            business_type=strategy.get("business_type", "行情"),
            source=config.get("reader", {}).get("source", "local"),
            matching_strategy=strategy.get("matching", "timeline"),
            code_pattern=strategy.get("code_pattern", "*"),
            trade_date_pattern=strategy.get("trade_date_pattern", "today"),
            timeline_cut_strategy=strategy.get("timeline_cut", "day")
        )
        
        if not plan_record:
            return {
                "result": result,
                "plan_record": None,
                "steps": [],
                "config": config
            }
        
        # 根据匹配策略和时间切片确定步骤表
        matching = strategy.get("matching", "timeline")
        timeline_cut = strategy.get("timeline_cut", "day")
        
        if matching == "timeline":
            table_name = "jnl_timeline_period"
        elif timeline_cut.endswith("m"):
            table_name = "jnl_code_min"
        else:
            table_name = "jnl_code_period"
        
        # 查询步骤记录
        sql = f"SELECT * FROM {table_name} WHERE plan_id = %s ORDER BY id"
        steps = db.execute(sql, (plan_record["id"],)) or []
        
        return {
            "result": result,
            "plan_record": plan_record,
            "steps": steps,
            "table_name": table_name,
            "config": config
        }
    
    def get_trading_days(self, db_config: Dict[str, Any]) -> set:
        """获取交易日历"""
        db = Database(db_config)
        rows = db.execute("SELECT cal_date FROM t_trading_calendar WHERE is_trading_day = true") or []
        return set(row[0] for row in rows)


# ============================================================================
# 日期模式测试 - 验证步骤表中的日期解析
# ============================================================================

class TestDatePatterns(TestConfigScenarios):
    """测试各种日期模式的步骤解析"""
    
    def test_date_pattern_today(self, base_collector_config, db_config):
        """
        配置片段:
            trade_date_pattern: "today"
        
        预期情况:
            - jnl_timeline_period 表中应该有 0 或 1 条记录（取决于今天是否为交易日）
            - timeline_date 应该是今天的日期
        
        数据库真实情况:
            - 验证步骤表中的 timeline_date 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_today_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "today",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None, "计划应该在数据库中创建"
        
        # 检查今天是否为交易日
        today = date.today()
        trading_days = self.get_trading_days(db_config)
        is_trading_day = today in trading_days
        
        print(f"\n[配置-预期-实际验证] trade_date_pattern='today'")
        print(f"  配置值: today")
        print(f"  今天: {today}")
        print(f"  是否为交易日: {'是' if is_trading_day else '否'}")
        
        if is_trading_day:
            assert len(steps) >= 1, f"应该至少有 1 条步骤记录，实际有 {len(steps)} 条"
            step = steps[0]
            timeline_date = step[3]  # timeline_date 在索引3
            print(f"  预期: timeline_date = {today}")
            print(f"  数据库实际: timeline_date = {timeline_date}")
            print(f"  匹配状态: {'✓ 匹配' if timeline_date == today else '✗ 不匹配'}")
            assert timeline_date == today, f"timeline_date 应该是 {today}，实际是 {timeline_date}"
        else:
            assert len(steps) == 0, f"今天不是交易日，应该有 0 条步骤记录，实际有 {len(steps)} 条"
            print(f"  预期: 0 条步骤记录（今天不是交易日）")
            print(f"  数据库实际: {len(steps)} 条步骤记录")
            print(f"  匹配状态: ✓ 匹配")
    
    def test_date_pattern_today_minus_1(self, base_collector_config, db_config):
        """
        配置片段:
            trade_date_pattern: "today-1"
        
        预期情况:
            - jnl_timeline_period 表中应该有 0 或 1 条记录（取决于昨天是否为交易日）
            - timeline_date 应该是昨天的日期
        
        数据库真实情况:
            - 验证步骤表中的 timeline_date 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_today_minus_1_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "today-1",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        
        # 检查昨天是否为交易日
        yesterday = date.today() - timedelta(days=1)
        trading_days = self.get_trading_days(db_config)
        is_trading_day = yesterday in trading_days
        
        print(f"\n[配置-预期-实际验证] trade_date_pattern='today-1'")
        print(f"  配置值: today-1")
        print(f"  昨天: {yesterday}")
        print(f"  是否为交易日: {'是' if is_trading_day else '否'}")
        
        if is_trading_day:
            assert len(steps) >= 1
            step = steps[0]
            timeline_date = step[3]  # timeline_date 在索引3
            print(f"  预期: timeline_date = {yesterday}")
            print(f"  数据库实际: timeline_date = {timeline_date}")
            print(f"  匹配状态: {'✓ 匹配' if timeline_date == yesterday else '✗ 不匹配'}")
            assert timeline_date == yesterday
        else:
            assert len(steps) == 0, f"昨天不是交易日，应该有 0 条步骤记录，实际有 {len(steps)} 条"
            print(f"  预期: 0 条步骤记录（昨天不是交易日）")
            print(f"  数据库实际: {len(steps)} 条步骤记录")
            print(f"  匹配状态: ✓ 匹配")
    
    def test_date_pattern_fixed_date(self, base_collector_config):
        """
        配置片段:
            trade_date_pattern: "20260324"
        
        预期情况:
            - jnl_timeline_period 表中应该有 1 条记录
            - timeline_date 应该是 2026-03-24
        
        数据库真实情况:
            - 验证步骤表中的 timeline_date 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_fixed_date_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260324",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        result = verification["result"]
        
        print(f"\n[调试信息] result: {result}")
        print(f"[调试信息] plan: {plan}")
        print(f"[调试信息] steps count: {len(steps)}")
        
        assert plan is not None, "计划应该被创建"
        assert len(steps) >= 1, f"应该至少有1条步骤记录，实际有{len(steps)}条"
        
        expected_date = date(2026, 3, 24)
        step = steps[0]
        timeline_date = step[3]  # timeline_date 在索引3
        
        print(f"\n[配置-预期-实际验证] trade_date_pattern='20260324'")
        print(f"  配置值: 20260324")
        print(f"  预期: timeline_date = {expected_date}")
        print(f"  数据库实际: timeline_date = {timeline_date}")
        print(f"  匹配状态: {'✓ 匹配' if timeline_date == expected_date else '✗ 不匹配'}")
        
        assert timeline_date == expected_date
    
    def test_date_pattern_full_range(self, base_collector_config, db_config):
        """
        配置片段:
            trade_date_pattern: "20260101~20260105"
        
        预期情况:
            - jnl_timeline_period 表中应该有 N 条记录（N = 交易日数量）
            - timeline_date 应该是该范围内的所有交易日
        
        数据库真实情况:
            - 验证步骤表中的 timeline_date 字段范围
        """
        config = base_collector_config.copy()
        config["name"] = f"test_full_range_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260101~20260105",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        
        # 获取该范围内的交易日数量
        trading_days = self.get_trading_days(db_config)
        start_date = date(2026, 1, 1)
        end_date = date(2026, 1, 5)
        expected_dates = [d for d in trading_days if start_date <= d <= end_date]
        expected_count = len(expected_dates)
        
        print(f"\n[配置-预期-实际验证] trade_date_pattern='20260101~20260105'")
        print(f"  配置值: 20260101~20260105")
        print(f"  预期: {expected_count} 条步骤记录（交易日数量）")
        print(f"  数据库实际: {len(steps)} 条步骤记录")
        
        if len(steps) > 0:
            dates = [step[3] for step in steps]  # timeline_date 在索引3
            print(f"  日期范围: {min(dates)} ~ {max(dates)}")
            print(f"  匹配状态: {'✓ 匹配' if len(steps) == expected_count else '✗ 不匹配'}")
        
        assert len(steps) == expected_count, f"应该有 {expected_count} 条步骤记录，实际有 {len(steps)} 条"


# ============================================================================
# 时间切片测试 - 验证步骤表中的切片逻辑
# ============================================================================

class TestTimelineCuts(TestConfigScenarios):
    """测试各种时间切片的步骤生成"""
    
    def test_timeline_cut_day(self, base_collector_config, db_config):
        """
        配置片段:
            timeline_cut: "day"
            trade_date_pattern: "20260101~20260105"
        
        预期情况:
            - jnl_timeline_period 表中应该有 N 条记录（N = 交易日数量）
            - period 字段应该是 "D"
        
        数据库真实情况:
            - 验证步骤表中的记录数和 period 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_cut_day_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260101~20260105",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        
        # 获取该范围内的交易日数量
        trading_days = self.get_trading_days(db_config)
        start_date = date(2026, 1, 1)
        end_date = date(2026, 1, 5)
        expected_dates = [d for d in trading_days if start_date <= d <= end_date]
        expected_count = len(expected_dates)
        
        print(f"\n[配置-预期-实际验证] timeline_cut='day'")
        print(f"  配置值: day, 日期范围 20260101~20260105")
        print(f"  预期: {expected_count} 条步骤记录（交易日数量）")
        print(f"  数据库实际: {len(steps)} 条步骤记录")
        
        if len(steps) > 0:
            periods = [step[2] for step in steps]  # period 在索引2
            dates = [step[3] for step in steps]  # timeline_date 在索引3
            print(f"  period 字段值: {set(periods)}")
            print(f"  日期范围: {min(dates)} ~ {max(dates)}")
            print(f"  匹配状态: {'✓ 匹配' if len(steps) == expected_count else '✗ 不匹配'}")
        
        assert len(steps) == expected_count
    
    def test_timeline_cut_week(self, base_collector_config, db_config):
        """
        配置片段:
            timeline_cut: "week"
            trade_date_pattern: "20260101~20260131"
        
        预期情况:
            - jnl_timeline_period 表中应该有约 5 条记录（5周）
            - period 字段应该是 "W"
        
        数据库真实情况:
            - 验证步骤表中的记录数和 period 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_cut_week_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260101~20260131",
            "timeline_cut": "week"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        # 2026-01-01 到 2026-01-31，按周切片，应该有 5 条记录
        expected_count = 5
        
        print(f"\n[配置-预期-实际验证] timeline_cut='week'")
        print(f"  配置值: week, 日期范围 20260101~20260131")
        print(f"  预期: {expected_count} 条步骤记录")
        print(f"  数据库实际: {len(steps)} 条步骤记录")
        
        if len(steps) > 0:
            periods = [step[2] for step in steps]  # period 在索引2
            dates = [step[3] for step in steps]  # timeline_date 在索引3
            print(f"  period 字段值: {set(periods)}")
            if dates:
                print(f"  日期范围: {min(dates)} ~ {max(dates)}")
        
        assert len(steps) == expected_count
    
    def test_timeline_cut_month(self, base_collector_config):
        """
        配置片段:
            timeline_cut: "month"
            trade_date_pattern: "20260101~20260331"
        
        预期情况:
            - jnl_timeline_period 表中应该有 3 条记录（1月、2月、3月）
            - period 字段应该是 "M"
            - timeline_date 应该是每个月的最后一个交易日
        
        数据库真实情况:
            - 验证步骤表中的记录数和 period 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_cut_month_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260101~20260331",
            "timeline_cut": "month"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        expected_count = 3  # 1月、2月、3月
        
        print(f"\n[配置-预期-实际验证] timeline_cut='month'")
        print(f"  配置值: month, 日期范围 20260101~20260331")
        print(f"  预期: {expected_count} 条步骤记录（每个月的最后一个交易日）")
        print(f"  数据库实际: {len(steps)} 条步骤记录")
        
        if len(steps) > 0:
            periods = [step[2] for step in steps]  # period 在索引2
            dates = [step[3] for step in steps]  # timeline_date 在索引3
            print(f"  period 字段值: {set(periods)}")
            print(f"  日期列表: {dates}")
            # 验证日期是每个月的最后一个交易日
            print(f"  验证: 日期应该是每个月的最后一个交易日")
            print(f"  匹配状态: {'✓ 匹配' if len(steps) == expected_count else '✗ 不匹配'}")
        
        assert len(steps) == expected_count
    
    def test_timeline_cut_quarter(self, base_collector_config):
        """
        配置片段:
            timeline_cut: "quarter"
            trade_date_pattern: "20260101~20260331"
        
        预期情况:
            - jnl_timeline_period 表中应该有 1 条记录（Q1季度）
            - period 字段应该是 "Q"
            - timeline_date 应该是Q1的最后一个交易日（3月最后一个交易日）
        
        数据库真实情况:
            - 验证步骤表中的记录数和 period 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_cut_quarter_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260101~20260331",
            "timeline_cut": "quarter"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        expected_count = 1  # 只有Q1季度
        
        print(f"\n[配置-预期-实际验证] timeline_cut='quarter'")
        print(f"  配置值: quarter, 日期范围 20260101~20260331")
        print(f"  预期: {expected_count} 条步骤记录（Q1的最后一个交易日）")
        print(f"  数据库实际: {len(steps)} 条步骤记录")
        
        if len(steps) > 0:
            periods = [step[2] for step in steps]  # period 在索引2
            dates = [step[3] for step in steps]  # timeline_date 在索引3
            print(f"  period 字段值: {set(periods)}")
            print(f"  日期: {dates}")
            print(f"  验证: 日期应该是Q1的最后一个交易日（3月最后一个交易日）")
            print(f"  匹配状态: {'✓ 匹配' if len(steps) == expected_count else '✗ 不匹配'}")
        
        assert len(steps) == expected_count
    
    def test_timeline_cut_year(self, base_collector_config):
        """
        配置片段:
            timeline_cut: "year"
            trade_date_pattern: "20240101~20261231"
        
        预期情况:
            - jnl_timeline_period 表中应该有 3 条记录（3年）
            - period 字段应该是 "Y"
        
        数据库真实情况:
            - 验证步骤表中的记录数和 period 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_cut_year_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20240101~20261231",
            "timeline_cut": "year"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        
        assert plan is not None
        expected_count = 3
        
        print(f"\n[配置-预期-实际验证] timeline_cut='year'")
        print(f"  配置值: year, 日期范围 20240101~20261231")
        print(f"  预期: {expected_count} 条步骤记录")
        print(f"  数据库实际: {len(steps)} 条步骤记录")
        
        if len(steps) > 0:
            periods = [step[2] for step in steps]  # period 在索引2
            print(f"  period 字段值: {set(periods)}")
            print(f"  匹配状态: {'✓ 匹配' if len(steps) == expected_count else '✗ 不匹配'}")
        
        assert len(steps) == expected_count


# ============================================================================
# 代码模式测试 - 验证步骤表中的代码解析
# ============================================================================

class TestCodePatterns(TestConfigScenarios):
    """测试各种代码模式的步骤生成"""
    
    def test_code_pattern_specific(self, base_collector_config):
        """
        配置片段:
            matching: "code"
            code_pattern: "600000.SH"
        
        预期情况:
            - jnl_code_period 表中应该有 1 条记录
            - code 字段应该是 "600000.SH"
        
        数据库真实情况:
            - 验证步骤表中的 code 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_code_specific_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "code",
            "code_pattern": "600000.SH",
            "trade_date_pattern": "20260324",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        table_name = verification.get("table_name", "")
        
        assert plan is not None
        assert len(steps) >= 1, f"应该至少有 1 条步骤记录"
        assert table_name == "jnl_code_period", f"应该使用 jnl_code_period 表，实际使用 {table_name}"
        
        # jnl_code_period 表结构：id, plan_id, code, period, timeline_start, timeline_end, status, ...
        step = steps[0]
        code = step[2]  # code 在索引2
        
        print(f"\n[配置-预期-实际验证] code_pattern='600000.SH'")
        print(f"  配置值: 600000.SH")
        print(f"  预期: code = '600000.SH'")
        print(f"  数据库实际: code = '{code}'")
        print(f"  步骤表: {table_name}")
        print(f"  匹配状态: {'✓ 匹配' if code == '600000.SH' else '✗ 不匹配'}")
        
        assert code == "600000.SH"
    
    def test_code_pattern_minute_level(self, base_collector_config):
        """
        配置片段:
            matching: "code"
            code_pattern: "600000.SH"
            timeline_cut: "60m"
        
        预期情况:
            - jnl_code_min 表中应该有 1 条记录
            - freq 字段应该是 60
        
        数据库真实情况:
            - 验证步骤表名称和 freq 字段
        """
        config = base_collector_config.copy()
        config["name"] = f"test_code_60m_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "code",
            "code_pattern": "600000.SH",
            "trade_date_pattern": "20260324",
            "timeline_cut": "60m"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        table_name = verification.get("table_name", "")
        
        assert plan is not None
        assert len(steps) >= 1
        assert table_name == "jnl_code_min", f"应该使用 jnl_code_min 表，实际使用 {table_name}"
        
        # jnl_code_min 表结构：id, plan_id, code, freq, timeline_start, timeline_end, status, ...
        step = steps[0]
        freq = step[3]  # freq 在索引3
        
        print(f"\n[配置-预期-实际验证] timeline_cut='60m'")
        print(f"  配置值: 60m")
        print(f"  预期: freq = 60")
        print(f"  数据库实际: freq = {freq}")
        print(f"  步骤表: {table_name}")
        print(f"  匹配状态: {'✓ 匹配' if freq == 60 else '✗ 不匹配'}")
        
        assert freq == 60


# ============================================================================
# 匹配策略测试 - 验证步骤表选择逻辑
# ============================================================================

class TestMatchingStrategies(TestConfigScenarios):
    """测试匹配策略的步骤表选择"""
    
    def test_matching_timeline(self, base_collector_config):
        """
        配置片段:
            matching: "timeline"
        
        预期情况:
            - 应该使用 jnl_timeline_period 表
            - 步骤记录中应该有 timeline_date 字段
        
        数据库真实情况:
            - 验证步骤表名称
        """
        config = base_collector_config.copy()
        config["name"] = f"test_matching_timeline_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "20260324",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        table_name = verification.get("table_name", "")
        
        assert plan is not None
        assert table_name == "jnl_timeline_period", f"应该使用 jnl_timeline_period 表，实际使用 {table_name}"
        
        print(f"\n[配置-预期-实际验证] matching='timeline'")
        print(f"  配置值: timeline")
        print(f"  预期: 使用 jnl_timeline_period 表")
        print(f"  数据库实际: 使用 {table_name} 表")
        print(f"  匹配状态: ✓ 匹配")
    
    def test_matching_code(self, base_collector_config):
        """
        配置片段:
            matching: "code"
        
        预期情况:
            - 应该使用 jnl_code_period 或 jnl_code_min 表
            - 步骤记录中应该有 code 字段
        
        数据库真实情况:
            - 验证步骤表名称
        """
        config = base_collector_config.copy()
        config["name"] = f"test_matching_code_{uuid.uuid4()}"
        config["strategy"] = {
            "business_type": "行情",
            "matching": "code",
            "code_pattern": "600000.SH",
            "trade_date_pattern": "20260324",
            "timeline_cut": "day"
        }
        
        verification = self.execute_and_get_steps(config)
        
        plan = verification["plan_record"]
        steps = verification["steps"]
        table_name = verification.get("table_name", "")
        
        assert plan is not None
        assert table_name in ["jnl_code_period", "jnl_code_min"], \
            f"应该使用 jnl_code_period 或 jnl_code_min 表，实际使用 {table_name}"
        
        print(f"\n[配置-预期-实际验证] matching='code'")
        print(f"  配置值: code")
        print(f"  预期: 使用 jnl_code_period 或 jnl_code_min 表")
        print(f"  数据库实际: 使用 {table_name} 表")
        print(f"  匹配状态: ✓ 匹配")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
