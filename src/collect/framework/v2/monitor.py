"""
监控和告警系统 - 监控采集执行过程
"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from enum import Enum

from .models import Job, Task, Step, JobStatus, TaskStatus, StepStatus


logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    """告警级别"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class Alert:
    """告警信息"""
    alert_id: str
    level: AlertLevel
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    job_id: Optional[str] = None
    task_id: Optional[str] = None
    step_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "level": self.level.value,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "job_id": self.job_id,
            "task_id": self.task_id,
            "step_id": self.step_id,
            "metadata": self.metadata,
        }


@dataclass
class Metric:
    """监控指标"""
    name: str
    value: Any
    timestamp: datetime = field(default_factory=datetime.now)
    job_id: Optional[str] = None
    task_id: Optional[str] = None
    step_id: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)


class AlertHandler(ABC):
    """告警处理器抽象接口"""
    
    @abstractmethod
    def handle(self, alert: Alert) -> None:
        """处理告警"""
        pass


class LogAlertHandler(AlertHandler):
    """日志告警处理器"""
    
    def handle(self, alert: Alert) -> None:
        log_func = {
            AlertLevel.INFO: logger.info,
            AlertLevel.WARNING: logger.warning,
            AlertLevel.ERROR: logger.error,
            AlertLevel.CRITICAL: logger.critical,
        }.get(alert.level, logger.error)
        
        log_func(f"[Alert] {alert.message} (job_id={alert.job_id}, task_id={alert.task_id}, step_id={alert.step_id})")


class CallbackAlertHandler(AlertHandler):
    """回调告警处理器"""
    
    def __init__(self, callback: Callable[[Alert], None]):
        self.callback = callback
    
    def handle(self, alert: Alert) -> None:
        try:
            self.callback(alert)
        except Exception as e:
            logger.error(f"Callback alert handler failed: {e}")


