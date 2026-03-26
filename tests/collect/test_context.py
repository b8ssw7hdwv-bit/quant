import pytest
from datetime import date, datetime
from src.collect.context import PlanInfo, StepInfo, _InternalStepContext, ReaderStepContext, MapperStepContext, WriterStepContext, ExecutionContext
from src.collect.database import Database, StepDao


class TestPlanInfo:
    def test_init(self):
        """测试计划信息初始化"""
        plan = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        assert plan.id == 1
        assert plan.name == "test_plan"
        assert plan.source == "tushare"
        assert plan.business_type == "行情"
        assert plan.matching_strategy == "timeline"
        assert plan.code_pattern == "*"
        assert plan.trade_date_pattern == "today"
        assert plan.timeline_cut_strategy == "day"
    
    def test_is_timeline_mode(self):
        """测试是否为时间线模式"""
        plan = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        assert plan.is_timeline_mode() == True
    
    def test_is_code_mode(self):
        """测试是否为代码模式"""
        plan = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="code",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        assert plan.is_code_mode() == True


class TestStepInfo:
    def test_init(self):
        """测试步骤信息初始化"""
        step = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25),
            status="pending"
        )
        assert step.id == 1
        assert step.plan_id == 1
        assert step.code == "600000.SH"
        assert step.period == "D"
        assert step.timeline_start == date(2026, 3, 24)
        assert step.timeline_end == date(2026, 3, 25)
        assert step.status == "pending"
    
    def test_get_description(self):
        """测试获取步骤描述"""
        # 代码模式步骤
        step1 = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25)
        )
        description1 = step1.get_description()
        assert "600000.SH" in description1
        assert "2026-03-24" in description1
        assert "2026-03-25" in description1
        
        # 时间线模式步骤
        step2 = StepInfo(
            id=2,
            plan_id=1,
            period="D",
            timeline_date=date(2026, 3, 25)
        )
        description2 = step2.get_description()
        assert "2026-03-25" in description2
        assert "D" in description2
    
    def test_get_step_description(self):
        """测试获取步骤详细描述"""
        # 代码模式步骤
        step1 = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25)
        )
        description1 = step1.get_step_description()
        assert "Code=600000.SH" in description1
        assert "Period=D" in description1
        assert "Range=2026-03-24~2026-03-25" in description1
        
        # 时间线模式步骤
        step2 = StepInfo(
            id=2,
            plan_id=1,
            period="D",
            timeline_date=date(2026, 3, 25)
        )
        description2 = step2.get_step_description()
        assert "Date=2026-03-25" in description2
        assert "Period=D" in description2


class TestInternalStepContext:
    def test_init(self):
        """测试内部步骤上下文初始化"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        step_info = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25),
            status="pending"
        )
        internal = _InternalStepContext(step_info, db, step_dao)
        assert internal is not None
        assert internal.get_step_info() == step_info
        assert internal.get_plan_id() == 1
        assert internal.step_id == 1
    
    def test_get_table_name(self):
        """测试获取表名"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        
        # 分钟线步骤
        step_info1 = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            freq=5,
            timeline_start=date(2026, 3, 25),
            timeline_end=date(2026, 3, 25)
        )
        internal1 = _InternalStepContext(step_info1, db, step_dao)
        assert internal1._get_table_name() == "jnl_code_min"
        
        # 日线步骤
        step_info2 = StepInfo(
            id=2,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25)
        )
        internal2 = _InternalStepContext(step_info2, db, step_dao)
        assert internal2._get_table_name() == "jnl_code_period"
        
        # 时间线步骤
        step_info3 = StepInfo(
            id=3,
            plan_id=1,
            period="D",
            timeline_date=date(2026, 3, 25)
        )
        internal3 = _InternalStepContext(step_info3, db, step_dao)
        assert internal3._get_table_name() == "jnl_timeline_period"


class TestReaderStepContext:
    def test_init(self):
        """测试Reader步骤上下文初始化"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        step_info = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25)
        )
        internal = _InternalStepContext(step_info, db, step_dao)
        reader_ctx = ReaderStepContext(internal)
        assert reader_ctx is not None
        assert reader_ctx.get_step_info() == step_info


class TestMapperStepContext:
    def test_init(self):
        """测试Mapper步骤上下文初始化"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        step_info = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25)
        )
        internal = _InternalStepContext(step_info, db, step_dao)
        mapper_ctx = MapperStepContext(internal)
        assert mapper_ctx is not None
        assert mapper_ctx.get_step_info() == step_info


class TestWriterStepContext:
    def test_init(self):
        """测试Writer步骤上下文初始化"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        step_info = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            timeline_start=date(2026, 3, 24),
            timeline_end=date(2026, 3, 25)
        )
        internal = _InternalStepContext(step_info, db, step_dao)
        writer_ctx = WriterStepContext(internal)
        assert writer_ctx is not None
        assert writer_ctx.get_step_info() == step_info


class TestExecutionContext:
    def test_init(self):
        """测试执行上下文初始化"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        plan_info = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx = ExecutionContext(plan_info, db, step_dao)
        assert exec_ctx is not None
        assert exec_ctx.get_plan() == plan_info
        assert exec_ctx.get_plan_id() == 1
        assert exec_ctx.plan_info == plan_info
    
    def test_get_table_name(self):
        """测试获取表名"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        
        # 时间线模式计划
        plan_info1 = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx1 = ExecutionContext(plan_info1, db, step_dao)
        assert exec_ctx1._get_table_name() == "jnl_timeline_period"
        
        # 代码模式计划（日线）
        plan_info2 = PlanInfo(
            id=2,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="code",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx2 = ExecutionContext(plan_info2, db, step_dao)
        assert exec_ctx2._get_table_name() == "jnl_code_period"
        
        # 代码模式计划（分钟线）
        plan_info3 = PlanInfo(
            id=3,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="code",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="5m"
        )
        exec_ctx3 = ExecutionContext(plan_info3, db, step_dao)
        assert exec_ctx3._get_table_name() == "jnl_code_min"
    
    def test_get_pending_count(self):
        """测试获取待处理步骤数量"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        plan_info = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx = ExecutionContext(plan_info, db, step_dao)
        count = exec_ctx.get_pending_count()
        assert isinstance(count, int)
    
    def test_get_processing_count(self):
        """测试获取处理中步骤数量"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        plan_info = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx = ExecutionContext(plan_info, db, step_dao)
        count = exec_ctx.get_processing_count()
        assert isinstance(count, int)
    
    def test_get_error_count(self):
        """测试获取错误步骤数量"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        plan_info = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx = ExecutionContext(plan_info, db, step_dao)
        count = exec_ctx.get_error_count()
        assert isinstance(count, int)
    
    def test_recover_processing_steps(self):
        """测试恢复处理中步骤"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        db = Database(config)
        step_dao = StepDao(db)
        plan_info = PlanInfo(
            id=1,
            name="test_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="timeline",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        exec_ctx = ExecutionContext(plan_info, db, step_dao)
        count = exec_ctx.recover_processing_steps()
        assert isinstance(count, int)
