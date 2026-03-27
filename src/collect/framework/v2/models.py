"""
数据模型 - 作业/任务/步骤 三级模型
"""

import uuid
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, List


logger = logging.getLogger(__name__)


# ============================================================================
# 状态枚举
# ============================================================================

class JobStatus(str, Enum):
    """作业状态"""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"
    WAITING = "waiting"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class StepStatus(str, Enum):
    """步骤状态"""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


# ============================================================================
# 重试策略
# ============================================================================

@dataclass
class RetryPolicy:
    """重试策略"""
    max_retries: int = 3
    retry_delay: float = 1.0
    backoff_factor: float = 2.0
    max_delay: float = 60.0
    retryable_exceptions: List[type] = field(default_factory=list)
    
    def get_delay(self, attempt: int) -> float:
        """计算第 N 次重试的延迟"""
        delay = self.retry_delay * (self.backoff_factor ** attempt)
        return min(delay, self.max_delay)
    
    def is_retryable(self, exception: Exception) -> bool:
        """判断异常是否可重试"""
        if not self.retryable_exceptions:
            return True
        return any(isinstance(exception, t) for t in self.retryable_exceptions)


# ============================================================================
# Step 模型
# ============================================================================

@dataclass
class Step:
    """步骤 - 最小执行单元"""
    step_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    task_id: str = ""
    job_id: str = ""
    
    config: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    status: StepStatus = StepStatus.PENDING
    retry_count: int = 0
    max_retries: int = 3
    
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    # 执行统计
    records_read: int = 0
    records_written: int = 0
    records_failed: int = 0
    
    def __post_init__(self):
        if isinstance(self.status, str):
            self.status = StepStatus(self.status)
    
    def can_retry(self) -> bool:
        """是否可以重试"""
        return self.retry_count < self.max_retries
    
    def mark_queued(self) -> None:
        """标记为已排队"""
        self.status = StepStatus.QUEUED
    
    def mark_running(self) -> None:
        """标记为运行中"""
        self.status = StepStatus.RUNNING
        self.started_at = datetime.now()
    
    def mark_completed(self, records_written: int = 0, records_read: int = 0) -> None:
        """标记为已完成"""
        self.status = StepStatus.COMPLETED
        self.finished_at = datetime.now()
        self.records_written = records_written
        self.records_read = records_read
    
    def mark_failed(self, error_message: str) -> None:
        """标记为失败"""
        self.status = StepStatus.FAILED
        self.finished_at = datetime.now()
        self.error_message = error_message
    
    def mark_retrying(self) -> None:
        """标记为重试中"""
        self.status = StepStatus.RETRYING
        self.retry_count += 1
    
    def get_duration(self) -> Optional[float]:
        """获取执行时长（秒）"""
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "step_id": self.step_id,
            "name": self.name,
            "task_id": self.task_id,
            "job_id": self.job_id,
            "config": self.config,
            "metadata": self.metadata,
            "status": self.status.value,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "error_message": self.error_message,
            "records_read": self.records_read,
            "records_written": self.records_written,
            "records_failed": self.records_failed,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Step':
        """从字典创建"""
        return cls(
            step_id=data.get("step_id", str(uuid.uuid4())),
            name=data.get("name", ""),
            task_id=data.get("task_id", ""),
            job_id=data.get("job_id", ""),
            config=data.get("config", {}),
            metadata=data.get("metadata", {}),
            status=data.get("status", StepStatus.PENDING),
            retry_count=data.get("retry_count", 0),
            max_retries=data.get("max_retries", 3),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            finished_at=datetime.fromisoformat(data["finished_at"]) if data.get("finished_at") else None,
            error_message=data.get("error_message"),
            records_read=data.get("records_read", 0),
            records_written=data.get("records_written", 0),
            records_failed=data.get("records_failed", 0),
        )


# ============================================================================
# Task 模型
# ============================================================================

