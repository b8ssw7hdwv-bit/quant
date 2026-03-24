"""Context 模块测试用例"""
import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import date, datetime
import pandas as pd
import os
import tempfile

from collect.context import (
    PlanInfo, StepInfo, _InternalStepContext,
    ReaderStepContext, MapperStepContext, WriterStepContext,
    ExecutionContext
)
from collect.database import Database, StepDao


class TestPlanInfo:
    """PlanInfo 数据类测试"""

    def test_create_minimal(self):
        """测试创建最小化 PlanInfo"""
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
        assert plan.id == 1
        assert plan.name == "test"
        assert plan.status == "initializing"

    def test_create_full(self):
        """测试创建完整 PlanInfo"""
        now = datetime.now()
        plan = PlanInfo(
            id=2,
            name="full_plan",
            source="tushare",
            business_type="行情",
            matching_strategy="code",
            code_pattern="600000.SH",
            trade_date_pattern="20240101~20241231",
            timeline_cut_strategy="month",
            status="running",
            created_at=now,
            started_at=now,
            finished_at=now
        )
        assert plan.status == "running"
        assert plan.started_at is not None


class TestStepInfo:
    """StepInfo 数据类测试"""

    def test_create_minimal(self):
        """测试创建最小化 StepInfo"""
        step = StepInfo(id=1, plan_id=1)
        assert step.id == 1
        assert step.plan_id == 1
        assert step.status == "pending"
        assert step.record_read == 0

    def test_create_full(self):
        """测试创建完整 StepInfo"""
        today = date.today()
        step = StepInfo(
            id=1,
            plan_id=1,
            code="600000.SH",
            period="D",
            freq=5,
            timeline_date=today,
            timeline_start=today,
            timeline_end=today,
            status="processing",
            record_read=100,
            record_write=100,
            record_fail=0,
            csv_file_path="/tmp/test.csv",
            try_count=1
        )
        assert step.code == "600000.SH"
        assert step.freq == 5


