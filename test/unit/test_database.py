"""Database 模块测试用例"""
import pytest
from unittest.mock import Mock, MagicMock, patch, mock_open
from datetime import date, datetime

from collect.database import DbConfig, Database, PlanDao, StepDao


class TestDbConfig:
    """DbConfig 测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = DbConfig()
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.database == "quant"
        assert config.user == "postgres"
        assert config.password == ""

    def test_from_dict(self):
        """测试从字典创建"""
        config_dict = {
            "host": "192.168.1.1",
            "port": 5433,
            "database": "test_db",
            "user": "test_user",
            "password": "test_pass"
        }
        config = DbConfig.from_dict(config_dict)
        assert config.host == "192.168.1.1"
        assert config.port == 5433
        assert config.database == "test_db"
        assert config.user == "test_user"
        assert config.password == "test_pass"

    def test_from_dict_with_defaults(self):
        """测试从字典创建 - 使用默认值"""
        config_dict = {"host": "custom_host"}
        config = DbConfig.from_dict(config_dict)
        assert config.host == "custom_host"
        assert config.port == 5432

    def test_to_dict(self):
        """测试转换为字典"""
        config = DbConfig(
            host="test_host",
            port=5433,
            database="test_db",
            user="test_user",
            password="test_pass"
        )
        result = config.to_dict()
        assert result["host"] == "test_host"
        assert result["port"] == 5433
        assert result["database"] == "test_db"


class TestDatabase:
    """Database 测试"""

    @pytest.fixture
    def mock_psycopg2(self):
        """Mock psycopg2"""
        with patch('collect.database.psycopg2') as mock:
            yield mock

    @pytest.fixture
    def db(self, mock_psycopg2):
        """创建 Database 实例"""
        config = {
            "host": "localhost",
            "port": 5432,
            "database": "test",
            "user": "test",
            "password": "test"
        }
        return Database(config)

    def test_init(self, db):
        """测试初始化"""
        assert isinstance(db._config, DbConfig)
        assert db._config.host == "localhost"

    def test_config_property(self, db):
        """测试 config 属性"""
        config = db.config
        assert config["host"] == "localhost"
        assert config["port"] == 5432

    def test_get_connection(self, db, mock_psycopg2):
        """测试获取连接"""
        mock_conn = Mock()
        mock_psycopg2.connect.return_value = mock_conn
        
        with db.get_connection() as conn:
            assert conn is mock_conn
        
        mock_psycopg2.connect.assert_called_once()

    def test_get_connection_rollback(self, db, mock_psycopg2):
        """测试连接回滚"""
        mock_conn = Mock()
        mock_psycopg2.connect.return_value = mock_conn
        
        with pytest.raises(Exception):
            with db.get_connection() as conn:
                raise Exception("Test error")
        
        mock_conn.rollback.assert_called_once()
        mock_conn.close.assert_called_once()

    def test_get_cursor(self, db, mock_psycopg2):
        """测试获取游标"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        with db.get_cursor() as cursor:
            assert cursor is mock_cursor
        
        mock_cursor.close.assert_called_once()

    def test_execute_with_results(self, db, mock_psycopg2):
        """测试执行 SQL - 有结果"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.description = [("col1",), ("col2",)]
        mock_cursor.fetchall.return_value = [(1, 2), (3, 4)]
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        result = db.execute("SELECT * FROM test")
        assert result == [(1, 2), (3, 4)]

    def test_execute_no_results(self, db, mock_psycopg2):
        """测试执行 SQL - 无结果"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.description = None
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        result = db.execute("UPDATE test SET col = 1")
        assert result is None

    def test_execute_with_params(self, db, mock_psycopg2):
        """测试执行 SQL - 带参数"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.description = None
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        db.execute("INSERT INTO test VALUES (%s, %s)", (1, 2))
        mock_cursor.execute.assert_called_once_with("INSERT INTO test VALUES (%s, %s)", (1, 2))

    def test_execute_many(self, db, mock_psycopg2):
        """测试批量执行"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.rowcount = 2
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        params_list = [(1, 2), (3, 4)]
        result = db.execute_many("INSERT INTO test VALUES (%s, %s)", params_list)
        
        mock_cursor.executemany.assert_called_once()
        assert result == 2

    def test_execute_one(self, db, mock_psycopg2):
        """测试执行单条"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (1, 2)
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        result = db.execute_one("SELECT * FROM test WHERE id = %s", (1,))
        assert result == (1, 2)

    def test_table_exists_true(self, db, mock_psycopg2):
        """测试表存在 - True"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (True,)
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        result = db.table_exists("test_table")
        assert result is True

    def test_table_exists_false(self, db, mock_psycopg2):
        """测试表存在 - False"""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (False,)
        mock_psycopg2.connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        
        result = db.table_exists("nonexistent_table")
        assert result is False