@dataclass
class Task:
    """任务 - 作业的子单元"""
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    job_id: str = ""
    
    config: Dict[str, Any] = field(default_factory=dict)
    steps: List[Step] = field(default_factory=list)
    
    status: TaskStatus = TaskStatus.PENDING
    dependencies: List[str] = field(default_factory=list)
    priority: int = 0
    
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    # 流水线配置
    pipeline_config: Dict[str, Any] = field(default_factory=dict)
    
    # 重试策略
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    
    def __post_init__(self):
        if isinstance(self.status, str):
            self.status = TaskStatus(self.status)
    
    def add_step(self, step: Step) -> None:
        """添加步骤"""
        step.task_id = self.task_id
        step.job_id = self.job_id
        self.steps.append(step)
    
    def get_steps(self) -> List[Step]:
        """获取所有步骤"""
        return self.steps
    
    def get_step(self, step_id: str) -> Optional[Step]:
        """根据ID获取步骤"""
        for step in self.steps:
            if step.step_id == step_id:
                return step
        return None
    
    def get_pending_steps(self) -> List[Step]:
        """获取待执行的步骤"""
        return [s for s in self.steps if s.status in (StepStatus.PENDING, StepStatus.QUEUED, StepStatus.RETRYING)]
    
    def get_completed_steps(self) -> List[Step]:
        """获取已完成的步骤"""
        return [s for s in self.steps if s.status == StepStatus.COMPLETED]
    
    def get_failed_steps(self) -> List[Step]:
        """获取失败的步骤"""
        return [s for s in self.steps if s.status == StepStatus.FAILED]
    
    def get_progress(self) -> float:
        """获取进度 (0.0 - 1.0)"""
        if not self.steps:
            return 0.0
        completed = len(self.get_completed_steps())
        return completed / len(self.steps)
    
    def mark_waiting(self) -> None:
        """标记为等待中"""
        self.status = TaskStatus.WAITING
    
    def mark_running(self) -> None:
        """标记为运行中"""
        self.status = TaskStatus.RUNNING
        self.started_at = datetime.now()
    
    def mark_completed(self) -> None:
        """标记为已完成"""
        self.status = TaskStatus.COMPLETED
        self.finished_at = datetime.now()
    
    def mark_failed(self, error_message: str) -> None:
        """标记为失败"""
        self.status = TaskStatus.FAILED
        self.finished_at = datetime.now()
        self.error_message = error_message
    
    def mark_skipped(self) -> None:
        """标记为已跳过"""
        self.status = TaskStatus.SKIPPED
        self.finished_at = datetime.now()
    
    def get_duration(self) -> Optional[float]:
        """获取执行时长（秒）"""
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "name": self.name,
            "job_id": self.job_id,
            "config": self.config,
            "steps": [s.to_dict() for s in self.steps],
            "status": self.status.value,
            "dependencies": self.dependencies,
            "priority": self.priority,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "error_message": self.error_message,
            "pipeline_config": self.pipeline_config,
            "retry_policy": {
                "max_retries": self.retry_policy.max_retries,
                "retry_delay": self.retry_policy.retry_delay,
                "backoff_factor": self.retry_policy.backoff_factor,
                "max_delay": self.retry_policy.max_delay,
            },
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """从字典创建"""
        task = cls(
            task_id=data.get("task_id", str(uuid.uuid4())),
            name=data.get("name", ""),
            job_id=data.get("job_id", ""),
            config=data.get("config", {}),
            status=data.get("status", TaskStatus.PENDING),
            dependencies=data.get("dependencies", []),
            priority=data.get("priority", 0),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            finished_at=datetime.fromisoformat(data["finished_at"]) if data.get("finished_at") else None,
            error_message=data.get("error_message"),
            pipeline_config=data.get("pipeline_config", {}),
        )
        
        retry_policy_data = data.get("retry_policy", {})
        task.retry_policy = RetryPolicy(
            max_retries=retry_policy_data.get("max_retries", 3),
            retry_delay=retry_policy_data.get("retry_delay", 1.0),
            backoff_factor=retry_policy_data.get("backoff_factor", 2.0),
            max_delay=retry_policy_data.get("max_delay", 60.0),
        )
        
        for step_data in data.get("steps", []):
            task.add_step(Step.from_dict(step_data))
        
        return task


# ============================================================================
# Job 模型
# ============================================================================

