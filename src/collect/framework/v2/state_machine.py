"""
状态机 - 管理作业/任务/步骤的状态转换
"""

import logging
from typing import Dict, Set, Tuple, Optional
from dataclasses import dataclass

from .models import JobStatus, TaskStatus, StepStatus, Job, Task, Step


logger = logging.getLogger(__name__)


@dataclass
class StateTransition:
    """状态转换规则"""
    from_state: str
    to_state: str
    action: str


class StateMachine:
    """状态机基类"""
    
    def __init__(self):
        self._transitions: Dict[str, Set[str]] = {}
        self._action_handlers: Dict[Tuple[str, str], callable] = {}
        self._init_transitions()
    
    def _init_transitions(self):
        """初始化状态转换规则 - 子类实现"""
        pass
    
    def can_transition(self, from_state: str, to_state: str) -> bool:
        """检查是否可以从 from_state 转换到 to_state"""
        allowed = self._transitions.get(from_state, set())
        return to_state in allowed
    
    def transition(self, obj: any, to_state: str, **kwargs) -> bool:
        """执行状态转换"""
        from_state = obj.status.value if hasattr(obj.status, 'value') else obj.status
        
        if not self.can_transition(from_state, to_state):
            logger.warning(f"Invalid state transition: {from_state} -> {to_state}")
            return False
        
        handler_key = (from_state, to_state)
        if handler_key in self._action_handlers:
            self._action_handlers[handler_key](obj, **kwargs)
        
        return True
    
    def register_transition(self, from_state: str, to_state: str, handler: Optional[callable] = None):
        """注册状态转换"""
        if from_state not in self._transitions:
            self._transitions[from_state] = set()
        self._transitions[from_state].add(to_state)
        
        if handler:
            self._action_handlers[(from_state, to_state)] = handler


class JobStateMachine(StateMachine):
    """作业状态机"""
    
    def _init_transitions(self):
        self.register_transition(JobStatus.PENDING, JobStatus.RUNNING)
        self.register_transition(JobStatus.RUNNING, JobStatus.COMPLETED)
        self.register_transition(JobStatus.RUNNING, JobStatus.FAILED)
        self.register_transition(JobStatus.RUNNING, JobStatus.PAUSED)
        self.register_transition(JobStatus.RUNNING, JobStatus.CANCELLED)
        self.register_transition(JobStatus.PAUSED, JobStatus.RUNNING)
        self.register_transition(JobStatus.PAUSED, JobStatus.CANCELLED)
        self.register_transition(JobStatus.FAILED, JobStatus.RUNNING)
    
    def transition(self, job: Job, to_state: JobStatus, **kwargs) -> bool:
        """作业状态转换"""
        from_state = job.status
        
        if not self.can_transition(from_state.value, to_state.value):
            logger.warning(f"Invalid job state transition: {from_state} -> {to_state}")
            return False
        
        if to_state == JobStatus.RUNNING:
            job.mark_running()
        elif to_state == JobStatus.PAUSED:
            job.mark_paused()
        elif to_state == JobStatus.COMPLETED:
            job.mark_completed()
        elif to_state == JobStatus.FAILED:
            error_message = kwargs.get('error_message', 'Unknown error')
            job.mark_failed(error_message)
        elif to_state == JobStatus.CANCELLED:
            job.mark_cancelled()
        
        logger.info(f"Job {job.job_id} transitioned: {from_state} -> {to_state}")
        return True


class TaskStateMachine(StateMachine):
    """任务状态机"""
    
    def _init_transitions(self):
        self.register_transition(TaskStatus.PENDING, TaskStatus.WAITING)
        self.register_transition(TaskStatus.WAITING, TaskStatus.RUNNING)
        self.register_transition(TaskStatus.PENDING, TaskStatus.RUNNING)
        self.register_transition(TaskStatus.RUNNING, TaskStatus.COMPLETED)
        self.register_transition(TaskStatus.RUNNING, TaskStatus.FAILED)
        self.register_transition(TaskStatus.FAILED, TaskStatus.RUNNING)
        self.register_transition(TaskStatus.PENDING, TaskStatus.SKIPPED)
    
    def transition(self, task: Task, to_state: TaskStatus, **kwargs) -> bool:
        """任务状态转换"""
        from_state = task.status
        
        if not self.can_transition(from_state.value, to_state.value):
            logger.warning(f"Invalid task state transition: {from_state} -> {to_state}")
            return False
        
        if to_state == TaskStatus.WAITING:
            task.mark_waiting()
        elif to_state == TaskStatus.RUNNING:
            task.mark_running()
        elif to_state == TaskStatus.COMPLETED:
            task.mark_completed()
        elif to_state == TaskStatus.FAILED:
            error_message = kwargs.get('error_message', 'Unknown error')
            task.mark_failed(error_message)
        elif to_state == TaskStatus.SKIPPED:
            task.mark_skipped()
        
        logger.info(f"Task {task.task_id} transitioned: {from_state} -> {to_state}")
        return True


class StepStateMachine(StateMachine):
    """步骤状态机"""
    
    def _init_transitions(self):
        self.register_transition(StepStatus.PENDING, StepStatus.QUEUED)
        self.register_transition(StepStatus.QUEUED, StepStatus.RUNNING)
        self.register_transition(StepStatus.PENDING, StepStatus.RUNNING)
        self.register_transition(StepStatus.RUNNING, StepStatus.COMPLETED)
        self.register_transition(StepStatus.RUNNING, StepStatus.FAILED)
        self.register_transition(StepStatus.FAILED, StepStatus.RETRYING)
        self.register_transition(StepStatus.RETRYING, StepStatus.RUNNING)
        self.register_transition(StepStatus.RETRYING, StepStatus.FAILED)
    
    def transition(self, step: Step, to_state: StepStatus, **kwargs) -> bool:
        """步骤状态转换"""
        from_state = step.status
        
        if not self.can_transition(from_state.value, to_state.value):
            logger.warning(f"Invalid step state transition: {from_state} -> {to_state}")
            return False
        
        if to_state == StepStatus.QUEUED:
            step.mark_queued()
        elif to_state == StepStatus.RUNNING:
            step.mark_running()
        elif to_state == StepStatus.COMPLETED:
            records_written = kwargs.get('records_written', 0)
            records_read = kwargs.get('records_read', 0)
            step.mark_completed(records_written, records_read)
        elif to_state == StepStatus.FAILED:
            error_message = kwargs.get('error_message', 'Unknown error')
            step.mark_failed(error_message)
        elif to_state == StepStatus.RETRYING:
            step.mark_retrying()
        
        logger.info(f"Step {step.step_id} transitioned: {from_state} -> {to_state}")
        return True


# 全局状态机实例
_job_state_machine = JobStateMachine()
_task_state_machine = TaskStateMachine()
_step_state_machine = StepStateMachine()


def get_job_state_machine() -> JobStateMachine:
    """获取作业状态机"""
    return _job_state_machine


def get_task_state_machine() -> TaskStateMachine:
    """获取任务状态机"""
    return _task_state_machine


def get_step_state_machine() -> StepStateMachine:
    """获取步骤状态机"""
    return _step_state_machine