class TestPlanDao:
    """PlanDao 测试"""

    @pytest.fixture
    def mock_db(self):
        """Mock Database"""
        return Mock(spec=Database)

    @pytest.fixture
    def plan_dao(self, mock_db):
        """创建 PlanDao"""
        return PlanDao(mock_db)

    def test_init(self, plan_dao, mock_db):
        """测试初始化"""
        assert plan_dao._db is mock_db

    def test_get_by_id(self, plan_dao, mock_db):
        """测试根据ID查询"""
        mock_db.execute_one.return_value = (
            1, "test_plan", "baostock", "行情", "timeline", 
            "*", "today", "day", "running", 
            datetime.now(), datetime.now(), None
        )
        
        result = plan_dao.get_by_id(1)
        assert result is not None
        assert result["id"] == 1
        assert result["name"] == "test_plan"

    def test_get_by_id_not_found(self, plan_dao, mock_db):
        """测试根据ID查询 - 未找到"""
        mock_db.execute_one.return_value = None
        
        result = plan_dao.get_by_id(999)
        assert result is None

    def test_get_by_params(self, plan_dao, mock_db):
        """测试根据参数查询"""
        mock_db.execute_one.return_value = (
            1, "test_plan", "baostock", "行情", "timeline", 
            "*", "today", "day", "running",
            datetime.now(), datetime.now(), None
        )
        
        result = plan_dao.get_by_params(
            "test_plan", "行情", "baostock", "timeline", "*", "today", "day"
        )
        assert result is not None
        assert result["source"] == "baostock"

    def test_get_by_params_not_found(self, plan_dao, mock_db):
        """测试根据参数查询 - 未找到"""
        mock_db.execute_one.return_value = None
        
        result = plan_dao.get_by_params(
            "test_plan", "行情", "baostock", "timeline", "nonexistent", "today", "day"
        )
        assert result is None

    def test_create(self, plan_dao, mock_db):
        """测试创建计划"""
        mock_db.execute_one.return_value = (1,)
        
        result = plan_dao.create(
            "test_plan", "baostock", "行情", "timeline",
            "*", "today", "day"
        )
        
        assert result == 1
        mock_db.execute_one.assert_called_once()

    def test_update_status_running(self, plan_dao, mock_db):
        """测试更新状态 - running"""
        plan_dao.update_status(1, "running")
        mock_db.execute.assert_called_once()

    def test_update_status_finished(self, plan_dao, mock_db):
        """测试更新状态 - finished"""
        plan_dao.update_status(1, "finished")
        mock_db.execute.assert_called_once()

    def test_update_status_other(self, plan_dao, mock_db):
        """测试更新状态 - 其他"""
        plan_dao.update_status(1, "paused")
        mock_db.execute.assert_called_once()


class TestStepDao:
    """StepDao 测试"""

    @pytest.fixture
    def mock_db(self):
        """Mock Database"""
        return Mock(spec=Database)

    @pytest.fixture
    def step_dao(self, mock_db):
        """创建 StepDao"""
        return StepDao(mock_db)

    def test_init(self, step_dao, mock_db):
        """测试初始化"""
        assert step_dao._db is mock_db

    def test_claim_step(self, step_dao, mock_db):
        """测试原子获取待处理步骤"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_db.get_connection = MagicMock()
        mock_db.get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = (
            1, 1, "600000.SH", "D", None,
            date.today(), date.today(), date.today(),
            "pending", 0, 0, 0, None,
            None, None, None, 0
        )
        
        result = step_dao.claim_step(1, "jnl_code_period")
        assert result is not None
        assert result["id"] == 1
        assert result["code"] == "600000.SH"

    def test_claim_step_not_found(self, step_dao, mock_db):
        """测试原子获取待处理步骤 - 未找到"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_db.get_connection = MagicMock()
        mock_db.get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = None
        
        result = step_dao.claim_step(999, "jnl_code_period")
        assert result is None

    def test_update_status_finish(self, step_dao, mock_db):
        """测试更新状态 - 完成"""
        step_dao.update_status(1, "jnl_code_period", "done", 100, is_finish=True)
        mock_db.execute.assert_called_once()

    def test_update_status_start(self, step_dao, mock_db):
        """测试更新状态 - 开始"""
        step_dao.update_status(1, "jnl_code_period", "processing", 50, is_start=True)
        mock_db.execute.assert_called_once()

    def test_update_status_default(self, step_dao, mock_db):
        """测试更新状态 - 默认"""
        step_dao.update_status(1, "jnl_code_period", "processing", 50)
        mock_db.execute.assert_called_once()

    def test_mark_error(self, step_dao, mock_db):
        """测试标记错误"""
        step_dao.mark_error(1, "jnl_code_period", "Test error")
        mock_db.execute.assert_called_once()

    def test_count_pending(self, step_dao, mock_db):
        """测试统计待处理数量"""
        mock_db.execute_one.return_value = (10,)
        
        result = step_dao.count_pending(1, "jnl_code_period")
        
        assert result == 10

    def test_count_pending_zero(self, step_dao, mock_db):
        """测试统计待处理数量 - 0"""
        mock_db.execute_one.return_value = (0,)
        
        result = step_dao.count_pending(999, "jnl_code_period")
        
        assert result == 0

    def test_insert_step(self, step_dao, mock_db):
        """测试插入步骤"""
        step_dao.insert_step("jnl_code_period", 1, code="600000.SH", period="D")
        mock_db.execute.assert_called_once()

    def test_insert_step_with_all_params(self, step_dao, mock_db):
        """测试插入步骤 - 全部参数"""
        step_dao.insert_step(
            "jnl_code_period", 1,
            code="600000.SH",
            period="D",
            timeline_start=date.today(),
            timeline_end=date.today(),
            status="pending"
        )
        mock_db.execute.assert_called_once()
