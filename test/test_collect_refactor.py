"""
采集模块单元测试

测试覆盖：
- 数据库连接池
- 上下文管理
- Reader/Mapper/Writer 基类
- 数据验证器
"""
import pytest
import pandas as pd
from datetime import date, datetime
from unittest.mock import Mock, MagicMock, patch
import os
import sys

# 添加 src 到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from collect.database import Database, PlanDao, StepDao, DbConfig
from collect.context import (
    ExecutionContext, PlanInfo, StepInfo,
    ReaderStepContext, MapperStepContext, WriterStepContext,
    _InternalStepContext
)
from collect.exceptions import (
    DataFetchError, DataValidationError, 
    DatabaseConnectionError, ContextError
)
from collect.validator import (
    DataValidator, ValidationRule, ValidationResult,
    NotNullRule, RangeRule, UniqueRule,
    DailyBarValidator
)
from collect.reader.base import RateLimiter, RetryConfig, BaseReader
from collect.mapper.base import FieldMapping, BaseMapper
from collect.writer.base import WriteMode


# ============================================================================
# 数据库测试
# ============================================================================

class TestDatabase:
    """数据库连接池测试"""
    
    def test_db_config_from_dict(self):
        """测试从字典创建配置"""
        data = {
            "host": "testhost",
            "port": 5433,
            "database": "testdb",
            "user": "testuser",
            "password": "testpass"
        }
        config = DbConfig.from_dict(data)
        
        assert config.host == "testhost"
        assert config.port == 5433
        assert config.database == "testdb"
    
    def test_db_config_default_values(self):
        """测试默认值"""
        config = DbConfig()
        
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.database == "quant"
        assert config.pool_min == 1
        assert config.pool_max == 10


