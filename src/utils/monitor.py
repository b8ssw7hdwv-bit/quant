"""
监控模块

提供任务执行监控和性能指标收集功能，支持：
- 任务执行监控（开始、结束、异常）
- 性能指标收集（执行时间、成功率等）
- 实时监控数据存储和查询
"""
import time
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field, asdict
from collections import defaultdict
import threading
from pathlib import Path

from .logger import get_logger, StructuredLog

logger = get_logger("monitor")


@dataclass
class TaskExecutionRecord:
    """任务执行记录"""
    task_name: str
    task_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str = "running"  # running, success, failed
    duration: float = 0.0
    error_message: Optional[str] = None
    extra_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "task_name": self.task_name,
            "task_id": self.task_id,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status,
            "duration": self.duration,
            "error_message": self.error_message,
            "extra_data": self.extra_data,
        }


@dataclass
class PerformanceMetrics:
    """性能指标"""
    total_tasks: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    total_duration: float = 0.0
    avg_duration: float = 0.0
    min_duration: float = float('inf')
    max_duration: float = 0.0
    success_rate: float = 0.0
    
    def update(self, duration: float, success: bool):
        """更新指标"""
        self.total_tasks += 1
        self.total_duration += duration
        
        if success:
            self.successful_tasks += 1
        else:
            self.failed_tasks += 1
        
        self.min_duration = min(self.min_duration, duration)
        self.max_duration = max(self.max_duration, duration)
        self.avg_duration = self.total_duration / self.total_tasks
        self.success_rate = self.successful_tasks / self.total_tasks
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "total_tasks": self.total_tasks,
            "successful_tasks": self.successful_tasks,
            "failed_tasks": self.failed_tasks,
            "total_duration": f"{self.total_duration:.3f}s",
            "avg_duration": f"{self.avg_duration:.3f}s",
            "min_duration": f"{self.min_duration:.3f}s" if self.min_duration != float('inf') else "N/A",
            "max_duration": f"{self.max_duration:.3f}s",
            "success_rate": f"{self.success_rate * 100:.2f}%",
        }


