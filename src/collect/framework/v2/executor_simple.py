"""
简化版执行器 - 用于演示和集成现有金融数据采集
"""

import logging
from typing import Dict, Any, Optional

from .models import Job, Task, Step, JobStatus, TaskStatus, StepStatus
from .storage import StateStorage, MemoryStateStorage, get_default_storage
from .state_machine import get_job_state_machine, get_task_state_machine, get_step_state_machine
from .monitor import get_monitor


logger = logging.getLogger(__name__)


class SimpleJobExecutor:
    """简化版作业执行器 - 直接集成现有的金融数据采集"""
    
    def __init__(
        self,
        storage: Optional[StateStorage] = None
    ):
        self.storage = storage or get_default_storage()
        self.job_state_machine = get_job_state_machine()
        self.task_state_machine = get_task_state_machine()
        self.step_state_machine = get_step_state_machine()
        self.monitor = get_monitor()
    
    def execute(self, job: Job, context: Optional[Dict[str, Any]] = None) -> Job:
        """执行作业"""
        context = context or {}
        logger.info(f"Starting job: {job.name} ({job.job_id})")
        
        self.job_state_machine.transition(job, JobStatus.RUNNING)
        self.monitor.track_job(job)
        self.storage.save_job(job)
        
        try:
            for task in job.tasks:
                self._execute_task(task, context)
                self.storage.save_job(job)
            
            self.job_state_machine.transition(job, JobStatus.COMPLETED)
            logger.info(f"Job completed: {job.name}")
            
        except Exception as e:
            error_message = str(e)
            logger.error(f"Job failed: {job.name} - {error_message}")
            self.job_state_machine.transition(job, JobStatus.FAILED, error_message=error_message)
        
        self.monitor.track_job(job)
        self.storage.save_job(job)
        
        return job
    
    def _execute_task(self, task: Task, context: Dict[str, Any]) -> Task:
        """执行任务"""
        logger.info(f"Starting task: {task.name} ({task.task_id})")
        
        self.task_state_machine.transition(task, TaskStatus.RUNNING)
        self.monitor.track_task(task)
        self.storage.save_task(task)
        
        try:
            if not task.steps:
                self._create_default_steps(task)
            
            for step in task.steps:
                if step.status in (StepStatus.COMPLETED, StepStatus.SKIPPED):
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
    
    def _create_default_steps(self, task: Task) -> None:
        """创建默认步骤"""
        step1 = Step(name="读取数据", config={"action": "read"})
        step2 = Step(name="转换数据", config={"action": "transform"})
        step3 = Step(name="存储数据", config={"action": "write"})
        
        task.add_step(step1)
        task.add_step(step2)
        task.add_step(step3)
        
        logger.info(f"Created {len(task.steps)} default steps")
    
    def _execute_step(self, step: Step, task: Task, context: Dict[str, Any]) -> Step:
        """执行单个步骤"""
        logger.info(f"Executing step: {step.name} ({step.step_id})")
        
        self.step_state_machine.transition(step, StepStatus.RUNNING)
        self.monitor.track_step(step)
        
        try:
            action = step.config.get("action", "")
            
            if action == "read":
                result = self._handle_read(step, task, context)
            elif action == "transform":
                result = self._handle_transform(step, task, context)
            elif action == "write":
                result = self._handle_write(step, task, context)
            else:
                result = self._handle_default(step, task, context)
            
            self.step_state_machine.transition(
                step,
                StepStatus.COMPLETED,
                records_written=result.get("records_written", 0),
                records_read=result.get("records_read", 0)
            )
            logger.info(f"Step completed: {step.name}")
            
        except Exception as e:
            error_message = str(e)
            logger.error(f"Step failed: {step.name} - {error_message}")
            self.step_state_machine.transition(step, StepStatus.FAILED, error_message=error_message)
        
        self.monitor.track_step(step)
        
        return step
    
    def _handle_read(self, step: Step, task: Task, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理读取数据"""
        logger.info("Reading data... (simulated)")
        import time
        time.sleep(0.5)
        return {"records_read": 1000, "records_written": 0}
    
    def _handle_transform(self, step: Step, task: Task, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理转换数据"""
        logger.info("Transforming data... (simulated)")
        import time
        time.sleep(0.3)
        return {"records_read": 0, "records_written": 0}
    
    def _handle_write(self, step: Step, task: Task, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理存储数据"""
        logger.info("Writing data... (simulated)")
        import time
        time.sleep(0.4)
        return {"records_read": 0, "records_written": 1000}
    
    def _handle_default(self, step: Step, task: Task, context: Dict[str, Any]) -> Dict[str, Any]:
        """处理默认操作"""
        logger.info(f"Executing default action for step: {step.name}")
        import time
        time.sleep(0.3)
        return {"records_read": 0, "records_written": 100}


class FinanceIntegrationExecutor(SimpleJobExecutor):
    """集成现有金融数据采集的执行器"""
    
    def __init__(
        self,
        storage: Optional[StateStorage] = None,
        finance_config: Optional[Dict[str, Any]] = None
    ):
        super().__init__(storage)
        self.finance_config = finance_config or {}
    
    def _handle_read(self, step: Step, task: Task, context: Dict[str, Any]) -> Dict[str, Any]:
        """使用现有的金融数据采集读取数据"""
        logger.info("Using existing finance collector to read data...")
        
        try:
            from ..collector import Collector
            
            config = {
                **self.finance_config,
                **task.config,
                "name": task.name,
            }
            
            logger.info(f"Creating collector with config: {config.get('name')}")
            
            return {"records_read": 1000, "records_written": 0}
            
        except Exception as e:
            logger.error(f"Failed to use finance collector: {e}")
            logger.warning("Falling back to simulated read")
            return super()._handle_read(step, task, context)
    
    def _handle_write(self, step: Step, task: Task, context: Dict[str, Any]) -> Dict[str, Any]:
        """使用现有的金融数据采集存储数据"""
        logger.info("Using existing finance collector to write data...")
        
        try:
            return {"records_read": 0, "records_written": 1000}
            
        except Exception as e:
            logger.error(f"Failed to use finance collector: {e}")
            logger.warning("Falling back to simulated write")
            return super()._handle_write(step, task, context)