class TestPlanDao:
    """PlanDao 测试"""
    
    @pytest.fixture
    def mock_db(self):
        """模拟数据库"""
        with patch('collect.database.Database') as MockDB:
            db = MockDB.return_value
            yield db
    
    def test_get_by_params(self, mock_db):
        """测试根据参数查询"""
        mock_db.execute_one.return_value = {
            "id": 1,
            "name": "test_plan",
            "status": "initializing"
        }
        
        dao = PlanDao(mock_db)
        result = dao.get_by_params(
            name="test_plan",
            business_type="行情",
            source="baostock",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        
        assert result is not None
        assert result["id"] == 1


# ============================================================================
# 上下文测试
# ============================================================================

class TestPlanInfo:
    """PlanInfo 测试"""
    
    def test_is_timeline_mode(self):
        """测试时间线模式判断"""
        plan = PlanInfo(
            id=1,
            name="test",
            source="baostock",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        
        assert plan.is_timeline_mode()
        assert not plan.is_code_mode()
    
    def test_is_code_mode(self):
        """测试代码模式判断"""
        plan = PlanInfo(
            id=1,
            name="test",
            source="baostock",
            business_type="行情",
            matching_strategy="code",
            code_pattern="*",
            trade_date_pattern="20250101~today",
            timeline_cut_strategy="day"
        )
        
        assert plan.is_code_mode()
        assert not plan.is_timeline_mode()


class TestStepInfo:
    """StepInfo 测试"""
    
    def test_get_step_description_timeline(self):
        """测试时间线步骤描述"""
        step = StepInfo(
            id=1,
            plan_id=1,
            period='D',
            timeline_date=date(2025, 3, 24)
        )
        
        desc = step.get_step_description()
        assert "Date=2025-03-24" in desc
        assert "Period=D" in desc
    
    def test_get_step_description_code(self):
        """测试代码步骤描述"""
        step = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period='D',
            timeline_start=date(2025, 1, 1),
            timeline_end=date(2025, 3, 24)
        )
        
        desc = step.get_step_description()
        assert "Code=600000.SH" in desc
        assert "Period=D" in desc


class TestInternalStepContext:
    """_InternalStepContext 测试"""
    
    @pytest.fixture
    def mock_database(self):
        """模拟数据库"""
        db = Mock(spec=Database)
        return db
    
    @pytest.fixture
    def mock_step_dao(self):
        """模拟 StepDao"""
        dao = Mock(spec=StepDao)
        return dao
    
    @pytest.fixture
    def step_info(self):
        """步骤信息"""
        return StepInfo(
            id=1,
            plan_id=1,
            period='D',
            timeline_date=date(2025, 3, 24)
        )
    
    def test_set_get_data_frame(self, mock_database, mock_step_dao, step_info):
        """测试设置和获取 DataFrame"""
        ctx = _InternalStepContext(step_info, mock_database, mock_step_dao)
        
        df = pd.DataFrame({"a": [1, 2, 3]})
        ctx.set_data_frame(df)
        
        result = ctx.get_data_frame()
        assert len(result) == 3
    
    def test_set_get_mapped_data_frame(self, mock_database, mock_step_dao, step_info):
        """测试设置和获取映射后的 DataFrame"""
        ctx = _InternalStepContext(step_info, mock_database, mock_step_dao)
        
        df = pd.DataFrame({"a": [1, 2, 3]})
        ctx.set_mapped_data_frame(df)
        
        result = ctx.get_mapped_data_frame()
        assert len(result) == 3
        assert 'jnl_plan_id' in result.columns
        assert 'jnl_step_id' in result.columns


# ============================================================================
# 验证器测试
# ============================================================================

class TestNotNullRule:
    """非空验证规则测试"""
    
    def test_pass_no_nulls(self):
        """测试无空值通过"""
        df = pd.DataFrame({
            "a": [1, 2, 3],
            "b": ["x", "y", "z"]
        })
        
        rule = NotNullRule(columns=["a", "b"])
        result = rule.validate(df)
        
        assert result.is_passed()
    
    def test_fail_with_nulls(self):
        """测试有空值失败"""
        df = pd.DataFrame({
            "a": [1, None, 3],
            "b": ["x", "y", None]
        })
        
        rule = NotNullRule(columns=["a", "b"])
        result = rule.validate(df)
        
        assert result.is_failed()
        assert "null values" in result.message


class TestRangeRule:
    """范围验证规则测试"""
    
    def test_pass_in_range(self):
        """测试在范围内通过"""
        df = pd.DataFrame({
            "price": [10.0, 20.0, 30.0]
        })
        
        rule = RangeRule(column="price", min_val=0, max_val=100)
        result = rule.validate(df)
        
        assert result.is_passed()
    
    def test_fail_below_min(self):
        """测试低于最小值失败"""
        df = pd.DataFrame({
            "price": [10.0, -5.0, 30.0]
        })
        
        rule = RangeRule(column="price", min_val=0)
        result = rule.validate(df)
        
        assert result.is_failed()
        assert "below" in result.message
    
    def test_fail_above_max(self):
        """测试超过最大值失败"""
        df = pd.DataFrame({
            "price": [10.0, 200.0, 30.0]
        })
        
        rule = RangeRule(column="price", max_val=100)
        result = rule.validate(df)
        
        assert result.is_failed()
        assert "above" in result.message


class TestUniqueRule:
    """唯一性验证规则测试"""
    
    def test_pass_unique(self):
        """测试唯一通过"""
        df = pd.DataFrame({
            "date": ["2025-01-01", "2025-01-02", "2025-01-03"],
            "code": ["A", "B", "C"]
        })
        
        rule = UniqueRule(columns=["date", "code"])
        result = rule.validate(df)
        
        assert result.is_passed()
    
    def test_fail_duplicates(self):
        """测试重复失败"""
        df = pd.DataFrame({
            "date": ["2025-01-01", "2025-01-01", "2025-01-03"],
            "code": ["A", "A", "C"]
        })
        
        rule = UniqueRule(columns=["date", "code"])
        result = rule.validate(df)
        
        assert result.is_failed()
        assert "duplicate" in result.message.lower()


class TestDataValidator:
    """数据验证器测试"""
    
    def test_validator_multiple_rules(self):
        """测试多个规则"""
        df = pd.DataFrame({
            "date": ["2025-01-01", "2025-01-02", "2025-01-03"],
            "code": ["A", "B", "C"],
            "price": [10.0, 20.0, 30.0]
        })
        
        validator = DataValidator()
        validator.add_rule(NotNullRule(columns=["date", "code", "price"]))
        validator.add_rule(RangeRule(column="price", min_val=0, max_val=100))
        validator.add_rule(UniqueRule(columns=["date", "code"]))
        
        result = validator.validate(df)
        
        assert result.is_passed()
    
    def test_validator_stop_on_first_error(self):
        """测试在第一个错误后停止"""
        df = pd.DataFrame({
            "a": [None, 2, 3],
            "b": [-5, 20, 30]
        })
        
        validator = DataValidator(stop_on_first_error=True)
        validator.add_rule(NotNullRule(columns=["a"]))
        validator.add_rule(RangeRule(column="b", min_val=0))
        
        result = validator.validate(df)
        
        assert result.is_failed()


class TestDailyBarValidator:
    """日线行情验证器测试"""
    
    def test_valid_daily_bar(self):
        """测试有效的日线数据"""
        df = pd.DataFrame({
            "trade_date": [date(2025, 1, 1), date(2025, 1, 2)],
            "stock_code": ["600000.SH", "000001.SZ"],
            "open_price": [10.0, 20.0],
            "high_price": [11.0, 21.0],
            "low_price": [9.5, 19.5],
            "close_price": [10.5, 20.5]
        })
        
        validator = DailyBarValidator()
        result = validator.validate(df)
        
        assert result.is_passed()
    
    def test_invalid_high_low(self):
        """测试 high < low 失败"""
        df = pd.DataFrame({
            "trade_date": [date(2025, 1, 1)],
            "stock_code": ["600000.SH"],
            "open_price": [10.0],
            "high_price": [9.0],  # high < low
            "low_price": [10.0],
            "close_price": [10.5]
        })
        
        validator = DailyBarValidator()
        result = validator.validate(df)
        
        assert result.is_failed()
        assert "high_price" in result.message


# ============================================================================
# Reader 基类测试
# ============================================================================

class TestRateLimiter:
    """流控器测试"""
    
    def test_fixed_interval(self):
        """测试固定间隔流控"""
        limiter = RateLimiter(mode='fixed_interval', interval=0.1)
        
        # 第一次请求
        start = datetime.now()
        limiter.wait_if_needed()
        
        # 第二次请求应该等待
        limiter.wait_if_needed()
        elapsed = (datetime.now() - start).total_seconds()
        
        assert elapsed >= 0.1
    
    def test_sliding_window(self):
        """测试滑动窗口流控"""
        limiter = RateLimiter(
            mode='sliding_window',
            window_size=1,
            max_requests=2
        )
        
        # 前两次请求应该立即返回
        limiter.wait_if_needed()
        limiter.wait_if_needed()
        
        # 第三次请求应该等待
        start = datetime.now()
        limiter.wait_if_needed()
        elapsed = (datetime.now() - start).total_seconds()
        
        assert elapsed > 0


class TestRetryConfig:
    """重试配置测试"""
    
    def test_get_delay_exponential(self):
        """测试指数退避"""
        config = RetryConfig(delay=1.0, backoff_factor=2.0)
        
        assert config.get_delay(0) == 1.0  # 第一次重试
        assert config.get_delay(1) == 2.0  # 第二次重试
        assert config.get_delay(2) == 4.0  # 第三次重试
    
    def test_get_delay_max(self):
        """测试最大延迟"""
        config = RetryConfig(delay=1.0, backoff_factor=2.0, max_delay=10.0)
        
        # 第 10 次重试应该被限制在 max_delay
        delay = config.get_delay(10)
        assert delay == 10.0
    
    def test_is_retryable(self):
        """测试可重试判断"""
        config = RetryConfig(retryable_exceptions=[ValueError, TypeError])
        
        assert config.is_retryable(ValueError("test"))
        assert config.is_retryable(TypeError("test"))
        assert not config.is_retryable(RuntimeError("test"))


# ============================================================================
# Mapper 基类测试
# ============================================================================

class TestFieldMapping:
    """字段映射测试"""
    
    def test_simple_mapping(self):
        """测试简单映射"""
        df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        
        mapping = FieldMapping(source="a", target="c")
        result = mapping.apply(df.copy())
        
        assert "c" in result.columns
        assert list(result["c"]) == [1, 2, 3]
    
    def test_mapping_with_transform(self):
        """测试带转换的映射"""
        df = pd.DataFrame({"price": [10.0, 20.0, 30.0]})
        
        mapping = FieldMapping(
            source="price",
            target="price_doubled",
            transform=lambda x: x * 2
        )
        result = mapping.apply(df.copy())
        
        assert list(result["price_doubled"]) == [20.0, 40.0, 60.0]
    
    def test_mapping_with_default(self):
        """测试带默认值的映射"""
        df = pd.DataFrame({"a": [1, None, 3]})
        
        mapping = FieldMapping(
            source="a",
            target="b",
            default=999
        )
        result = mapping.apply(df.copy())
        
        assert list(result["b"]) == [1.0, 999.0, 3.0]
    
    def test_mapping_required_missing(self):
        """测试必填字段缺失"""
        df = pd.DataFrame({"a": [1, 2, 3]})
        
        mapping = FieldMapping(
            source="missing",
            target="b",
            required=True
        )
        
        with pytest.raises(DataValidationError):
            mapping.apply(df)


# ============================================================================
# 集成测试
# ============================================================================

class TestIntegration:
    """集成测试"""
    
    def test_full_pipeline_mock(self):
        """测试完整流程（Mock 模式）"""
        # 创建测试数据
        raw_df = pd.DataFrame({
            "date": ["2025-01-01", "2025-01-02"],
            "code": ["sh.600000", "sh.600001"],
            "open": [10.0, 20.0],
            "high": [11.0, 21.0],
            "low": [9.5, 19.5],
            "close": [10.5, 20.5]
        })
        
        # 验证数据
        validator = DailyBarValidator()
        
        # 转换列名
        mapped_df = raw_df.rename(columns={
            "date": "trade_date",
            "code": "stock_code",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price"
        })
        
        # 添加必填字段
        mapped_df["stock_code"] = ["600000.SH", "600001.SH"]
        
        result = validator.validate(mapped_df)
        
        # 应该通过验证
        assert result.is_passed() or result.is_warning()


# ============================================================================
# 运行测试
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