class TaskMonitor:
    """任务监控器"""
    
    def __init__(self, max_history: int = 1000):
        """
        初始化任务监控器
        
        Args:
            max_history: 最大历史记录数
        """
        self.max_history = max_history
        self._records: List[TaskExecutionRecord] = []
        self._metrics: Dict[str, PerformanceMetrics] = defaultdict(PerformanceMetrics)
        self._running_tasks: Dict[str, TaskExecutionRecord] = {}
        self._lock = threading.RLock()
        
        logger.info(f"任务监控器已初始化 | 最大历史记录: {max_history}")
    
    def start_task(self, task_name: str, task_id: str = None, extra_data: dict = None) -> str:
        """
        开始监控任务
        
        Args:
            task_name: 任务名称
            task_id: 任务ID（如果不提供则自动生成）
            extra_data: 额外数据
            
        Returns:
            task_id: 任务ID
        """
        if task_id is None:
            task_id = f"{task_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{id(task_name)}"
        
        record = TaskExecutionRecord(
            task_name=task_name,
            task_id=task_id,
            start_time=datetime.now(),
            extra_data=extra_data or {},
        )
        
        with self._lock:
            self._running_tasks[task_id] = record
        
        # 记录结构化日志
        StructuredLog.log_task_start(task_name, task_id, extra_data)
        logger.info(f"任务开始 | {task_name} | ID: {task_id}")
        
        return task_id
    
    def end_task(self, task_id: str, success: bool = True, error_message: str = None, extra_data: dict = None):
        """
        结束任务监控
        
        Args:
            task_id: 任务ID
            success: 是否成功
            error_message: 错误信息
            extra_data: 额外数据
        """
        with self._lock:
            if task_id not in self._running_tasks:
                logger.warning(f"任务未找到 | ID: {task_id}")
                return
            
            record = self._running_tasks.pop(task_id)
            record.end_time = datetime.now()
            record.status = "success" if success else "failed"
            record.duration = (record.end_time - record.start_time).total_seconds()
            record.error_message = error_message
            
            if extra_data:
                record.extra_data.update(extra_data)
            
            # 添加到历史记录
            self._records.append(record)
            if len(self._records) > self.max_history:
                self._records.pop(0)
            
            # 更新性能指标
            self._metrics[record.task_name].update(record.duration, success)
        
        # 记录结构化日志
        StructuredLog.log_task_end(
            record.task_name, 
            task_id, 
            success, 
            record.duration, 
            {"error_message": error_message} if error_message else None
        )
        
        if success:
            logger.info(f"任务成功 | {record.task_name} | ID: {task_id} | 耗时: {record.duration:.3f}s")
        else:
            logger.error(f"任务失败 | {record.task_name} | ID: {task_id} | 耗时: {record.duration:.3f}s | 错误: {error_message}")
    
    def get_running_tasks(self) -> List[TaskExecutionRecord]:
        """获取正在运行的任务"""
        with self._lock:
            return list(self._running_tasks.values())
    
    def get_task_history(self, task_name: str = None, limit: int = 100) -> List[TaskExecutionRecord]:
        """
        获取任务历史记录
        
        Args:
            task_name: 任务名称（如果为None则返回所有任务）
            limit: 返回记录数限制
            
        Returns:
            List[TaskExecutionRecord]: 任务执行记录列表
        """
        with self._lock:
            if task_name:
                records = [r for r in self._records if r.task_name == task_name]
            else:
                records = self._records.copy()
            
            return records[-limit:]
    
    def get_metrics(self, task_name: str = None) -> Dict[str, PerformanceMetrics]:
        """
        获取性能指标
        
        Args:
            task_name: 任务名称（如果为None则返回所有任务的指标）
            
        Returns:
            Dict[str, PerformanceMetrics]: 性能指标字典
        """
        with self._lock:
            if task_name:
                return {task_name: self._metrics.get(task_name, PerformanceMetrics())}
            else:
                return dict(self._metrics)
    
    def get_summary(self) -> dict:
        """获取监控摘要"""
        with self._lock:
            running_count = len(self._running_tasks)
            total_history = len(self._records)
            
            # 计算总体指标
            total_metrics = PerformanceMetrics()
            for metrics in self._metrics.values():
                total_metrics.total_tasks += metrics.total_tasks
                total_metrics.successful_tasks += metrics.successful_tasks
                total_metrics.failed_tasks += metrics.failed_tasks
                total_metrics.total_duration += metrics.total_duration
            
            if total_metrics.total_tasks > 0:
                total_metrics.avg_duration = total_metrics.total_duration / total_metrics.total_tasks
                total_metrics.success_rate = total_metrics.successful_tasks / total_metrics.total_tasks
            
            return {
                "running_tasks": running_count,
                "total_history": total_history,
                "overall_metrics": total_metrics.to_dict(),
                "task_metrics": {name: metrics.to_dict() for name, metrics in self._metrics.items()},
            }
    
    def clear_history(self):
        """清除历史记录"""
        with self._lock:
            self._records.clear()
            self._metrics.clear()
        logger.info("历史记录已清除")
    
    def export_metrics(self, file_path: str):
        """
        导出指标到文件
        
        Args:
            file_path: 文件路径
        """
        summary = self.get_summary()
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        
        logger.info(f"指标已导出到: {file_path}")


class MonitorDecorator:
    """监控装饰器"""
    
    def __init__(self, monitor: TaskMonitor, task_name: str = None):
        """
        初始化监控装饰器
        
        Args:
            monitor: 任务监控器
            task_name: 任务名称（如果不提供则使用函数名）
        """
        self.monitor = monitor
        self.task_name = task_name
    
    def __call__(self, func: Callable) -> Callable:
        """
        装饰器实现
        
        使用示例:
            monitor = TaskMonitor()
            
            @MonitorDecorator(monitor, "my_task")
            def my_function():
                pass
        """
        def wrapper(*args, **kwargs):
            task_name = self.task_name or func.__name__
            task_id = self.monitor.start_task(task_name)
            
            try:
                result = func(*args, **kwargs)
                self.monitor.end_task(task_id, success=True)
                return result
            except Exception as e:
                self.monitor.end_task(task_id, success=False, error_message=str(e))
                raise
        
        return wrapper


# 全局监控器实例
_global_monitor: Optional[TaskMonitor] = None


def get_global_monitor() -> Optional[TaskMonitor]:
    """获取全局监控器"""
    return _global_monitor


def set_global_monitor(monitor: TaskMonitor):
    """设置全局监控器"""
    global _global_monitor
    _global_monitor = monitor
    logger.info("全局监控器已设置")


def init_global_monitor(max_history: int = 1000) -> TaskMonitor:
    """
    初始化全局监控器
    
    Args:
        max_history: 最大历史记录数
        
    Returns:
        TaskMonitor: 监控器实例
    """
    global _global_monitor
    _global_monitor = TaskMonitor(max_history=max_history)
    return _global_monitor