@dataclass
class Job:
    """作业 - 最高级别的抽象"""
    job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    
    config: Dict[str, Any] = field(default_factory=dict)
    tasks: List[Task] = field(default_factory=list)
    
    status: JobStatus = JobStatus.PENDING
    
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    # 执行策略
    execution_strategy: str = "parallel"
    max_concurrent_tasks: int = 5
    max_concurrent_steps: int = 10
    
    def __post_init__(self):
        if isinstance(self.status, str):
            self.status = JobStatus(self.status)
    
    def add_task(self, task: Task) -> None:
        """添加任务"""
        task.job_id = self.job_id
        self.tasks.append(task)
    
    def get_tasks(self) -> List[Task]:
        """获取所有任务"""
        return self.tasks
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """根据ID获取任务"""
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        return None
    
    def get_pending_tasks(self) -> List[Task]:
        """获取待执行的任务"""
        return [t for t in self.tasks if t.status in (TaskStatus.PENDING, TaskStatus.WAITING)]
    
    def get_runnable_tasks(self) -> List[Task]:
        """获取可执行的任务（依赖已完成）"""
        runnable = []
        for task in self.tasks:
            if task.status != TaskStatus.PENDING:
                continue
            
            dependencies_met = True
            for dep_id in task.dependencies:
                dep_task = self.get_task(dep_id)
                if not dep_task or dep_task.status != TaskStatus.COMPLETED:
                    dependencies_met = False
                    break
            
            if dependencies_met:
                runnable.append(task)
        
        return sorted(runnable, key=lambda t: -t.priority)
    
    def get_completed_tasks(self) -> List[Task]:
        """获取已完成的任务"""
        return [t for t in self.tasks if t.status == TaskStatus.COMPLETED]
    
    def get_failed_tasks(self) -> List[Task]:
        """获取失败的任务"""
        return [t for t in self.tasks if t.status == TaskStatus.FAILED]
    
    def get_progress(self) -> float:
        """获取进度 (0.0 - 1.0)"""
        if not self.tasks:
            return 0.0
        completed = len(self.get_completed_tasks())
        return completed / len(self.tasks)
    
    def mark_running(self) -> None:
        """标记为运行中"""
        self.status = JobStatus.RUNNING
        self.started_at = datetime.now()
    
    def mark_paused(self) -> None:
        """标记为已暂停"""
        self.status = JobStatus.PAUSED
    
    def mark_completed(self) -> None:
        """标记为已完成"""
        self.status = JobStatus.COMPLETED
        self.finished_at = datetime.now()
    
    def mark_failed(self, error_message: str) -> None:
        """标记为失败"""
        self.status = JobStatus.FAILED
        self.finished_at = datetime.now()
        self.error_message = error_message
    
    def mark_cancelled(self) -> None:
        """标记为已取消"""
        self.status = JobStatus.CANCELLED
        self.finished_at = datetime.now()
    
    def get_duration(self) -> Optional[float]:
        """获取执行时长（秒）"""
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "job_id": self.job_id,
            "name": self.name,
            "description": self.description,
            "config": self.config,
            "tasks": [t.to_dict() for t in self.tasks],
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "error_message": self.error_message,
            "execution_strategy": self.execution_strategy,
            "max_concurrent_tasks": self.max_concurrent_tasks,
            "max_concurrent_steps": self.max_concurrent_steps,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Job':
        """从字典创建"""
        job = cls(
            job_id=data.get("job_id", str(uuid.uuid4())),
            name=data.get("name", ""),
            description=data.get("description", ""),
            config=data.get("config", {}),
            status=data.get("status", JobStatus.PENDING),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            finished_at=datetime.fromisoformat(data["finished_at"]) if data.get("finished_at") else None,
            error_message=data.get("error_message"),
            execution_strategy=data.get("execution_strategy", "parallel"),
            max_concurrent_tasks=data.get("max_concurrent_tasks", 5),
            max_concurrent_steps=data.get("max_concurrent_steps", 10),
        )
        
        for task_data in data.get("tasks", []):
            job.add_task(Task.from_dict(task_data))
        
        return job
