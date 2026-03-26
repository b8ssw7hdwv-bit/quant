import pytest
from src.collect.database import Database, PlanDao, StepDao, DbConfig


class TestDatabase:
    def setup_method(self):
        """每个测试方法执行前的设置"""
        self.config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
    
    def test_init(self):
        """测试数据库初始化"""
        config = {
            **self.config,
            "pool_min": 1,
            "pool_max": 5
        }
        db = Database(config)
        assert db is not None
    
    def test_execute(self):
        """测试执行SQL"""
        db = Database(self.config)
        # 测试执行简单SQL
        result = db.execute("SELECT 1")
        assert result is not None
        assert len(result) == 1
        assert result[0][0] == 1
    
    def test_execute_one(self):
        """测试执行SQL并返回单行结果"""
        db = Database(self.config)
        # 测试执行简单SQL
        result = db.execute_one("SELECT 1")
        assert result is not None
        assert result[0] == 1
    
    def test_execute_many(self):
        """测试批量执行SQL"""
        db = Database(self.config)
        # 创建临时表
        db.execute("CREATE TABLE IF NOT EXISTS test_batch (id SERIAL PRIMARY KEY, value INTEGER)")
        # 批量插入数据
        data = [(1,), (2,), (3,)]
        count = db.execute_many("INSERT INTO test_batch (value) VALUES (%s)", data)
        assert count >= 1
        # 清理临时表
        db.execute("DROP TABLE IF EXISTS test_batch")
    
    def test_table_exists(self):
        """测试表是否存在"""
        db = Database(self.config)
        # 测试不存在的表
        assert not db.table_exists("non_existent_table")
        # 创建临时表并测试
        db.execute("CREATE TABLE IF NOT EXISTS test_exists (id SERIAL PRIMARY KEY)")
        assert db.table_exists("test_exists")
        # 清理临时表
        db.execute("DROP TABLE IF EXISTS test_exists")
    
    def test_close_all(self):
        """测试关闭所有连接"""
        db = Database(self.config)
        db.close_all()


class TestDbConfig:
    def test_from_dict(self):
        """测试从字典创建数据库配置"""
        data = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd",
            "pool_min": 2,
            "pool_max": 20
        }
        config = DbConfig.from_dict(data)
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.database == "quant"
        assert config.user == "martin"
        assert config.password == "passw0rd"
        assert config.pool_min == 2
        assert config.pool_max == 20
    
    def test_to_dict(self):
        """测试转换为字典"""
        config = DbConfig(
            host="localhost",
            port=5432,
            database="quant",
            user="martin",
            password="passw0rd",
            pool_min=2,
            pool_max=20
        )
        data = config.to_dict()
        assert data["host"] == "localhost"
        assert data["port"] == 5432
        assert data["database"] == "quant"
        assert data["user"] == "martin"
        assert data["password"] == "passw0rd"
        assert data["pool_min"] == 2
        assert data["pool_max"] == 20
    
    def test_pool_key(self):
        """测试连接池键生成"""
        config = DbConfig(
            host="localhost",
            port=5432,
            database="quant",
            user="martin"
        )
        pool_key = config._pool_key()
        assert pool_key == "localhost:5432:quant:martin"


class TestPlanDao:
    def setup_method(self):
        """每个测试方法执行前的设置"""
        self.config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
    
    def test_get_by_id(self):
        """测试根据ID获取计划"""
        db = Database(self.config)
        plan_dao = PlanDao(db)
        # 测试获取不存在的计划
        result = plan_dao.get_by_id(999999)
        assert result is None
    
    def test_get_by_params(self):
        """测试根据参数获取计划"""
        db = Database(self.config)
        plan_dao = PlanDao(db)
        # 测试获取不存在的计划
        result = plan_dao.get_by_params(
            "test_plan",
            "行情",
            "tushare",
            "timeline",
            "*",
            "today",
            "day"
        )
        assert result is None
    
    def test_create(self):
        """测试创建计划"""
        db = Database(self.config)
        plan_dao = PlanDao(db)
        try:
            # 创建测试计划
            plan_id = plan_dao.create(
                "test_plan",
                "tushare",
                "行情",
                "timeline",
                "*",
                "today",
                "day"
            )
            assert plan_id > 0
            # 清理测试数据
            db.execute("DELETE FROM jnl_plan WHERE id = %s", (plan_id,))
        finally:
            # 不关闭连接池，避免影响其他测试
            pass
    
    def test_update_status(self):
        """测试更新计划状态"""
        db = Database(self.config)
        plan_dao = PlanDao(db)
        try:
            # 创建测试计划
            plan_id = plan_dao.create(
                "test_plan",
                "tushare",
                "行情",
                "timeline",
                "*",
                "today",
                "day"
            )
            # 更新状态为running
            plan_dao.update_status(plan_id, "running")
            # 验证状态更新
            plan = plan_dao.get_by_id(plan_id)
            assert plan is not None
            assert plan["status"] == "running"
            # 清理测试数据
            db.execute("DELETE FROM jnl_plan WHERE id = %s", (plan_id,))
        finally:
            # 不关闭连接池，避免影响其他测试
            pass


