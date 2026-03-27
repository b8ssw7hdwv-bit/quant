"""
执行引擎 - 负责作业/任务/步骤的调度和执行
"""

import logging
import threading
import time
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional, Callable
from abc import ABC, abstractmethod
from queue import Queue

from .models import Job, Task, Step, JobStatus, TaskStatus, StepStatus, RetryPolicy
from .state_machine import get_job_state_machine, get_task_state_machine, get_step_state_machine
from .storage import StateStorage, MemoryStateStorage, get_default_storage
from .step_generator import get_step_generator_registry, StepGenerationContext
from .retry_manager import get_retry_manager
from .monitor import get_monitor, AlertLevel


logger = logging.getLogger(__name__)


class StepExecutor(ABC):
    """步骤执行器抽象接口"""
    
    @abstractmethod
    def execute(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """执行步骤"""
        pass


class DefaultStepExecutor(StepExecutor):
    """默认步骤执行器"""
    
    def __init__(self):
        self._handlers: Dict[str, Callable] = {}
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """注册默认的步骤处理器"""
        self.register_handler("validate_config", self._handle_validate_config)
        self.register_handler("read_csv", self._handle_read_csv)
        self.register_handler("fetch_api", self._handle_fetch_api)
        self.register_handler("read_source", self._handle_read_source)
        self.register_handler("transform", self._handle_transform)
        self.register_handler("validate_data", self._handle_validate_data)
        self.register_handler("write_database", self._handle_write_database)
        self.register_handler("write_file", self._handle_write_file)
        self.register_handler("write_data", self._handle_write_data)
        self.register_handler("default_collect", self._handle_default_collect)
    
    def register_handler(self, action: str, handler: Callable) -> None:
        """注册步骤处理器"""
        self._handlers[action] = handler
        logger.info(f"Registered step handler for action: {action}")
    
    def execute(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """执行步骤"""
        action = step.config.get("action", "default_collect")
        handler = self._handlers.get(action)
        
        if not handler:
            raise ValueError(f"No handler found for action: {action}")
        
        return handler(step, context)
    
    def _handle_validate_config(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理验证配置"""
        logger.info(f"Validating config for step: {step.name}")
        time.sleep(0.1)
        return {"valid": True, "records_read": 0, "records_written": 0}
    
    def _handle_read_csv(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理读取CSV"""
        file_path = step.config.get("file_path", "")
        logger.info(f"Reading CSV file: {file_path}")
        time.sleep(0.5)
        return {"records_read": 1000, "records_written": 0}
    
    def _handle_fetch_api(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理调用API"""
        url = step.config.get("url", "")
        logger.info(f"Fetching data from API: {url}")
        time.sleep(0.5)
        return {"records_read": 500, "records_written": 0}
    
    def _handle_read_source(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理读取数据源"""
        logger.info(f"Reading data source for step: {step.name}")
        time.sleep(0.3)
        return {"records_read": 100, "records_written": 0}
    
    def _handle_transform(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理数据转换"""
        logger.info(f"Transforming data for step: {step.name}")
        time.sleep(0.2)
        return {"records_read": 0, "records_written": 0}
    
    def _handle_validate_data(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理数据验证"""
        logger.info(f"Validating data for step: {step.name}")
        time.sleep(0.1)
        return {"records_read": 0, "records_written": 0}
    
    def _handle_write_database(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理写入数据库"""
        table = step.config.get("table", "")
        logger.info(f"Writing data to database table: {table}")
        time.sleep(0.3)
        return {"records_read": 0, "records_written": 1000}
    
    def _handle_write_file(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理写入文件"""
        path = step.config.get("path", "")
        logger.info(f"Writing data to file: {path}")
        time.sleep(0.2)
        return {"records_read": 0, "records_written": 500}
    
    def _handle_write_data(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理存储数据"""
        logger.info(f"Writing data for step: {step.name}")
        time.sleep(0.2)
        return {"records_read": 0, "records_written": 100}
    
    def _handle_default_collect(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理默认采集"""
        logger.info(f"Executing default collect for step: {step.name}")
        time.sleep(0.5)
        return {"records_read": 100, "records_written": 100}


class TaskExecutor:
    """任务执行器"""
    
    def __init__(
        self,
        step_executor: Optional[StepExecutor] = None,
        storage: Optional[StateStorage] = None
    ):
        self.step_executor = step_executor or DefaultStepExecutor()
        self.storage = storage or get_default_storage()
        self.step_state_machine = get_step_state_machine()
        self.task_state_machine = get_task_state_machine()
        self.retry_manager = get_retry_manager()
        self.monitor = get_monitor()
    
    def execute(self, task: Task, context: Dict[str, Any]) -> Task:
        """执行任务"""
        logger.info(f"Starting task execution: {task.name} ({task.task_id})")
        
        self.task_state_machine.transition(task, TaskStatus.RUNNING)
        self.monitor.track_task(task)
        self.storage.save_task(task)
        
        try:
            if not task.steps:
                self._generate_steps(task)
            
            for step in task.steps:
                if step.status in (StepStatus.COMPLETED, StepStatus.SKIPPED):
                    logger.debug(f"Skipping completed step: {step.name}")
                    continue
                
                self._execute_step(step, task, context)
                self.storage.save_task(task)
                
                if step.status == StepStatus.FAILED:
                    raise Exception(f"Step failed: {step.name} - {step.error_message}")
            
            self.task_state_machine.transition(task, TaskStatus.COMPLETED)
            logger.info(f"Task completed: {task.name}")
            
        except Exception as e:
            error_message = str(e)
            logger.error(f"Task failed: {task.name} - {error_message}")
            self.task_state_machine.transition(task, TaskStatus.FAILED, error_message=error_message)
        
        self.monitor.track_task(task)
        self.storage.save_task(task)
        
        return task
    
    def _generate_steps(self, task: Task) -> None:
        """生成任务的步骤"""
        registry = get_step_generator_registry()
        
        context = StepGenerationContext(
            task=task,
            job_config=task.config.get("job_config", {}),
            task_config=task.config,
            existing_steps=[]
        )
        
        steps = registry.generate_steps(context)
        for step in steps:
            task.add_step(step)
        
        logger.info(f"Generated {len(steps)} steps for task: {task.name}")
    
    def _execute_step(self, step: Step, task: Task, context: Dict[str, Any]) -> Step:
        """执行单个步骤"""
        logger.info(f"Executing step: {step.name} ({step.step_id})")
        
        self.step_state_machine.transition(step, StepStatus.RUNNING)
        self.monitor.track_step(step)
        
        try:
            retry_result = self.retry_manager.execute_with_retry(
                self.step_executor.execute,
                step,
                task.retry_policy,
                step,
                context
            )
            
            if retry_result.success:
                result = retry_result.result
                records_read = result.get("records_read", 0)
                records_written = result.get("records_written", 0)
                
                self.step_state_machine.transition(
                    step, 
                    StepStatus.COMPLETED,
                    records_written=records_written,
                    records_read=records_read
                )
                logger.info(f"Step completed: {step.name}")
            else:
                error_message = str(retry_result.last_exception) if retry_result.last_exception else "Unknown error"
                self.step_state_machine.transition(step, StepStatus.FAILED, error_message=error_message)
                logger.error(f"Step failed after {retry_result.attempt_count} attempts: {step.name}")
        
        except Exception as e:
            error_message = str(e)
            self.step_state_machine.transition(step, StepStatus.FAILED, error_message=error_message)
            logger.error(f"Step failed: {step.name} - {error_message}")
        
        self.monitor.track_step(step)
        
        return step


class JobExecutor:
    """作业执行器"""
    
    def __init__(
        self,
        task_executor: Optional[TaskExecutor] = None,
        storage: Optional[StateStorage] = None,
        max_concurrent_tasks: int = 5
    ):
        self.task_executor = task_executor or TaskExecutor()
        self.storage = storage or get_default_storage()
        self.max_concurrent_tasks = max_concurrent_tasks
        self.job_state_machine = get_job_state_machine()
        self.monitor = get_monitor()
    
    def execute(self, job: Job, context: Optional[Dict[str, Any]] = None) -> Job:
        """执行作业"""
        context = context or {}
        logger.info(f"Starting job execution: {job.name} ({job.job_id})")
        
        self.job_state_machine.transition(job, JobStatus.RUNNING)
        self.monitor.track_job(job)
        self.storage.save_job(job)
        
        try:
            if job.execution_strategy == "parallel":
                self._execute_parallel(job, context)
            elif job.execution_strategy == "priority":
                self._execute_priority(job, context)
            else:
                self._execute_sequential(job, context)
            
            self.job_state_machine.transition(job, JobStatus.COMPLETED)
            logger.info(f"Job completed: {job.name}")
            
        except Exception as e:
            error_message = str(e)
            logger.error(f"Job failed: {job.name} - {error_message}")
            self.job_state_machine.transition(job, JobStatus.FAILED, error_message=error_message)
        
        self.monitor.track_job(job)
        self.storage.save_job(job)
        
        return job
    
    def _execute_sequential(self, job: Job, context: Dict[str, Any]) -> None:
        """顺序执行任务"""
        logger.info(f"Executing job sequentially: {job.name}")
        
        while True:
            runnable_tasks = job.get_runnable_tasks()
            if not runnable_tasks:
                break
            
            for task in runnable_tasks:
                self.task_executor.execute(task, context)
                self.storage.save_job(job)
            
            if all(t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.SKIPPED) for t in job.tasks):
                break
    
    def _execute_parallel(self, job: Job, context: Dict[str, Any]) -> None:
        """并行执行任务"""
        logger.info(f"Executing job in parallel: {job.name}")
        
        with ThreadPoolExecutor(max_workers=self.max_concurrent_tasks) as executor:
            futures = {}
            completed_tasks = set()
            
            while True:
                runnable_tasks = [t for t in job.get_runnable_tasks() if t.task_id not in futures]
                
                for task in runnable_tasks:
                    if len(futures) < self.max_concurrent_tasks:
                        future = executor.submit(self.task_executor.execute, task, context)
                        futures[task.task_id] = future
                        logger.info(f"Submitted task for parallel execution: {task.name}")
                
                for future in as_completed(futures.values()):
                    try:
                        task = future.result()
                        completed_tasks.add(task.task_id)
                        self.storage.save_job(job)
                    except Exception as e:
                        logger.error(f"Task execution failed: {e}")
                
                futures = {tid: f for tid, f in futures.items() if tid not in completed_tasks}
                completed_tasks.clear()
                
                if all(t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.SKIPPED) for t in job.tasks):
                    break
                
                if not futures and not job.get_runnable_tasks():
                    break
    
    def _execute_priority(self, job: Job, context: Dict[str, Any]) -> None:
        """按优先级执行任务"""
        logger.info(f"Executing job with priority: {job.name}")
        self._execute_parallel(job, context)
    
    def pause(self, job: Job) -> bool:
        """暂停作业"""
        if job.status != JobStatus.RUNNING:
            logger.warning(f"Cannot pause job in state: {job.status}")
            return False
        
        self.job_state_machine.transition(job, JobStatus.PAUSED)
        self.monitor.track_job(job)
        self.storage.save_job(job)
        logger.info(f"Job paused: {job.name}")
        return True
    
    def resume(self, job: Job) -> bool:
        """恢复作业"""
        if job.status != JobStatus.PAUSED:
            logger.warning(f"Cannot resume job in state: {job.status}")
            return False
        
        self.job_state_machine.transition(job, JobStatus.RUNNING)
        self.monitor.track_job(job)
        self.storage.save_job(job)
        logger.info(f"Job resumed: {job.name}")
        
        self.execute(job)
        return True
    
    def cancel(self, job: Job) -> bool:
        """取消作业"""
        if job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED):
            logger.warning(f"Cannot cancel job in state: {job.status}")
            return False
        
        self.job_state_machine.transition(job, JobStatus.CANCELLED)
        self.monitor.track_job(job)
        self.storage.save_job(job)
        logger.info(f"Job cancelled: {job.name}")
        return True


# 全局执行器实例
_default_job_executor: Optional[JobExecutor] = None


def get_job_executor(
    storage: Optional[StateStorage] = None,
    max_concurrent_tasks: int = 5
) -> JobExecutor:
    """获取作业执行器"""
    global _default_job_executor
    
    if _default_job_executor is None or storage is not None:
        _default_job_executor = JobExecutor(
            storage=storage,
            max_concurrent_tasks=max_concurrent_tasks
        )
    
    return _default_job_executor
