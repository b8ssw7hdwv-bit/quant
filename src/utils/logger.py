"""
日志模块

提供统一的日志配置和管理功能，支持：
- 日志级别配置
- 日志轮转（按时间和大小）
- 多输出目标（控制台、文件）
- 结构化日志
"""
import os
import sys
from pathlib import Path
from typing import Optional, Union, List
from loguru import logger
import json
from datetime import datetime

# 默认日志配置
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_FORMAT = "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}"
DEFAULT_ROTATION = "00:00"  # 每天午夜轮转
DEFAULT_RETENTION = "30 days"  # 保留30天
DEFAULT_COMPRESSION = "zip"  # 压缩格式


class LoggerConfig:
    """日志配置类"""
    
    def __init__(
        self,
        level: str = DEFAULT_LOG_LEVEL,
        log_dir: str = "logs",
        console_output: bool = True,
        file_output: bool = True,
        rotation: str = DEFAULT_ROTATION,
        retention: str = DEFAULT_RETENTION,
        compression: str = DEFAULT_COMPRESSION,
        enqueue: bool = True,  # 异步写入，提高性能
        backtrace: bool = True,  # 记录异常回溯
        diagnose: bool = True,  # 记录异常诊断信息
    ):
        self.level = level.upper()
        self.log_dir = Path(log_dir)
        self.console_output = console_output
        self.file_output = file_output
        self.rotation = rotation
        self.retention = retention
        self.compression = compression
        self.enqueue = enqueue
        self.backtrace = backtrace
        self.diagnose = diagnose
        
        # 确保日志目录存在
        self.log_dir.mkdir(parents=True, exist_ok=True)


def setup_logging(
    level: str = DEFAULT_LOG_LEVEL,
    log_dir: str = "logs",
    console_output: bool = True,
    file_output: bool = True,
    rotation: str = DEFAULT_ROTATION,
    retention: str = DEFAULT_RETENTION,
    compression: str = DEFAULT_COMPRESSION,
    enqueue: bool = True,
    backtrace: bool = True,
    diagnose: bool = True,
) -> LoggerConfig:
    """
    配置日志系统
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: 日志文件目录
        console_output: 是否输出到控制台
        file_output: 是否输出到文件
        rotation: 日志轮转策略 (如 "00:00" 每天午夜, "100 MB" 按大小)
        retention: 日志保留时间 (如 "30 days")
        compression: 日志压缩格式 (如 "zip", "gz")
        enqueue: 是否使用异步写入
        backtrace: 是否记录异常回溯
        diagnose: 是否记录异常诊断信息
        
    Returns:
        LoggerConfig: 日志配置对象
    """
    config = LoggerConfig(
        level=level,
        log_dir=log_dir,
        console_output=console_output,
        file_output=file_output,
        rotation=rotation,
        retention=retention,
        compression=compression,
        enqueue=enqueue,
        backtrace=backtrace,
        diagnose=diagnose,
    )
    
    # 移除默认的处理器
    logger.remove()
    
    # 添加控制台输出
    if config.console_output:
        logger.add(
            sys.stderr,
            level=config.level,
            format=DEFAULT_LOG_FORMAT,
            colorize=True,
            enqueue=config.enqueue,
            backtrace=config.backtrace,
            diagnose=config.diagnose,
        )
    
    # 添加文件输出
    if config.file_output:
        # 主日志文件
        main_log_path = config.log_dir / "main.log"
        logger.add(
            str(main_log_path),
            level=config.level,
            format=DEFAULT_LOG_FORMAT,
            rotation=config.rotation,
            retention=config.retention,
            compression=config.compression,
            enqueue=config.enqueue,
            backtrace=config.backtrace,
            diagnose=config.diagnose,
            encoding="utf-8",
        )
        
        # 错误日志文件（单独记录错误级别以上的日志）
        error_log_path = config.log_dir / "error.log"
        logger.add(
            str(error_log_path),
            level="ERROR",
            format=DEFAULT_LOG_FORMAT,
            rotation=config.rotation,
            retention=config.retention,
            compression=config.compression,
            enqueue=config.enqueue,
            backtrace=config.backtrace,
            diagnose=config.diagnose,
            encoding="utf-8",
        )
        
        # 调试日志文件（单独记录调试信息）
        if config.level == "DEBUG":
            debug_log_path = config.log_dir / "debug.log"
            logger.add(
                str(debug_log_path),
                level="DEBUG",
                format=DEFAULT_LOG_FORMAT,
                rotation=config.rotation,
                retention=config.retention,
                compression=config.compression,
                enqueue=config.enqueue,
                backtrace=config.backtrace,
                diagnose=config.diagnose,
                encoding="utf-8",
            )
    
    logger.info(f"日志系统已配置完成 | 级别: {config.level} | 目录: {config.log_dir}")
    return config