class TestInternalStepContext:
    """_InternalStepContext 测试"""

    @pytest.fixture
    def mock_db_and_dao(self):
        """Mock 数据库和 DAO"""
        mock_db = Mock(spec=Database)
        mock_dao = Mock(spec=StepDao)
        return mock_db, mock_dao

    @pytest.fixture
    def internal_ctx(self, mock_db_and_dao):
        """创建 _InternalStepContext"""
        mock_db, mock_dao = mock_db_and_dao
        step_info = StepInfo(id=1, plan_id=1, code="600000.SH", period="D")
        return _InternalStepContext(step_info, mock_db, mock_dao, "sync")

    def test_init(self, internal_ctx, mock_db_and_dao):
        """测试初始化"""
        mock_db, mock_dao = mock_db_and_dao
        assert internal_ctx._step_info.id == 1
        assert internal_ctx._mode == "sync"

    def test_get_step_info(self, internal_ctx):
        """测试获取步骤信息"""
        info = internal_ctx.get_step_info()
        assert info.id == 1

    def test_get_plan_id(self, internal_ctx):
        """测试获取计划ID"""
        assert internal_ctx.get_plan_id() == 1

    def test_step_id_property(self, internal_ctx):
        """测试 step_id 属性"""
        assert internal_ctx.step_id == 1

    def test_mode_property(self, internal_ctx):
        """测试 mode 属性"""
        assert internal_ctx.mode == "sync"

    def test_set_and_get_data_frame(self, internal_ctx, sample_dataframe):
        """测试 DataFrame 存取"""
        internal_ctx.set_data_frame(sample_dataframe)
        result = internal_ctx.get_data_frame()
        assert len(result) == 2
        assert "date" in result.columns

    def test_set_and_get_mapped_data_frame(self, internal_ctx, sample_dataframe):
        """测试映射后 DataFrame 存取"""
        internal_ctx.set_mapped_data_frame(sample_dataframe)
        result = internal_ctx.get_mapped_data_frame()
        assert len(result) == 2

    def test_get_data_frame_from_csv(self, internal_ctx, sample_dataframe):
        """测试从 CSV 文件读取"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            sample_dataframe.to_csv(f.name, index=False)
            internal_ctx._step_info.csv_file_path = f.name
            result = internal_ctx.get_data_frame()
            assert len(result) == 2
            os.unlink(f.name)

    def test_mark_read_completed(self, internal_ctx):
        """测试标记读取完成"""
        assert not internal_ctx.is_read_completed()
        internal_ctx.mark_read_completed()
        assert internal_ctx.is_read_completed()

    def test_mark_map_completed(self, internal_ctx):
        """测试标记映射完成"""
        assert not internal_ctx.is_map_completed()
        internal_ctx.mark_map_completed()
        assert internal_ctx.is_map_completed()

    def test_update_read_status(self, internal_ctx, mock_db_and_dao):
        """测试更新读取状态"""
        mock_db, mock_dao = mock_db_and_dao
        internal_ctx.update_read_status(100)
        mock_dao.update_status.assert_called_once()
        assert internal_ctx._step_info.record_read == 100
        assert internal_ctx._step_info.status == "processing"

    def test_update_map_status(self, internal_ctx, mock_db_and_dao):
        """测试更新映射状态"""
        mock_db, mock_dao = mock_db_and_dao
        internal_ctx.update_map_status(50)
        mock_dao.update_status.assert_called_once()
        assert internal_ctx._step_info.record_write == 50

    def test_update_write_status(self, internal_ctx, mock_db_and_dao):
        """测试更新写入状态"""
        mock_db, mock_dao = mock_db_and_dao
        internal_ctx.update_write_status(100)
        mock_dao.update_status.assert_called_once()
        assert internal_ctx._step_info.status == "done"

    def test_mark_error(self, internal_ctx, mock_db_and_dao):
        """测试标记错误"""
        mock_db, mock_dao = mock_db_and_dao
        internal_ctx.mark_error("Test error")
        mock_dao.mark_error.assert_called_once()
        assert internal_ctx._step_info.status == "error"
        assert internal_ctx._step_info.error_msg == "Test error"

    def test_get_table_name_code_period(self, internal_ctx):
        """测试获取表名 - 编码周期"""
        internal_ctx._step_info.code = "600000.SH"
        internal_ctx._step_info.freq = None
        assert internal_ctx._get_table_name() == "jnl_code_period"

    def test_get_table_name_code_min(self, internal_ctx):
        """测试获取表名 - 编码分钟"""
        internal_ctx._step_info.code = "600000.SH"
        internal_ctx._step_info.freq = 5
        assert internal_ctx._get_table_name() == "jnl_code_min"

    def test_get_table_name_timeline(self, internal_ctx):
        """测试获取表名 - 时间线"""
        internal_ctx._step_info.code = None
        internal_ctx._step_info.freq = None
        assert internal_ctx._get_table_name() == "jnl_timeline_period"


class TestReaderStepContext:
    """ReaderStepContext 测试"""

    @pytest.fixture
    def internal_ctx(self):
        """创建内部上下文"""
        mock_db = Mock(spec=Database)
        mock_dao = Mock(spec=StepDao)
        step_info = StepInfo(id=1, plan_id=1, code="600000.SH", period="D")
        return _InternalStepContext(step_info, mock_db, mock_dao, "sync")

    @pytest.fixture
    def reader_ctx(self, internal_ctx):
        """创建 ReaderStepContext"""
        return ReaderStepContext(internal_ctx)

    def test_init(self, reader_ctx, internal_ctx):
        """测试初始化"""
        assert reader_ctx._internal is internal_ctx

    def test_get_step_info(self, reader_ctx):
        """测试获取步骤信息"""
        info = reader_ctx.get_step_info()
        assert info.id == 1

    def test_set_and_get_data_frame(self, reader_ctx, sample_dataframe):
        """测试 DataFrame 存取"""
        reader_ctx.set_data_frame(sample_dataframe)
        result = reader_ctx.get_data_frame()
        assert len(result) == 2

    def test_ready(self, reader_ctx):
        """测试 ready 方法"""
        reader_ctx.ready(100)
        assert reader_ctx._internal.is_read_completed()

    def test_ready_with_dataframe(self, reader_ctx, sample_dataframe):
        """测试 ready 方法 - 带 DataFrame"""
        reader_ctx.ready(100, sample_dataframe)
        assert reader_ctx._internal.is_read_completed()
        assert reader_ctx._internal.get_data_frame() is sample_dataframe

    def test_fail(self, reader_ctx):
        """测试 fail 方法"""
        reader_ctx.fail("Test error")
        assert reader_ctx._internal._step_info.status == "error"


class TestMapperStepContext:
    """MapperStepContext 测试"""

    @pytest.fixture
    def internal_ctx(self):
        """创建内部上下文"""
        mock_db = Mock(spec=Database)
        mock_dao = Mock(spec=StepDao)
        step_info = StepInfo(id=1, plan_id=1, code="600000.SH", period="D")
        return _InternalStepContext(step_info, mock_db, mock_dao, "sync")

    @pytest.fixture
    def mapper_ctx(self, internal_ctx):
        """创建 MapperStepContext"""
        return MapperStepContext(internal_ctx)

    def test_init(self, mapper_ctx, internal_ctx):
        """测试初始化"""
        assert mapper_ctx._internal is internal_ctx

    def test_get_data_frame(self, mapper_ctx, sample_dataframe):
        """测试获取原始数据"""
        mapper_ctx._internal.set_data_frame(sample_dataframe)
        result = mapper_ctx.get_data_frame()
        assert len(result) == 2

    def test_set_and_get_mapped_data_frame(self, mapper_ctx, sample_dataframe):
        """测试映射后数据存取"""
        mapper_ctx.set_mapped_data_frame(sample_dataframe)
        result = mapper_ctx.get_mapped_data_frame()
        assert len(result) == 2

    def test_ready(self, mapper_ctx):
        """测试 ready 方法"""
        mapper_ctx.ready(50)
        assert mapper_ctx._internal.is_map_completed()

    def test_ready_with_dataframe(self, mapper_ctx, sample_dataframe):
        """测试 ready 方法 - 带 DataFrame"""
        mapper_ctx.ready(50, sample_dataframe)
        assert mapper_ctx._internal.is_map_completed()

    def test_fail(self, mapper_ctx):
        """测试 fail 方法"""
        mapper_ctx.fail("Test error")
        assert mapper_ctx._internal._step_info.status == "error"


class TestWriterStepContext:
    """WriterStepContext 测试"""

    @pytest.fixture
    def internal_ctx(self):
        """创建内部上下文"""
        mock_db = Mock(spec=Database)
        mock_dao = Mock(spec=StepDao)
        step_info = StepInfo(id=1, plan_id=1, code="600000.SH", period="D")
        return _InternalStepContext(step_info, mock_db, mock_dao, "sync")

    @pytest.fixture
    def writer_ctx(self, internal_ctx):
        """创建 WriterStepContext"""
        return WriterStepContext(internal_ctx)

    def test_init(self, writer_ctx, internal_ctx):
        """测试初始化"""
        assert writer_ctx._internal is internal_ctx

    def test_get_mapped_data_frame(self, writer_ctx, sample_dataframe):
        """测试获取映射后数据"""
        writer_ctx._internal.set_mapped_data_frame(sample_dataframe)
        result = writer_ctx.get_mapped_data_frame()
        assert len(result) == 2

    def test_ready(self, writer_ctx):
        """测试 ready 方法"""
        writer_ctx.ready(100)
        mock_dao = writer_ctx._internal._step_dao
        mock_dao.update_status.assert_called_once()

    def test_fail(self, writer_ctx):
        """测试 fail 方法"""
        writer_ctx.fail("Test error")
        assert writer_ctx._internal._step_info.status == "error"


class TestExecutionContext:
    """ExecutionContext 测试"""

    @pytest.fixture
    def mock_db_and_dao(self):
        """Mock 数据库和 DAO"""
        mock_db = Mock(spec=Database)
        mock_dao = Mock(spec=StepDao)
        return mock_db, mock_dao

    @pytest.fixture
    def plan_info(self):
        """创建计划信息"""
        return PlanInfo(
            id=1,
            name="test_plan",
            source="baostock",
            business_type="行情",
            matching_strategy="code",
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day",
            status="running"
        )

    @pytest.fixture
    def exec_ctx(self, mock_db_and_dao, plan_info):
        """创建 ExecutionContext"""
        mock_db, mock_dao = mock_db_and_dao
        return ExecutionContext(plan_info, mock_db, mock_dao, "sync")

    def test_init(self, exec_ctx, plan_info):
        """测试初始化"""
        assert exec_ctx._plan_info is plan_info
        assert exec_ctx._mode == "sync"
        assert exec_ctx._current_step_ctx is None

    def test_get_plan(self, exec_ctx, plan_info):
        """测试获取计划"""
        assert exec_ctx.get_plan() is plan_info

    def test_get_plan_id(self, exec_ctx):
        """测试获取计划ID"""
        assert exec_ctx.get_plan_id() == 1

    def test_plan_info_property(self, exec_ctx, plan_info):
        """测试 plan_info 属性"""
        assert exec_ctx.plan_info is plan_info

    def test_begin_step_no_pending(self, exec_ctx, mock_db_and_dao):
        """测试 begin_step - 无待处理步骤"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = None
        
        result = exec_ctx.begin_step()
        assert result is None
        assert exec_ctx._current_step_ctx is None

    def test_begin_step_with_pending(self, exec_ctx, mock_db_and_dao):
        """测试 begin_step - 有待处理步骤"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 1,
            "plan_id": 1,
            "code": "600000.SH",
            "period": "D",
            "freq": None,
            "timeline_date": date.today(),
            "timeline_start": date.today(),
            "timeline_end": date.today(),
            "status": "pending",
            "record_read": 0,
            "record_write": 0,
            "record_fail": 0,
            "csv_file_path": None,
            "started_at": None,
            "finished_at": None,
            "error_msg": None,
            "try_count": 0
        }
        
        result = exec_ctx.begin_step()
        assert result is not None
        assert isinstance(result, ReaderStepContext)
        assert exec_ctx._current_step_ctx is not None
        assert exec_ctx._reader_step_ctx is not None
        assert exec_ctx._mapper_step_ctx is not None
        assert exec_ctx._writer_step_ctx is not None

    def test_get_mapper_step_context(self, exec_ctx, mock_db_and_dao):
        """测试获取 Mapper 上下文"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 1, "plan_id": 1, "code": "600000.SH", "period": "D",
            "freq": None, "timeline_date": date.today(),
            "timeline_start": date.today(), "timeline_end": date.today(),
            "status": "pending", "record_read": 0, "record_write": 0,
            "record_fail": 0, "csv_file_path": None, "started_at": None,
            "finished_at": None, "error_msg": None, "try_count": 0
        }
        
        exec_ctx.begin_step()
        mapper_ctx = exec_ctx.get_mapper_step_context()
        assert mapper_ctx is not None
        assert isinstance(mapper_ctx, MapperStepContext)

    def test_get_writer_step_context(self, exec_ctx, mock_db_and_dao):
        """测试获取 Writer 上下文"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 1, "plan_id": 1, "code": "600000.SH", "period": "D",
            "freq": None, "timeline_date": date.today(),
            "timeline_start": date.today(), "timeline_end": date.today(),
            "status": "pending", "record_read": 0, "record_write": 0,
            "record_fail": 0, "csv_file_path": None, "started_at": None,
            "finished_at": None, "error_msg": None, "try_count": 0
        }
        
        exec_ctx.begin_step()
        writer_ctx = exec_ctx.get_writer_step_context()
        assert writer_ctx is not None
        assert isinstance(writer_ctx, WriterStepContext)

    def test_has_current_step(self, exec_ctx):
        """测试检查当前步骤"""
        assert not exec_ctx.has_current_step()

    def test_has_current_step_after_begin(self, exec_ctx, mock_db_and_dao):
        """测试 begin_step 后有当前步骤"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 1, "plan_id": 1, "code": "600000.SH", "period": "D",
            "freq": None, "timeline_date": date.today(),
            "timeline_start": date.today(), "timeline_end": date.today(),
            "status": "pending", "record_read": 0, "record_write": 0,
            "record_fail": 0, "csv_file_path": None, "started_at": None,
            "finished_at": None, "error_msg": None, "try_count": 0
        }
        
        exec_ctx.begin_step()
        assert exec_ctx.has_current_step()

    def test_end_step(self, exec_ctx, mock_db_and_dao):
        """测试结束步骤"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 1, "plan_id": 1, "code": "600000.SH", "period": "D",
            "freq": None, "timeline_date": date.today(),
            "timeline_start": date.today(), "timeline_end": date.today(),
            "status": "pending", "record_read": 0, "record_write": 0,
            "record_fail": 0, "csv_file_path": None, "started_at": None,
            "finished_at": None, "error_msg": None, "try_count": 0
        }
        
        exec_ctx.begin_step()
        assert exec_ctx.has_current_step()
        exec_ctx.end_step()
        assert not exec_ctx.has_current_step()

    def test_mark_current_step_error(self, exec_ctx, mock_db_and_dao):
        """测试标记步骤错误"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 1, "plan_id": 1, "code": "600000.SH", "period": "D",
            "freq": None, "timeline_date": date.today(),
            "timeline_start": date.today(), "timeline_end": date.today(),
            "status": "pending", "record_read": 0, "record_write": 0,
            "record_fail": 0, "csv_file_path": None, "started_at": None,
            "finished_at": None, "error_msg": None, "try_count": 0
        }
        
        exec_ctx.begin_step()
        exec_ctx.mark_current_step_error("Test error")
        assert not exec_ctx.has_current_step()
        mock_dao.mark_error.assert_called_once()

    def test_get_table_name_code(self, exec_ctx):
        """测试获取表名 - code 策略"""
        exec_ctx._plan_info.matching_strategy = "code"
        exec_ctx._plan_info.timeline_cut_strategy = "day"
        assert exec_ctx._get_table_name() == "jnl_code_period"

    def test_get_table_name_code_min(self, exec_ctx):
        """测试获取表名 - code 策略分钟"""
        exec_ctx._plan_info.matching_strategy = "code"
        exec_ctx._plan_info.timeline_cut_strategy = "5m"
        assert exec_ctx._get_table_name() == "jnl_code_min"

    def test_get_table_name_timeline(self, exec_ctx):
        """测试获取表名 - timeline 策略"""
        exec_ctx._plan_info.matching_strategy = "timeline"
        assert exec_ctx._get_table_name() == "jnl_timeline_period"

    def test_get_pending_count(self, exec_ctx, mock_db_and_dao):
        """测试获取待处理数量"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.count_pending.return_value = 10
        count = exec_ctx.get_pending_count()
        assert count == 10

    def test_mark_plan_finished(self, exec_ctx):
        """测试标记计划完成"""
        exec_ctx.mark_plan_finished()
        assert exec_ctx._plan_info.status == "finished"
        assert exec_ctx._plan_info.finished_at is not None

    def test_persist_current_step_dataframe_uses_unique_step_file(self, exec_ctx, mock_db_and_dao):
        """测试异步模式下按步骤生成独立文件"""
        mock_db, mock_dao = mock_db_and_dao
        mock_dao.claim_step.return_value = {
            "id": 42, "plan_id": 1, "code": "600000.SH", "period": "D",
            "freq": None, "timeline_date": None,
            "timeline_start": date(2024, 1, 1), "timeline_end": date(2024, 1, 31),
            "status": "pending", "record_read": 0, "record_write": 0,
            "record_fail": 0, "csv_file_path": None, "started_at": None,
            "finished_at": None, "error_msg": None, "try_count": 0
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            exec_ctx._mode = "async"
            exec_ctx._work_dir = temp_dir
            exec_ctx.begin_step()
            path = exec_ctx.persist_current_step_dataframe(pd.DataFrame({"a": [1]}))

        assert path.endswith("step_42__600000.SH__2024-01-01_2024-01-31__D.csv")