class Monitor:
    """监控器 - 跟踪采集执行状态"""
    
    def __init__(self):
        self._alerts: List[Alert] = []
        self._metrics: List[Metric] = []
        self._alert_handlers: List[AlertHandler] = []
        self._lock = threading.RLock()
        
        self._job_states: Dict[str, Dict[str, Any]] = {}
        self._task_states: Dict[str, Dict[str, Any]] = {}
        self._step_states: Dict[str, Dict[str, Any]] = {}
        
        self.register_alert_handler(LogAlertHandler())
    
    def register_alert_handler(self, handler: AlertHandler) -> None:
        """注册告警处理器"""
        with self._lock:
            self._alert_handlers.append(handler)
            logger.info(f"Registered alert handler: {handler.__class__.__name__}")
    
    def unregister_alert_handler(self, handler: AlertHandler) -> None:
        """注销告警处理器"""
        with self._lock:
            if handler in self._alert_handlers:
                self._alert_handlers.remove(handler)
                logger.info(f"Unregistered alert handler: {handler.__class__.__name__}")
    
    def alert(
        self,
        level: AlertLevel,
        message: str,
        job_id: Optional[str] = None,
        task_id: Optional[str] = None,
        step_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Alert:
        """发送告警"""
        import uuid
        
        alert = Alert(
            alert_id=str(uuid.uuid4()),
            level=level,
            message=message,
            job_id=job_id,
            task_id=task_id,
            step_id=step_id,
            metadata=metadata or {}
        )
        
        with self._lock:
            self._alerts.append(alert)
            
            if len(self._alerts) > 10000:
                self._alerts = self._alerts[-5000:]
        
        for handler in self._alert_handlers:
            try:
                handler.handle(alert)
            except Exception as e:
                logger.error(f"Alert handler failed: {e}")
        
        return alert
    
    def record_metric(
        self,
        name: str,
        value: Any,
        job_id: Optional[str] = None,
        task_id: Optional[str] = None,
        step_id: Optional[str] = None,
        tags: Optional[Dict[str, str]] = None
    ) -> Metric:
        """记录指标"""
        metric = Metric(
            name=name,
            value=value,
            job_id=job_id,
            task_id=task_id,
            step_id=step_id,
            tags=tags or {}
        )
        
        with self._lock:
            self._metrics.append(metric)
            
            if len(self._metrics) > 100000:
                self._metrics = self._metrics[-50000:]
        
        return metric
    
    def track_job(self, job: Job) -> None:
        """跟踪作业状态"""
        with self._lock:
            self._job_states[job.job_id] = {
                "job_id": job.job_id,
                "name": job.name,
                "status": job.status.value,
                "progress": job.get_progress(),
                "created_at": job.created_at.isoformat(),
                "started_at": job.started_at.isoformat() if job.started_at else None,
                "finished_at": job.finished_at.isoformat() if job.finished_at else None,
                "duration": job.get_duration(),
                "task_count": len(job.tasks),
                "last_updated": datetime.now().isoformat(),
            }
            
            if job.status == JobStatus.FAILED:
                self.alert(
                    level=AlertLevel.ERROR,
                    message=f"Job failed: {job.name} - {job.error_message}",
                    job_id=job.job_id,
                    metadata={"error": job.error_message}
                )
            elif job.status == JobStatus.COMPLETED:
                self.alert(
                    level=AlertLevel.INFO,
                    message=f"Job completed: {job.name}",
                    job_id=job.job_id
                )
            
            self.record_metric(
                name="job_status",
                value=job.status.value,
                job_id=job.job_id,
                tags={"job_name": job.name}
            )
    
    def track_task(self, task: Task) -> None:
        """跟踪任务状态"""
        with self._lock:
            self._task_states[task.task_id] = {
                "task_id": task.task_id,
                "name": task.name,
                "job_id": task.job_id,
                "status": task.status.value,
                "progress": task.get_progress(),
                "created_at": task.created_at.isoformat(),
                "started_at": task.started_at.isoformat() if task.started_at else None,
                "finished_at": task.finished_at.isoformat() if task.finished_at else None,
                "duration": task.get_duration(),
                "step_count": len(task.steps),
                "last_updated": datetime.now().isoformat(),
            }
            
            if task.status == TaskStatus.FAILED:
                self.alert(
                    level=AlertLevel.WARNING,
                    message=f"Task failed: {task.name} - {task.error_message}",
                    job_id=task.job_id,
                    task_id=task.task_id,
                    metadata={"error": task.error_message}
                )
            
            self.record_metric(
                name="task_status",
                value=task.status.value,
                job_id=task.job_id,
                task_id=task.task_id,
                tags={"task_name": task.name}
            )
    
    def track_step(self, step: Step) -> None:
        """跟踪步骤状态"""
        with self._lock:
            self._step_states[step.step_id] = {
                "step_id": step.step_id,
                "name": step.name,
                "task_id": step.task_id,
                "job_id": step.job_id,
                "status": step.status.value,
                "retry_count": step.retry_count,
                "created_at": step.created_at.isoformat(),
                "started_at": step.started_at.isoformat() if step.started_at else None,
                "finished_at": step.finished_at.isoformat() if step.finished_at else None,
                "duration": step.get_duration(),
                "records_read": step.records_read,
                "records_written": step.records_written,
                "records_failed": step.records_failed,
                "last_updated": datetime.now().isoformat(),
            }
            
            if step.status == StepStatus.FAILED:
                self.alert(
                    level=AlertLevel.WARNING,
                    message=f"Step failed: {step.name} - {step.error_message}",
                    job_id=step.job_id,
                    task_id=step.task_id,
                    step_id=step.step_id,
                    metadata={"error": step.error_message, "retry_count": step.retry_count}
                )
            elif step.status == StepStatus.RETRYING:
                self.alert(
                    level=AlertLevel.INFO,
                    message=f"Step retrying: {step.name} (attempt {step.retry_count + 1})",
                    job_id=step.job_id,
                    task_id=step.task_id,
                    step_id=step.step_id
                )
            
            if step.records_written > 0:
                self.record_metric(
                    name="records_written",
                    value=step.records_written,
                    job_id=step.job_id,
                    task_id=step.task_id,
                    step_id=step.step_id
                )
            
            if step.records_failed > 0:
                self.record_metric(
                    name="records_failed",
                    value=step.records_failed,
                    job_id=step.job_id,
                    task_id=step.task_id,
                    step_id=step.step_id
                )
    
    def get_job_state(self, job_id: str) -> Optional[Dict[str, Any]]:
        """获取作业状态"""
        with self._lock:
            return self._job_states.get(job_id)
    
    def get_task_state(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        with self._lock:
            return self._task_states.get(task_id)
    
    def get_step_state(self, step_id: str) -> Optional[Dict[str, Any]]:
        """获取步骤状态"""
        with self._lock:
            return self._step_states.get(step_id)
    
    def get_alerts(
        self,
        job_id: Optional[str] = None,
        level: Optional[AlertLevel] = None,
        limit: int = 100
    ) -> List[Alert]:
        """获取告警列表"""
        with self._lock:
            alerts = self._alerts.copy()
            
            if job_id:
                alerts = [a for a in alerts if a.job_id == job_id]
            
            if level:
                alerts = [a for a in alerts if a.level == level]
            
            return alerts[-limit:]
    
    def get_metrics(
        self,
        name: Optional[str] = None,
        job_id: Optional[str] = None,
        limit: int = 1000
    ) -> List[Metric]:
        """获取指标列表"""
        with self._lock:
            metrics = self._metrics.copy()
            
            if name:
                metrics = [m for m in metrics if m.name == name]
            
            if job_id:
                metrics = [m for m in metrics if m.job_id == job_id]
            
            return metrics[-limit:]
    
    def get_summary(self) -> Dict[str, Any]:
        """获取监控摘要"""
        with self._lock:
            job_status_counts = {}
            for state in self._job_states.values():
                status = state["status"]
                job_status_counts[status] = job_status_counts.get(status, 0) + 1
            
            alert_counts = {}
            for alert in self._alerts:
                level = alert.level.value
                alert_counts[level] = alert_counts.get(level, 0) + 1
            
            return {
                "total_jobs": len(self._job_states),
                "total_tasks": len(self._task_states),
                "total_steps": len(self._step_states),
                "job_status_counts": job_status_counts,
                "alert_counts": alert_counts,
                "total_alerts": len(self._alerts),
                "total_metrics": len(self._metrics),
            }


# 全局监控器实例
_monitor = Monitor()


def get_monitor() -> Monitor:
    """获取全局监控器"""
    return _monitor
