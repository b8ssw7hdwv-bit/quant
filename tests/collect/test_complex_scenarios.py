"""
复杂场景测试用例

测试内容：
1. Plan已结束，包含多个成功和失败的step
2. Plan未结束，包含成功、pending、error的step
3. 大量step的性能测试
4. 多种状态组合场景
"""
import pytest
from datetime import datetime, date, timedelta
from src.collect.database import Database, PlanDao, StepDao, Tables, Columns, Status


class TestComplexScenarios:
    """复杂场景测试"""
    
    def setup_method(self):
        """每个测试方法执行前的设置"""
        self.config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
        self.db = Database(self.config)
        self.plan_dao = PlanDao(self.db)
        self.step_dao = StepDao(self.db)
        self.created_plan_ids = []
        self.created_step_ids = []
    
    def teardown_method(self):
        """每个测试方法执行后的清理"""
        self._cleanup_test_data()
    
    def _cleanup_test_data(self):
        """清理测试数据"""
        for table in Tables.ALL_STEP_TABLES:
            for plan_id in self.created_plan_ids:
                try:
                    self.db.execute(f"DELETE FROM {table} WHERE {Columns.STEP_PLAN_ID} = %s", (plan_id,))
                except Exception:
                    pass
        
        for plan_id in self.created_plan_ids:
            try:
                self.db.execute(f"DELETE FROM {Tables.JNL_PLAN} WHERE {Columns.ID} = %s", (plan_id,))
            except Exception:
                pass
        
        self.created_plan_ids.clear()
        self.created_step_ids.clear()
    
    def _create_test_plan(self, name: str, matching_strategy: str = "timeline") -> int:
        """创建测试计划"""
        plan_id = self.plan_dao.create(
            name=name,
            source="tushare",
            business_type="行情",
            matching_strategy=matching_strategy,
            code_pattern="*",
            trade_date_pattern="today",
            timeline_cut_strategy="day"
        )
        self.created_plan_ids.append(plan_id)
        return plan_id
    
    def _create_timeline_steps(self, plan_id: int, count: int, status: str = Status.PENDING) -> list:
        """创建时间线步骤"""
        steps = []
        base_date = date(2026, 1, 1)
        for i in range(count):
            step_data = {
                Columns.STEP_PERIOD: "D",
                Columns.STEP_TIMELINE_DATE: base_date,
                Columns.STATUS: status,
                Columns.STEP_TRY_COUNT: 0,
                Columns.STEP_RECORD_READ: 0,
                Columns.STEP_RECORD_WRITE: 0,
                Columns.STEP_RECORD_FAIL: 0
            }
            steps.append(step_data)
            base_date = base_date + timedelta(days=1)
        
        self.step_dao.batch_insert_steps(Tables.JNL_TIMELINE_PERIOD, plan_id, steps)
        return steps
    
    def _create_code_period_steps(self, plan_id: int, count: int, status: str = Status.PENDING) -> list:
        """创建编码周期步骤"""
        steps = []
        base_date = date(2026, 1, 1)
        codes = ["600000.SH", "600001.SH", "600002.SH", "600003.SH", "600004.SH"]
        for i in range(count):
            step_data = {
                Columns.STEP_CODE: codes[i % len(codes)],
                Columns.STEP_PERIOD: "D",
                Columns.STEP_TIMELINE_START: base_date,
                Columns.STEP_TIMELINE_END: base_date,
                Columns.STATUS: status,
                Columns.STEP_TRY_COUNT: 0,
                Columns.STEP_RECORD_READ: 0,
                Columns.STEP_RECORD_WRITE: 0,
                Columns.STEP_RECORD_FAIL: 0
            }
            steps.append(step_data)
            base_date = base_date + timedelta(days=1)
        
        self.step_dao.batch_insert_steps(Tables.JNL_CODE_PERIOD, plan_id, steps)
        return steps
    
    def test_plan_finished_with_mixed_steps(self):
        """测试场景1：Plan已结束，包含多个成功和失败的step"""
        plan_id = self._create_test_plan("test_plan_finished_mixed")
        
        self.plan_dao.update_status(plan_id, Status.RUNNING)
        
        self._create_timeline_steps(plan_id, 5)
        
        sql = f"SELECT {Columns.ID} FROM {Tables.JNL_TIMELINE_PERIOD} WHERE {Columns.STEP_PLAN_ID} = %s ORDER BY {Columns.ID}"
        step_rows = self.db.execute(sql, (plan_id,))
        step_ids = [row[0] for row in step_rows]
        
        success_count = 3
        error_count = 2
        
        for i in range(success_count):
            self.step_dao.update_step(
                step_id=step_ids[i],
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.FINISHED,
                record_read=244,
                record_write=244,
                record_fail=0,
                is_finish=True
            )
        
        for i in range(error_count):
            self.step_dao.update_step(
                step_id=step_ids[success_count + i],
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.ERROR,
                record_read=0,
                record_write=0,
                record_fail=0,
                error_msg="Network timeout",
                is_finish=True
            )
        
        self.plan_dao.update_status(plan_id, Status.FINISHED)
        
        plan = self.plan_dao.get_by_id(plan_id)
        assert plan is not None
        assert plan[Columns.STATUS] == Status.FINISHED
        assert plan[Columns.PLAN_STARTED_AT] is not None
        assert plan[Columns.PLAN_FINISHED_AT] is not None
        
        success_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_TIMELINE_PERIOD, (Status.FINISHED,))
        error_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_TIMELINE_PERIOD, (Status.ERROR,))
        
        assert success_steps == success_count
        assert error_steps == error_count
    
    def test_plan_running_with_mixed_statuses(self):
        """测试场景2：Plan未结束，包含成功、pending、error的step"""
        plan_id = self._create_test_plan("test_plan_running_mixed")
        
        self.plan_dao.update_status(plan_id, Status.RUNNING)
        
        self._create_code_period_steps(plan_id, 10)
        
        sql = f"SELECT {Columns.ID} FROM {Tables.JNL_CODE_PERIOD} WHERE {Columns.STEP_PLAN_ID} = %s ORDER BY {Columns.ID}"
        step_rows = self.db.execute(sql, (plan_id,))
        step_ids = [row[0] for row in step_rows]
        
        finished_count = 3
        error_count = 2
        processing_count = 1
        pending_count = 4
        
        for i in range(finished_count):
            self.step_dao.update_step(
                step_id=step_ids[i],
                table_name=Tables.JNL_CODE_PERIOD,
                status=Status.FINISHED,
                record_read=156,
                record_write=156,
                record_fail=0,
                is_finish=True
            )
        
        for i in range(error_count):
            self.step_dao.update_step(
                step_id=step_ids[finished_count + i],
                table_name=Tables.JNL_CODE_PERIOD,
                status=Status.ERROR,
                record_read=0,
                record_write=0,
                record_fail=1,
                error_msg="API rate limit exceeded",
                is_finish=True
            )
        
        self.step_dao.update_step(
            step_id=step_ids[finished_count + error_count],
            table_name=Tables.JNL_CODE_PERIOD,
            status=Status.PROCESSING,
            record_read=80,
            record_write=0,
            record_fail=0
        )
        
        plan = self.plan_dao.get_by_id(plan_id)
        assert plan is not None
        assert plan[Columns.STATUS] == Status.RUNNING
        assert plan[Columns.PLAN_STARTED_AT] is not None
        assert plan[Columns.PLAN_FINISHED_AT] is None
        
        finished_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_CODE_PERIOD, (Status.FINISHED,))
        error_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_CODE_PERIOD, (Status.ERROR,))
        processing_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_CODE_PERIOD, (Status.PROCESSING,))
        pending_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_CODE_PERIOD, (Status.PENDING,))
        
        assert finished_steps == finished_count
        assert error_steps == error_count
        assert processing_steps == processing_count
        assert pending_steps == pending_count
    
    def test_large_number_of_steps(self):
        """测试场景3：大量step的性能测试"""
        plan_id = self._create_test_plan("test_plan_large_steps")
        
        self.plan_dao.update_status(plan_id, Status.RUNNING)
        
        import time
        start_time = time.time()
        
        large_step_count = 100
        self._create_timeline_steps(plan_id, large_step_count)
        
        insert_time = time.time() - start_time
        print(f"插入 {large_step_count} 个步骤耗时: {insert_time:.3f}秒")
        
        total_steps = self.step_dao.count_by_status(
            plan_id, 
            Tables.JNL_TIMELINE_PERIOD, 
            (Status.PENDING, Status.PROCESSING, Status.FINISHED, Status.ERROR)
        )
        assert total_steps == large_step_count
        
        sql = f"SELECT {Columns.ID} FROM {Tables.JNL_TIMELINE_PERIOD} WHERE {Columns.STEP_PLAN_ID} = %s ORDER BY {Columns.ID} LIMIT 50"
        step_rows = self.db.execute(sql, (plan_id,))
        step_ids = [row[0] for row in step_rows]
        
        update_start = time.time()
        for step_id in step_ids:
            self.step_dao.update_step(
                step_id=step_id,
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.FINISHED,
                record_read=100,
                record_write=100,
                record_fail=0,
                is_finish=True
            )
        update_time = time.time() - update_start
        print(f"更新 50 个步骤耗时: {update_time:.3f}秒")
        
        finished_steps = self.step_dao.count_by_status(plan_id, Tables.JNL_TIMELINE_PERIOD, (Status.FINISHED,))
        assert finished_steps == 50
    
    def test_multiple_plans_different_strategies(self):
        """测试场景4：多个plan，不同策略，不同状态组合"""
        plan1_id = self._create_test_plan("test_plan_timeline", matching_strategy="timeline")
        plan2_id = self._create_test_plan("test_plan_code", matching_strategy="code")
        
        self.plan_dao.update_status(plan1_id, Status.RUNNING)
        self.plan_dao.update_status(plan2_id, Status.RUNNING)
        
        self._create_timeline_steps(plan1_id, 8)
        self._create_code_period_steps(plan2_id, 6)
        
        sql1 = f"SELECT {Columns.ID} FROM {Tables.JNL_TIMELINE_PERIOD} WHERE {Columns.STEP_PLAN_ID} = %s ORDER BY {Columns.ID}"
        step1_rows = self.db.execute(sql1, (plan1_id,))
        step1_ids = [row[0] for row in step1_rows]
        
        sql2 = f"SELECT {Columns.ID} FROM {Tables.JNL_CODE_PERIOD} WHERE {Columns.STEP_PLAN_ID} = %s ORDER BY {Columns.ID}"
        step2_rows = self.db.execute(sql2, (plan2_id,))
        step2_ids = [row[0] for row in step2_rows]
        
        for i in range(5):
            self.step_dao.update_step(
                step_id=step1_ids[i],
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.FINISHED,
                record_read=200,
                record_write=200,
                record_fail=0,
                is_finish=True
            )
        
        for i in range(3):
            self.step_dao.update_step(
                step_id=step1_ids[5 + i],
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.ERROR,
                record_read=0,
                record_write=0,
                record_fail=1,
                error_msg=f"Error {i}",
                is_finish=True
            )
        
        self.plan_dao.update_status(plan1_id, Status.FINISHED)
        
        for i in range(3):
            self.step_dao.update_step(
                step_id=step2_ids[i],
                table_name=Tables.JNL_CODE_PERIOD,
                status=Status.FINISHED,
                record_read=150,
                record_write=150,
                record_fail=0,
                is_finish=True
            )
        
        for i in range(2):
            self.step_dao.update_step(
                step_id=step2_ids[3 + i],
                table_name=Tables.JNL_CODE_PERIOD,
                status=Status.ERROR,
                record_read=0,
                record_write=0,
                record_fail=1,
                error_msg=f"Code error {i}",
                is_finish=True
            )
        
        plan1 = self.plan_dao.get_by_id(plan1_id)
        plan2 = self.plan_dao.get_by_id(plan2_id)
        
        assert plan1 is not None
        assert plan1[Columns.STATUS] == Status.FINISHED
        
        assert plan2 is not None
        assert plan2[Columns.STATUS] == Status.RUNNING
        
        plan1_finished = self.step_dao.count_by_status(plan1_id, Tables.JNL_TIMELINE_PERIOD, (Status.FINISHED,))
        plan1_error = self.step_dao.count_by_status(plan1_id, Tables.JNL_TIMELINE_PERIOD, (Status.ERROR,))
        assert plan1_finished == 5
        assert plan1_error == 3
        
        plan2_finished = self.step_dao.count_by_status(plan2_id, Tables.JNL_CODE_PERIOD, (Status.FINISHED,))
        plan2_error = self.step_dao.count_by_status(plan2_id, Tables.JNL_CODE_PERIOD, (Status.ERROR,))
        plan2_pending = self.step_dao.count_by_status(plan2_id, Tables.JNL_CODE_PERIOD, (Status.PENDING,))
        assert plan2_finished == 3
        assert plan2_error == 2
        assert plan2_pending == 1
    
    def test_step_retry_mechanism(self):
        """测试场景5：step重试机制，多次尝试后成功或失败"""
        plan_id = self._create_test_plan("test_plan_retry")
        
        self.plan_dao.update_status(plan_id, Status.RUNNING)
        
        self._create_timeline_steps(plan_id, 3)
        
        sql = f"SELECT {Columns.ID} FROM {Tables.JNL_TIMELINE_PERIOD} WHERE {Columns.STEP_PLAN_ID} = %s ORDER BY {Columns.ID}"
        step_rows = self.db.execute(sql, (plan_id,))
        step_ids = [row[0] for row in step_rows]
        
        step_id1 = step_ids[0]
        for retry in range(2):
            self.step_dao.update_step(
                step_id=step_id1,
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.ERROR,
                error_msg=f"Temporary error, attempt {retry + 1}",
                is_finish=True
            )
            self.db.execute(
                f"UPDATE {Tables.JNL_TIMELINE_PERIOD} SET {Columns.STEP_TRY_COUNT} = {Columns.STEP_TRY_COUNT} + 1 WHERE {Columns.ID} = %s",
                (step_id1,)
            )
        
        self.step_dao.update_step(
            step_id=step_id1,
            table_name=Tables.JNL_TIMELINE_PERIOD,
            status=Status.FINISHED,
            record_read=180,
            record_write=180,
            record_fail=0,
            is_finish=True
        )
        
        step_id2 = step_ids[1]
        for retry in range(3):
            self.step_dao.update_step(
                step_id=step_id2,
                table_name=Tables.JNL_TIMELINE_PERIOD,
                status=Status.ERROR,
                error_msg=f"Permanent error, attempt {retry + 1}",
                is_finish=True
            )
            self.db.execute(
                f"UPDATE {Tables.JNL_TIMELINE_PERIOD} SET {Columns.STEP_TRY_COUNT} = {Columns.STEP_TRY_COUNT} + 1 WHERE {Columns.ID} = %s",
                (step_id2,)
            )
        
        sql_check = f"""
            SELECT {Columns.STEP_TRY_COUNT}, {Columns.STATUS}, {Columns.STEP_ERROR_MSG}
            FROM {Tables.JNL_TIMELINE_PERIOD}
            WHERE {Columns.ID} = %s
        """
        
        row1 = self.db.execute_one(sql_check, (step_id1,))
        assert row1 is not None
        assert row1[1] == Status.FINISHED
        assert row1[0] >= 2
        
        row2 = self.db.execute_one(sql_check, (step_id2,))
        assert row2 is not None
        assert row2[1] == Status.ERROR
        assert row2[0] == 3
        assert "Permanent error" in row2[2]
        
        row3 = self.db.execute_one(sql_check, (step_ids[2],))
        assert row3 is not None
        assert row3[1] == Status.PENDING
        assert row3[0] == 0