class TestStepDao:
    def setup_method(self):
        """每个测试方法执行前的设置"""
        self.config = {
            "host": "localhost",
            "port": 5432,
            "database": "quant",
            "user": "martin",
            "password": "passw0rd"
        }
    
    def test_claim_step(self):
        """测试获取并锁定步骤"""
        db = Database(self.config)
        step_dao = StepDao(db)
        # 测试获取不存在的步骤
        result = step_dao.claim_step(999999, "jnl_timeline_period")
        assert result is None
    
    def test_get_processing_step(self):
        """测试获取处理中的步骤"""
        db = Database(self.config)
        step_dao = StepDao(db)
        # 测试获取不存在的步骤
        result = step_dao.get_processing_step(999999, "jnl_timeline_period")
        assert result is None
    
    def test_count_by_status(self):
        """测试按状态计数"""
        db = Database(self.config)
        step_dao = StepDao(db)
        # 测试计数不存在的计划
        count = step_dao.count_by_status(999999, "jnl_timeline_period", ("pending",))
        assert count == 0
    
    def test_count_pending(self):
        """测试计数待处理步骤"""
        db = Database(self.config)
        step_dao = StepDao(db)
        # 测试计数不存在的计划
        count = step_dao.count_pending(999999, "jnl_timeline_period")
        assert count == 0
    
    def test_insert_step(self):
        """测试插入步骤"""
        db = Database(self.config)
        step_dao = StepDao(db)
        try:
            # 创建测试计划
            plan_dao = PlanDao(db)
            plan_id = plan_dao.create(
                "test_plan",
                "tushare",
                "行情",
                "timeline",
                "*",
                "today",
                "day"
            )
            # 插入测试步骤
            step_dao.insert_step(
                "jnl_timeline_period",
                plan_id,
                period="D",
                timeline_date="2026-03-25",
                status="pending"
            )
            # 清理测试数据
            db.execute("DELETE FROM jnl_timeline_period WHERE plan_id = %s", (plan_id,))
            db.execute("DELETE FROM jnl_plan WHERE id = %s", (plan_id,))
        finally:
            # 不关闭连接池，避免影响其他测试
            pass
    
    def test_batch_insert_steps(self):
        """测试批量插入步骤"""
        db = Database(self.config)
        step_dao = StepDao(db)
        try:
            # 创建测试计划
            plan_dao = PlanDao(db)
            plan_id = plan_dao.create(
                "test_plan",
                "tushare",
                "行情",
                "timeline",
                "*",
                "today",
                "day"
            )
            # 批量插入测试步骤
            steps = [
                {"period": "D", "timeline_date": "2026-03-25", "status": "pending"},
                {"period": "D", "timeline_date": "2026-03-24", "status": "pending"}
            ]
            count = step_dao.batch_insert_steps("jnl_timeline_period", plan_id, steps)
            assert count >= 1
            # 清理测试数据
            db.execute("DELETE FROM jnl_timeline_period WHERE plan_id = %s", (plan_id,))
            db.execute("DELETE FROM jnl_plan WHERE id = %s", (plan_id,))
        finally:
            # 不关闭连接池，避免影响其他测试
            pass
    
    def test_get_all_trading_days(self):
        """测试获取所有交易日"""
        db = Database(self.config)
        # 测试获取交易日（方法已移到 Database 类）
        days = db.get_all_trading_days()
        assert isinstance(days, set)
