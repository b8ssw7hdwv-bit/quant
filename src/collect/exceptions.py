"""
量化采集模块异常体系

所有采集相关异常的基类和子类定义
"""
from typing import Optional, Dict, Any


class QuantCollectError(Exception):
    """采集模块异常基类"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "details": self.details
        }


# ============================================================================
# Reader 相关异常
# ============================================================================

class DataFetchError(QuantCollectError):
    """数据获取失败"""
    pass


class DataSourceError(QuantCollectError):
    """数据源连接或认证失败"""
    pass


class RateLimitError(QuantCollectError):
    """触发数据源限流"""
    pass


class MockDataNotFoundError(QuantCollectError):
    """Mock 数据文件未找到"""
    pass


# ============================================================================
# Mapper 相关异常
# ============================================================================

class DataValidationError(QuantCollectError):
    """数据验证失败"""
    pass


class DataTransformError(QuantCollectError):
    """数据转换失败"""
    pass


class MappingConfigError(QuantCollectError):
    """映射配置错误"""
    pass


# ============================================================================
# Writer 相关异常
# ============================================================================

class DatabaseWriteError(QuantCollectError):
    """数据库写入失败"""
    pass


class DatabaseConnectionError(QuantCollectError):
    """数据库连接失败"""
    pass


class DuplicateDataError(QuantCollectError):
    """重复数据错误"""
    pass


# ============================================================================
# Context 相关异常
# ============================================================================

class ContextError(QuantCollectError):
    """上下文操作失败"""
    pass


class StepNotFoundError(QuantCollectError):
    """步骤未找到"""
    pass


class PlanNotFoundError(QuantCollectError):
    """计划未找到"""
    pass


# ============================================================================
# Collector 相关异常
# ============================================================================

class CollectorError(QuantCollectError):
    """采集器执行失败"""
    pass


class CollectorConfigError(QuantCollectError):
    """采集器配置错误"""
    pass


class CollectorStateError(QuantCollectError):
    """采集器状态错误"""
    pass


# ============================================================================
# 重试相关异常
# ============================================================================

class RetryExhaustedError(QuantCollectError):
    """重试次数耗尽"""
    pass


class RetryableError(QuantCollectError):
    """可重试的错误"""
    pass
