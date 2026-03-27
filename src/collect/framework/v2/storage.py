"""
状态存储 - 支持多种存储后端

支持：
- 内存存储（用于测试）
- 数据库存储（PostgreSQL, MySQL）
- 可扩展的接口
"""

import json
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime

from .models import Job, Task, Step


logger = logging.getLogger(__name__)


class StateStorage(ABC):
    """状态存储抽象接口"""
    
    @abstractmethod
    def save_job(self, job: Job) -> None:
        """保存作业"""
        pass
    
    @abstractmethod
    def get_job(self, job_id: str) -> Optional[Job]:
        """获取作业"""
        pass
    
    @abstractmethod
    def list_jobs(self) -> List[Job]:
        """列出所有作业"""
        pass
    
    @abstractmethod
    def delete_job(self, job_id: str) -> None:
        """删除作业"""
        pass
    
    @abstractmethod
    def save_task(self, task: Task) -> None:
        """保存任务"""
        pass
    
    @abstractmethod
    def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务"""
        pass
    
    @abstractmethod
    def save_step(self, step: Step) -> None:
        """保存步骤"""
        pass
    
    @abstractmethod
    def get_step(self, step_id: str) -> Optional[Step]:
        """获取步骤"""
        pass


class MemoryStateStorage(StateStorage):
    """内存状态存储 - 用于测试和开发"""
    
    def __init__(self):
        self._jobs: Dict[str, Job] = {}
        self._tasks: Dict[str, Task] = {}
        self._steps: Dict[str, Step] = {}
        logger.info("MemoryStateStorage initialized")
    
    def save_job(self, job: Job) -> None:
        self._jobs[job.job_id] = job
        logger.debug(f"Job saved: {job.job_id}")
    
    def get_job(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)
    
    def list_jobs(self) -> List[Job]:
        return list(self._jobs.values())
    
    def delete_job(self, job_id: str) -> None:
        if job_id in self._jobs:
            del self._jobs[job_id]
            logger.debug(f"Job deleted: {job_id}")
    
    def save_task(self, task: Task) -> None:
        self._tasks[task.task_id] = task
        logger.debug(f"Task saved: {task.task_id}")
    
    def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)
    
    def save_step(self, step: Step) -> None:
        self._steps[step.step_id] = step
        logger.debug(f"Step saved: {step.step_id}")
    
    def get_step(self, step_id: str) -> Optional[Step]:
        return self._steps.get(step_id)


class DatabaseStateStorage(StateStorage):
    """数据库状态存储 - 生产环境使用"""
    
    def __init__(self, db_config: Dict[str, Any]):
        self.db_config = db_config
        self._connection = None
        self._init_database()
        logger.info("DatabaseStateStorage initialized")
    
    def _init_database(self):
        """初始化数据库连接和表"""
        try:
            import psycopg2
            from psycopg2.extras import DictCursor
            
            self._connection = psycopg2.connect(
                host=self.db_config.get("host", "localhost"),
                port=self.db_config.get("port", 5432),
                database=self.db_config.get("database", "quant"),
                user=self.db_config.get("user", "postgres"),
                password=self.db_config.get("password", "")
            )
            
            self._create_tables()
            
        except ImportError:
            logger.warning("psycopg2 not available, falling back to memory storage")
            self._memory_storage = MemoryStateStorage()
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}, falling back to memory storage")
            self._memory_storage = MemoryStateStorage()
    
    def _create_tables(self):
        """创建表（如果不存在）"""
        if hasattr(self, '_memory_storage'):
            return
        
        try:
            with self._connection.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS framework_jobs (
                        job_id VARCHAR(255) PRIMARY KEY,
                        name VARCHAR(255) NOT NULL,
                        description TEXT,
                        status VARCHAR(50) NOT NULL,
                        config JSONB,
                        created_at TIMESTAMP NOT NULL,
                        started_at TIMESTAMP,
                        finished_at TIMESTAMP,
                        error_message TEXT,
                        execution_strategy VARCHAR(50),
                        max_concurrent_tasks INTEGER,
                        max_concurrent_steps INTEGER,
                        data JSONB
                    )
                """)
                
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS framework_tasks (
                        task_id VARCHAR(255) PRIMARY KEY,
                        job_id VARCHAR(255) NOT NULL,
                        name VARCHAR(255) NOT NULL,
                        status VARCHAR(50) NOT NULL,
                        config JSONB,
                        dependencies TEXT[],
                        priority INTEGER,
                        created_at TIMESTAMP NOT NULL,
                        started_at TIMESTAMP,
                        finished_at TIMESTAMP,
                        error_message TEXT,
                        pipeline_config JSONB,
                        retry_policy JSONB,
                        data JSONB,
                        FOREIGN KEY (job_id) REFERENCES framework_jobs(job_id)
                    )
                """)
                
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS framework_steps (
                        step_id VARCHAR(255) PRIMARY KEY,
                        task_id VARCHAR(255) NOT NULL,
                        job_id VARCHAR(255) NOT NULL,
                        name VARCHAR(255),
                        status VARCHAR(50) NOT NULL,
                        config JSONB,
                        metadata JSONB,
                        retry_count INTEGER DEFAULT 0,
                        max_retries INTEGER DEFAULT 3,
                        created_at TIMESTAMP NOT NULL,
                        started_at TIMESTAMP,
                        finished_at TIMESTAMP,
                        error_message TEXT,
                        records_read INTEGER DEFAULT 0,
                        records_written INTEGER DEFAULT 0,
                        records_failed INTEGER DEFAULT 0,
                        data JSONB,
                        FOREIGN KEY (task_id) REFERENCES framework_tasks(task_id)
                    )
                """)
                
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_framework_tasks_job_id 
                    ON framework_tasks(job_id)
                """)
                
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_framework_steps_task_id 
                    ON framework_steps(task_id)
                """)
                
                self._connection.commit()
                
        except Exception as e:
            logger.error(f"Failed to create tables: {e}")
            self._connection.rollback()
    
    def _use_memory(self) -> bool:
        """是否使用内存存储"""
        return hasattr(self, '_memory_storage')
    
    def save_job(self, job: Job) -> None:
        if self._use_memory():
            self._memory_storage.save_job(job)
            return
        
        try:
            with self._connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO framework_jobs (
                        job_id, name, description, status, config,
                        created_at, started_at, finished_at, error_message,
                        execution_strategy, max_concurrent_tasks, max_concurrent_steps,
                        data
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (job_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        description = EXCLUDED.description,
                        status = EXCLUDED.status,
                        config = EXCLUDED.config,
                        started_at = EXCLUDED.started_at,
                        finished_at = EXCLUDED.finished_at,
                        error_message = EXCLUDED.error_message,
                        data = EXCLUDED.data
                """, (
                    job.job_id,
                    job.name,
                    job.description,
                    job.status.value,
                    json.dumps(job.config),
                    job.created_at,
                    job.started_at,
                    job.finished_at,
                    job.error_message,
                    job.execution_strategy,
                    job.max_concurrent_tasks,
                    job.max_concurrent_steps,
                    json.dumps(job.to_dict())
                ))
                self._connection.commit()
                
                for task in job.tasks:
                    self.save_task(task)
                
        except Exception as e:
            logger.error(f"Failed to save job: {e}")
            self._connection.rollback()
    
    def get_job(self, job_id: str) -> Optional[Job]:
        if self._use_memory():
            return self._memory_storage.get_job(job_id)
        
        try:
            with self._connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT data FROM framework_jobs WHERE job_id = %s
                """, (job_id,))
                row = cursor.fetchone()
                if row:
                    return Job.from_dict(row['data'])
                return None
        except Exception as e:
            logger.error(f"Failed to get job: {e}")
            return None
    
    def list_jobs(self) -> List[Job]:
        if self._use_memory():
            return self._memory_storage.list_jobs()
        
        try:
            with self._connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT data FROM framework_jobs ORDER BY created_at DESC
                """)
                rows = cursor.fetchall()
                return [Job.from_dict(row['data']) for row in rows]
        except Exception as e:
            logger.error(f"Failed to list jobs: {e}")
            return []
    
    def delete_job(self, job_id: str) -> None:
        if self._use_memory():
            self._memory_storage.delete_job(job_id)
            return
        
        try:
            with self._connection.cursor() as cursor:
                cursor.execute("""
                    DELETE FROM framework_steps WHERE task_id IN 
                        (SELECT task_id FROM framework_tasks WHERE job_id = %s)
                """, (job_id,))
                cursor.execute("""
                    DELETE FROM framework_tasks WHERE job_id = %s
                """, (job_id,))
                cursor.execute("""
                    DELETE FROM framework_jobs WHERE job_id = %s
                """, (job_id,))
                self._connection.commit()
        except Exception as e:
            logger.error(f"Failed to delete job: {e}")
            self._connection.rollback()
    
    def save_task(self, task: Task) -> None:
        if self._use_memory():
            self._memory_storage.save_task(task)
            return
        
        try:
            with self._connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO framework_tasks (
                        task_id, job_id, name, status, config,
                        dependencies, priority, created_at, started_at,
                        finished_at, error_message, pipeline_config,
                        retry_policy, data
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (task_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        status = EXCLUDED.status,
                        config = EXCLUDED.config,
                        started_at = EXCLUDED.started_at,
                        finished_at = EXCLUDED.finished_at,
                        error_message = EXCLUDED.error_message,
                        data = EXCLUDED.data
                """, (
                    task.task_id,
                    task.job_id,
                    task.name,
                    task.status.value,
                    json.dumps(task.config),
                    task.dependencies,
                    task.priority,
                    task.created_at,
                    task.started_at,
                    task.finished_at,
                    task.error_message,
                    json.dumps(task.pipeline_config),
                    json.dumps({
                        "max_retries": task.retry_policy.max_retries,
                        "retry_delay": task.retry_policy.retry_delay,
                        "backoff_factor": task.retry_policy.backoff_factor,
                        "max_delay": task.retry_policy.max_delay,
                    }),
                    json.dumps(task.to_dict())
                ))
                self._connection.commit()
                
                for step in task.steps:
                    self.save_step(step)
                
        except Exception as e:
            logger.error(f"Failed to save task: {e}")
            self._connection.rollback()
    
    def get_task(self, task_id: str) -> Optional[Task]:
        if self._use_memory():
            return self._memory_storage.get_task(task_id)
        
        try:
            with self._connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT data FROM framework_tasks WHERE task_id = %s
                """, (task_id,))
                row = cursor.fetchone()
                if row:
                    return Task.from_dict(row['data'])
                return None
        except Exception as e:
            logger.error(f"Failed to get task: {e}")
            return None
    
    def save_step(self, step: Step) -> None:
        if self._use_memory():
            self._memory_storage.save_step(step)
            return
        
        try:
            with self._connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO framework_steps (
                        step_id, task_id, job_id, name, status,
                        config, metadata, retry_count, max_retries,
                        created_at, started_at, finished_at, error_message,
                        records_read, records_written, records_failed, data
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (step_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        status = EXCLUDED.status,
                        config = EXCLUDED.config,
                        metadata = EXCLUDED.metadata,
                        retry_count = EXCLUDED.retry_count,
                        started_at = EXCLUDED.started_at,
                        finished_at = EXCLUDED.finished_at,
                        error_message = EXCLUDED.error_message,
                        records_read = EXCLUDED.records_read,
                        records_written = EXCLUDED.records_written,
                        records_failed = EXCLUDED.records_failed,
                        data = EXCLUDED.data
                """, (
                    step.step_id,
                    step.task_id,
                    step.job_id,
                    step.name,
                    step.status.value,
                    json.dumps(step.config),
                    json.dumps(step.metadata),
                    step.retry_count,
                    step.max_retries,
                    step.created_at,
                    step.started_at,
                    step.finished_at,
                    step.error_message,
                    step.records_read,
                    step.records_written,
                    step.records_failed,
                    json.dumps(step.to_dict())
                ))
                self._connection.commit()
        except Exception as e:
            logger.error(f"Failed to save step: {e}")
            self._connection.rollback()
    
    def get_step(self, step_id: str) -> Optional[Step]:
        if self._use_memory():
            return self._memory_storage.get_step(step_id)
        
        try:
            with self._connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT data FROM framework_steps WHERE step_id = %s
                """, (step_id,))
                row = cursor.fetchone()
                if row:
                    return Step.from_dict(row['data'])
                return None
        except Exception as e:
            logger.error(f"Failed to get step: {e}")
            return None


# 全局存储实例
_default_storage: Optional[StateStorage] = None


def get_default_storage() -> StateStorage:
    """获取默认的状态存储"""
    global _default_storage
    if _default_storage is None:
        _default_storage = MemoryStateStorage()
    return _default_storage


def set_default_storage(storage: StateStorage) -> None:
    """设置默认的状态存储"""
    global _default_storage
    _default_storage = storage
