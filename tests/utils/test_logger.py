"""
日志模块测试
"""
import pytest
import os
import sys
import json
import time
from pathlib import Path
from src.utils.logger import (
    setup_logging, get_logger, LoggerConfig, StructuredLog,
    log_execution_time, DEFAULT_LOG_LEVEL, DEFAULT_LOG_FORMAT
)


class TestLoggerConfig:
    """测试日志配置类"""
    
    def test_init_default(self):
        """测试默认初始化"""
        config = LoggerConfig()
        assert config.level == "INFO"
        assert config.console_output is True
        assert config.file_output is True
        assert config.rotation == "00:00"
        assert config.retention == "30 days"
        assert config.compression == "zip"
    
    def test_init_custom(self):
        """测试自定义初始化"""
        config = LoggerConfig(
            level="DEBUG",
            log_dir="test_logs",
            console_output=False,
            file_output=False,
            rotation="100 MB",
            retention="7 days",
            compression="gz"
        )
        assert config.level == "DEBUG"
        assert config.console_output is False
        assert config.file_output is False
        assert config.rotation == "100 MB"
        assert config.retention == "7 days"
        assert config.compression == "gz"


class TestSetupLogging:
    """测试日志设置函数"""
    
    def test_setup_logging_console_only(self):
        """测试仅控制台输出"""
        config = setup_logging(
            level="INFO",
            console_output=True,
            file_output=False
        )
        assert isinstance(config, LoggerConfig)
        assert config.level == "INFO"
    
    def test_setup_logging_file_only(self, tmp_path):
        """测试仅文件输出"""
        log_dir = tmp_path / "logs"
        config = setup_logging(
            level="DEBUG",
            log_dir=str(log_dir),
            console_output=False,
            file_output=True
        )
        assert config.log_dir.exists()
        assert (config.log_dir / "main.log").exists()
    
    def test_setup_logging_both(self, tmp_path):
        """测试控制台和文件同时输出"""
        log_dir = tmp_path / "logs"
        config = setup_logging(
            level="INFO",
            log_dir=str(log_dir),
            console_output=True,
            file_output=True
        )
        assert config.console_output is True
        assert config.file_output is True


class TestGetLogger:
    """测试获取日志记录器"""
    
    def test_get_logger_without_name(self):
        """测试获取无名称的日志记录器"""
        logger = get_logger()
        assert logger is not None
    
    def test_get_logger_with_name(self):
        """测试获取有名称的日志记录器"""
        logger = get_logger("test_module")
        assert logger is not None


class TestLogExecutionTime:
    """测试执行时间日志装饰器"""
    
    def test_log_execution_time_success(self, caplog):
        """测试成功记录执行时间"""
        setup_logging(level="DEBUG", console_output=True, file_output=False)
        
        @log_execution_time
        def test_func():
            time.sleep(0.01)
            return "result"
        
        result = test_func()
        assert result == "result"
    
    def test_log_execution_time_failure(self, caplog):
        """测试失败记录执行时间"""
        setup_logging(level="DEBUG", console_output=True, file_output=False)
        
        @log_execution_time
        def test_func():
            time.sleep(0.01)
            raise ValueError("test error")
        
        with pytest.raises(ValueError):
            test_func()


class TestStructuredLog:
    """测试结构化日志"""
    
    def test_log_event(self, caplog):
        """测试记录事件"""
        setup_logging(level="INFO", console_output=True, file_output=False)
        
        StructuredLog.log_event(
            event_type="TEST_EVENT",
            message="Test message",
            extra_data={"key": "value"},
            level="INFO"
        )
    
    def test_log_task_start(self, caplog):
        """测试记录任务开始"""
        setup_logging(level="INFO", console_output=True, file_output=False)
        
        StructuredLog.log_task_start(
            task_name="test_task",
            task_id="test_001",
            extra_data={"param": "value"}
        )
    
    def test_log_task_end_success(self, caplog):
        """测试记录任务成功结束"""
        setup_logging(level="INFO", console_output=True, file_output=False)
        
        StructuredLog.log_task_end(
            task_name="test_task",
            task_id="test_001",
            success=True,
            duration=1.5,
            extra_data={"result": "success"}
        )
    
    def test_log_task_end_failure(self, caplog):
        """测试记录任务失败结束"""
        setup_logging(level="INFO", console_output=True, file_output=False)
        
        StructuredLog.log_task_end(
            task_name="test_task",
            task_id="test_001",
            success=False,
            duration=1.5,
            extra_data={"error": "test error"}
        )
    
    def test_log_db_operation(self, caplog):
        """测试记录数据库操作"""
        setup_logging(level="DEBUG", console_output=True, file_output=False)
        
        StructuredLog.log_db_operation(
            operation="INSERT",
            table="test_table",
            duration=0.1,
            rows_affected=10,
            extra_data={"sql": "INSERT INTO test_table VALUES (...)"}
        )
    
    def test_log_data_collection(self, caplog):
        """测试记录数据采集"""
        setup_logging(level="INFO", console_output=True, file_output=False)
        
        StructuredLog.log_data_collection(
            source="tushare",
            data_type="daily",
            records_count=100,
            duration=5.5,
            extra_data={"date": "2024-01-01"}
        )
