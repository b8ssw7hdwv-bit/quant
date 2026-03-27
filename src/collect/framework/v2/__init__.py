"""
通用采集框架 v2

一个功能完整的通用采集框架，支持：
- 作业/任务/步骤 三级抽象
- 状态管理和状态机
- 持久化存储
- 步骤生成策略
- 重试机制
- 监控和告警
- 断点续传
- 多种执行策略（顺序/并行/优先级）

使用示例：
```python
from src.collect.framework.v2 import Job, Task, JobExecutor, MemoryStateStorage

# 创建作业
job = Job(
    name="金融数据采集",
    description="采集每日行情数据",
    execution_strategy="parallel"
)

# 创建任务
task = Task(
    name="A股行情采集",
    config={
        "collector_type": "financial",
        "source_type": "api",
        "api_url": "https://api.example.com/market"
    }
)
job.add_task(task)

# 执行作业
executor = JobExecutor(storage=MemoryStateStorage())
job = executor.execute(job)
```
"""

from .models import (
    Job,
    Task,
    Step,
    JobStatus,
    TaskStatus,
    StepStatus,
    RetryPolicy
)
from .storage import (
    StateStorage,
    MemoryStateStorage,
    DatabaseStateStorage,
    get_default_storage,
    set_default_storage
)
from .state_machine import (
    JobStateMachine,
    TaskStateMachine,
    StepStateMachine,
    get_job_state_machine,
    get_task_state_machine,
    get_step_state_machine
)
from .step_generator import (
    StepGenerator,
    StepGeneratorRegistry,
    StepGenerationContext,
    FinancialDataStepGenerator,
    WebPageStepGenerator,
    NewsStepGenerator,
    get_step_generator_registry
)
from .retry_manager import (
    RetryManager,
    RetryResult,
    ExponentialBackoffPolicy,
    FixedDelayPolicy,
    LinearBackoffPolicy,
    get_retry_manager
)
from .monitor import (
    Monitor,
    Alert,
    Metric,
    AlertLevel,
    AlertHandler,
    LogAlertHandler,
    CallbackAlertHandler,
    get_monitor
)
from .executor import (
    StepExecutor,
    DefaultStepExecutor,
    TaskExecutor,
    JobExecutor,
    get_job_executor
)


__version__ = "2.0.0"
__all__ = [
    # Models
    "Job",
    "Task",
    "Step",
    "JobStatus",
    "TaskStatus",
    "StepStatus",
    "RetryPolicy",
    
    # Storage
    "StateStorage",
    "MemoryStateStorage",
    "DatabaseStateStorage",
    "get_default_storage",
    "set_default_storage",
    
    # State Machine
    "JobStateMachine",
    "TaskStateMachine",
    "StepStateMachine",
    "get_job_state_machine",
    "get_task_state_machine",
    "get_step_state_machine",
    
    # Step Generator
    "StepGenerator",
    "StepGeneratorRegistry",
    "StepGenerationContext",
    "FinancialDataStepGenerator",
    "WebPageStepGenerator",
    "NewsStepGenerator",
    "get_step_generator_registry",
    
    # Retry Manager
    "RetryManager",
    "RetryResult",
    "ExponentialBackoffPolicy",
    "FixedDelayPolicy",
    "LinearBackoffPolicy",
    "get_retry_manager",
    
    # Monitor
    "Monitor",
    "Alert",
    "Metric",
    "AlertLevel",
    "AlertHandler",
    "LogAlertHandler",
    "CallbackAlertHandler",
    "get_monitor",
    
    # Executor
    "StepExecutor",
    "DefaultStepExecutor",
    "TaskExecutor",
    "JobExecutor",
    "get_job_executor",
]