def get_logger(name: str = None):
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称（通常为模块名）
        
    Returns:
        logger: 配置好的日志记录器
    """
    if name:
        return logger.bind(name=name)
    return logger


def log_execution_time(func):
    """
    装饰器：记录函数执行时间
    
    使用示例:
        @log_execution_time
        def my_function():
            pass
    """
    def wrapper(*args, **kwargs):
        import time
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            elapsed_time = time.time() - start_time
            logger.debug(f"函数 {func.__name__} 执行完成，耗时: {elapsed_time:.3f}秒")
            return result
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"函数 {func.__name__} 执行失败，耗时: {elapsed_time:.3f}秒，错误: {e}")
            raise
    return wrapper


class StructuredLog:
    """结构化日志记录器"""
    
    @staticmethod
    def log_event(
        event_type: str,
        message: str,
        extra_data: dict = None,
        level: str = "INFO"
    ):
        """
        记录结构化事件日志
        
        Args:
            event_type: 事件类型
            message: 日志消息
            extra_data: 额外的数据字典
            level: 日志级别
        """
        log_data = {
            "event_type": event_type,
            "message": message,
            "timestamp": datetime.now().isoformat(),
        }
        if extra_data:
            log_data["extra_data"] = extra_data
        
        log_func = getattr(logger, level.lower())
        log_func(f"[{event_type}] {message} | {json.dumps(extra_data, ensure_ascii=False) if extra_data else ''}")
    
    @staticmethod
    def log_task_start(task_name: str, task_id: str = None, extra_data: dict = None):
        """记录任务开始"""
        data = {"task_id": task_id} if task_id else {}
        if extra_data:
            data.update(extra_data)
        StructuredLog.log_event("TASK_START", f"任务开始: {task_name}", data, "INFO")
    
    @staticmethod
    def log_task_end(task_name: str, task_id: str = None, success: bool = True, duration: float = None, extra_data: dict = None):
        """记录任务结束"""
        data = {"task_id": task_id, "success": success} if task_id else {"success": success}
        if duration:
            data["duration"] = f"{duration:.3f}s"
        if extra_data:
            data.update(extra_data)
        
        level = "INFO" if success else "ERROR"
        status = "成功" if success else "失败"
        StructuredLog.log_event("TASK_END", f"任务结束: {task_name} - {status}", data, level)
    
    @staticmethod
    def log_db_operation(operation: str, table: str, duration: float = None, rows_affected: int = None, extra_data: dict = None):
        """记录数据库操作"""
        data = {"operation": operation, "table": table}
        if duration:
            data["duration"] = f"{duration:.3f}s"
        if rows_affected is not None:
            data["rows_affected"] = rows_affected
        if extra_data:
            data.update(extra_data)
        StructuredLog.log_event("DB_OPERATION", f"数据库操作: {operation} {table}", data, "DEBUG")
    
    @staticmethod
    def log_data_collection(source: str, data_type: str, records_count: int, duration: float = None, extra_data: dict = None):
        """记录数据采集"""
        data = {"source": source, "data_type": data_type, "records_count": records_count}
        if duration:
            data["duration"] = f"{duration:.3f}s"
        if extra_data:
            data.update(extra_data)
        StructuredLog.log_event("DATA_COLLECTION", f"数据采集: {source} {data_type} - {records_count}条", data, "INFO")


# 全局日志配置实例
_global_log_config: Optional[LoggerConfig] = None


def get_log_config() -> Optional[LoggerConfig]:
    """获取全局日志配置"""
    return _global_log_config


def set_log_config(config: LoggerConfig):
    """设置全局日志配置"""
    global _global_log_config
    _global_log_config = config
