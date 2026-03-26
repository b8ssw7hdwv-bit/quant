import os
import tempfile
from pathlib import Path
import pytest
from src.config import Config, DatabaseConfig, RetryConfig, RateLimitConfig, ThreadPoolConfig, ReaderConfig, MapperConfig, WriterConfig, StrategyConfig, CollectTaskConfig, SchedulerConfig

# 测试配置文件路径
TEST_CONFIG_PATH = Path(__file__).parent / "config.yaml"


class TestConfig:
    def test_load_config_from_file(self):
        """测试从文件加载配置"""
        config = Config.load(TEST_CONFIG_PATH)
        assert config is not None
        assert config.database is not None
        assert config.scheduler is not None
        assert len(config.collects) > 0
    
    def test_load_config_from_invalid_file(self):
        """测试加载无效配置文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write('invalid yaml content')
            temp_path = f.name
        
        try:
            config = Config.load(temp_path)
            assert config is not None
        finally:
            os.unlink(temp_path)
    
    def test_load_config_from_nonexistent_file(self):
        """测试加载不存在的配置文件"""
        config = Config.load('/nonexistent/path/config.yaml')
        assert config is not None
    
    def test_validate_config(self):
        """测试配置验证"""
        config = Config.load(TEST_CONFIG_PATH)
        errors = config.validate()
        assert isinstance(errors, list)
    
    def test_validate_config_with_errors(self):
        """测试配置验证（包含错误）"""
        # 创建一个包含错误的配置
        config = Config()
        
        # 1. 测试数据库配置错误
        config.database = DatabaseConfig(
            host="",
            database="",
            user="",
            port=0
        )
        
        # 2. 测试任务配置错误
        # 任务名称为空
        task1 = CollectTaskConfig(name="")
        config.collects.append(task1)
        
        # 任务reader.source为空
        task2 = CollectTaskConfig(
            name="test_task",
            reader=ReaderConfig(source="")
        )
        config.collects.append(task2)
        
        # 异步模式缺少线程池配置
        task3 = CollectTaskConfig(
            name="async_task",
            mode="async",
            async_mode="thread_pool"
        )
        config.collects.append(task3)
        
        # 3. 测试调度器配置错误
        config.scheduler = SchedulerConfig(
            db_url="mysql://user:pass@localhost:3306/db"
        )
        
        # 验证配置
        errors = config.validate()
        assert isinstance(errors, list)
        assert len(errors) > 0
        
        # 检查是否包含预期的错误消息
        assert any("Database host is required" in error for error in errors)
        assert any("Task 0: name is required" in error for error in errors)
        assert any("Task test_task: reader.source is required" in error for error in errors)
        assert any("Task async_task: thread_pool config required for async mode" in error for error in errors)
        assert any("Scheduler db_url must be postgresql://" in error for error in errors)
    
    def test_get_enabled_collects(self):
        """测试获取启用的采集任务"""
        config = Config.load(TEST_CONFIG_PATH)
        enabled_collects = config.get_enabled_collects()
        assert isinstance(enabled_collects, list)
    
    def test_get_collect(self):
        """测试根据名称获取采集任务"""
        config = Config.load(TEST_CONFIG_PATH)
        task = config.get_collect("股票历史日 K 时间线追溯_今年")
        assert task is not None
        assert task.name == "股票历史日 K 时间线追溯_今年"
    
    def test_to_collector_configs(self):
        """测试转换为Collector配置列表"""
        config = Config.load(TEST_CONFIG_PATH)
        collector_configs = config.to_collector_configs()
        assert isinstance(collector_configs, list)
        assert len(collector_configs) > 0


class TestDatabaseConfig:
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
        config = DatabaseConfig.from_dict(data)
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.database == "quant"
        assert config.user == "martin"
        assert config.password == "passw0rd"
        assert config.pool_min == 2
        assert config.pool_max == 20
    
    def test_to_dict(self):
        """测试转换为字典"""
        config = DatabaseConfig(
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
    
    def test_url_property(self):
        """测试数据库连接URL属性"""
        config = DatabaseConfig(
            host="localhost",
            port=5432,
            database="quant",
            user="martin",
            password="passw0rd"
        )
        url = config.url
        assert url == "postgresql://martin:passw0rd@localhost:5432/quant"
    
    def test_validate(self):
        """测试配置验证"""
        # 测试无效配置
        config = DatabaseConfig(
            host="",
            database="",
            user="",
            port=0
        )
        errors = config.validate()
        assert len(errors) > 0
        
        # 测试有效配置
        config = DatabaseConfig(
            host="localhost",
            port=5432,
            database="quant",
            user="martin"
        )
        errors = config.validate()
        assert len(errors) == 0


class TestRetryConfig:
    def test_from_dict(self):
        """测试从字典创建重试配置"""
        data = {
            "max_retries": 5,
            "delay": 2.0,
            "backoff_factor": 2.0,
            "max_delay": 60.0
        }
        config = RetryConfig.from_dict(data)
        assert config.max_retries == 5
        assert config.delay == 2.0
        assert config.backoff_factor == 2.0
        assert config.max_delay == 60.0


class TestRateLimitConfig:
    def test_from_dict(self):
        """测试从字典创建流控配置"""
        data = {
            "mode": "fixed_interval",
            "interval": 0.5
        }
        config = RateLimitConfig.from_dict(data)
        assert config.mode == "fixed_interval"
        assert config.interval == 0.5


class TestThreadPoolConfig:
    def test_from_dict(self):
        """测试从字典创建线程池配置"""
        data = {
            "core_size": 5,
            "max_size": 20,
            "queue_capacity": 100,
            "keep_alive": 300,
            "thread_name_prefix": "collect-",
            "rejected_policy": "caller_runs"
        }
        config = ThreadPoolConfig.from_dict(data)
        assert config.core_size == 5
        assert config.max_size == 20
        assert config.queue_capacity == 100
        assert config.keep_alive == 300
        assert config.thread_name_prefix == "collect-"
        assert config.rejected_policy == "caller_runs"


class TestReaderConfig:
    def test_from_dict(self):
        """测试从字典创建Reader配置"""
        data = {
            "source": "tushare",
            "type": "daily_stock",
            "enable": True,
            "mock_mode": True,
            "mock_data_dir": "data/input/daily/tushare",
            "interval": 0.5,
            "retry": {
                "max_retries": 5,
                "delay": 2.0
            },
            "rate_limit": {
                "mode": "fixed_interval",
                "interval": 0.5
            }
        }
        config = ReaderConfig.from_dict(data)
        assert config.source == "tushare"
        assert config.type == "daily_stock"
        assert config.enable == True
        assert config.mock_mode == True
        assert config.mock_data_dir == "data/input/daily/tushare"
        assert config.interval == 0.5
        assert config.retry is not None
        assert config.rate_limit is not None
    
    def test_to_dict(self):
        """测试转换为字典"""
        config = ReaderConfig(
            source="tushare",
            type="daily_stock",
            enable=True,
            mock_mode=True,
            mock_data_dir="data/input/daily/tushare",
            interval=0.5
        )
        data = config.to_dict()
        assert data["source"] == "tushare"
        assert data["type"] == "daily_stock"
        assert data["enable"] == True
        assert data["mock_mode"] == True
        assert data["mock_data_dir"] == "data/input/daily/tushare"
        assert data["interval"] == 0.5


class TestMapperConfig:
    def test_from_dict(self):
        """测试从字典创建Mapper配置"""
        data = {
            "type": "tushare_daily",
            "enable": True,
            "field_mappings": {
                "ts_code": "stock_code"
            }
        }
        config = MapperConfig.from_dict(data)
        assert config.type == "tushare_daily"
        assert config.enable == True
        assert config.field_mapping == {"ts_code": "stock_code"}


class TestWriterConfig:
    def test_from_dict(self):
        """测试从字典创建Writer配置"""
        data = {
            "type": "pg/daily_stock",
            "enable": True,
            "write_mode": "upsert",
            "batch_size": 1000,
            "use_copy": True,
            "conflict_columns": ["trade_date", "stock_code"]
        }
        config = WriterConfig.from_dict(data)
        assert config.type == "pg/daily_stock"
        assert config.enable == True
        assert config.write_mode == "upsert"
        assert config.batch_size == 1000
        assert config.use_copy == True
        assert config.conflict_columns == ["trade_date", "stock_code"]


class TestStrategyConfig:
    def test_from_dict(self):
        """测试从字典创建策略配置"""
        data = {
            "business_type": "行情",
            "matching": "timeline",
            "code_pattern": "*",
            "trade_date_pattern": "today",
            "timeline_cut": "day"
        }
        config = StrategyConfig.from_dict(data)
        assert config.business_type == "行情"
        assert config.matching == "timeline"
        assert config.code_pattern == "*"
        assert config.trade_date_pattern == "today"
        assert config.timeline_cut == "day"


class TestCollectTaskConfig:
    def test_from_dict(self):
        """测试从字典创建采集任务配置"""
        data = {
            "name": "股票今日日线",
            "enabled": True,
            "concurrent": True,
            "mode": "sync",
            "cron": "0 17 * * *",
            "strategy": {
                "business_type": "行情",
                "matching": "timeline",
                "trade_date_pattern": "today",
                "timeline_cut": "day"
            },
            "reader": {
                "source": "tushare",
                "type": "daily_stock"
            },
            "mapper": {
                "type": "tushare_daily"
            },
            "writer": {
                "type": "pg/daily_stock",
                "write_mode": "upsert"
            }
        }
        config = CollectTaskConfig.from_dict(data)
        assert config.name == "股票今日日线"
        assert config.enabled == True
        assert config.concurrent == True
        assert config.mode == "sync"
        assert config.cron == "0 17 * * *"
        assert config.strategy is not None
        assert config.reader is not None
        assert config.mapper is not None
        assert config.writer is not None
    
    def test_to_collector_dict(self):
        """测试转换为Collector配置字典"""
        data = {
            "name": "股票今日日线",
            "enabled": True,
            "concurrent": True,
            "mode": "sync",
            "strategy": {
                "business_type": "行情",
                "matching": "timeline",
                "trade_date_pattern": "today",
                "timeline_cut": "day"
            },
            "reader": {
                "source": "tushare",
                "type": "daily_stock"
            },
            "mapper": {
                "type": "tushare_daily"
            },
            "writer": {
                "type": "pg/daily_stock",
                "write_mode": "upsert"
            }
        }
        config = CollectTaskConfig.from_dict(data)
        db_config = DatabaseConfig()
        collector_dict = config.to_collector_dict(db_config, "work")
        assert collector_dict["name"] == "股票今日日线"
        assert collector_dict["concurrent"] == True
        assert collector_dict["mode"] == "sync"
        assert collector_dict["work_dir"] == "work"
        assert collector_dict["strategy"] is not None
        assert collector_dict["reader"] is not None
        assert collector_dict["mapper"] is not None
        assert collector_dict["writer"] is not None
