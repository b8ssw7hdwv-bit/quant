# Collector 模块完整改造计划

## 📋 目录
1. [当前问题分析](#当前问题分析)
2. [改造目标](#改造目标)
3. [整体架构设计](#整体架构设计)
4. [分阶段实施计划](#分阶段实施计划)
5. [详细设计文档](#详细设计文档)

---

## 🔍 当前问题分析

### 1. Context 模块问题

| 问题 | 影响 |
|------|------|
| PlanInfo、StepInfo 硬编码金融字段 | 无法复用，只能用于金融数据 |
| ExecutionContext 依赖 jnl_* 表名 | 与金融数据库表强绑定 |
| Reader/Mapper/Writer StepContext 耦合 | 难以扩展到其他数据类型 |
| _get_table_name() 硬编码表名选择逻辑 | 表选择逻辑无法自定义 |

### 2. Reader 模块问题

| 问题 | 影响 |
|------|------|
| RetryConfig、RateLimiter 嵌入 BaseReader | 策略无法独立复用 |
| BaseReader 职责过重（模板+重试+流控+Mock） | 违反单一职责原则 |
| 策略配置与 Reader 绑定 | 无法灵活切换和组合策略 |
| Mock 逻辑硬编码在基类 | Mock 策略难以自定义 |

### 3. 整体耦合图

```
当前架构耦合关系：

┌─────────────────────────────────────────────────────────────┐
│                        Collector                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │   Strategy   │  │   Context    │  │   Database   │  │
│  │  (金融特定)  │  │  (金融特定)  │  │  (jnl_*表)   │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
└─────────┼───────────────────┼───────────────────┼───────────┘
          │                   │                   │
          ▼                   ▼                   ▼
┌─────────────────────────────────────────────────────────────┐
│                        Reader                               │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────┐ │
│  │  重试策略 │  │  流控策略 │  │  Mock策略 │  │  业务逻辑 │ │
│  │ (嵌入)   │  │ (嵌入)   │  │ (嵌入)   │  │         │ │
│  └──────────┘  └──────────┘  └──────────┘  └─────────┘ │
└─────────────────────────────────────────────────────────────┘
```

---

## 🎯 改造目标

### 1. 核心目标

✅ **Context 模块化** - 抽象出通用 Context，金融特定逻辑作为适配器  
✅ **策略独立化** - 重试、流控、Mock 等策略独立成可插拔组件  
✅ **职责单一化** - Reader 只负责读取数据，策略由 Collector 调度  
✅ **依赖注入化** - 所有组件通过接口注入，支持灵活组合  
✅ **渐进式迁移** - 保持兼容性，分阶段改造  

### 2. 解耦后的架构

```
目标架构（解耦后）：

┌─────────────────────────────────────────────────────────────┐
│                    Application Layer                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Finance App  │  │  ECommerce   │  │   Log App    │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
└─────────┼───────────────────┼───────────────────┼───────────┘
          │                   │                   │
          ▼                   ▼                   ▼
┌─────────────────────────────────────────────────────────────┐
│                    Strategy Layer                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │FinanceStrat  │  │ECommerceStrat│  │  LogStrategy │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
└─────────┼───────────────────┼───────────────────┼───────────┘
          │                   │                   │
          └───────────────────┼───────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Core Framework Layer                        │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              CollectorCore (执行引擎)                 │  │
│  │  - execute_loop()                                    │  │
│  │  - 策略调度 (Retry/RateLimit/Mock)                  │  │
│  │  - 状态流转                                          │  │
│  └───────────────────┬──────────────────────────────────┘  │
│                      │                                      │
│  ┌───────────────────▼───────────────────┐  ┌───────────┐ │
│  │  Strategy Interface                    │  │Storage Intf│ │
│  │  - get_or_create_plan()                │  │- save_plan()│ │
│  │  - generate_steps()                    │  │- get_plan() │ │
│  │  - resolve_step_config()               │  │- save_step()│ │
│  └───────────────────┬───────────────────┘  └─────┬─────┘ │
│                      │                              │       │
│  ┌───────────────────▼───────────────────┐  ┌─────▼─────┐ │
│  │  Reader Interface      │  │Plan Intf  │ │
│  │  - read(params)        │  │- get_id() │ │
│  └───────────────────────┘  └───────────┘ │
│                                           │
│  ┌──────────────┐  ┌──────────────┐    │
│  │Mapper Intf   │  │Writer Intf   │    │
│  │- map(data)   │  │- write(data) │    │
│  └──────────────┘  └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Strategy Components (独立可插拔)               │
│                                                              │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────┐│
│  │  RetryPolicy    │  │ RateLimitPolicy │  │  MockPolicy ││
│  │  - FixedDelay   │  │ - FixedInterval │  │ - FileMock  ││
│  │  - Exponential  │  │ - SlidingWindow │  │ - MemoryMock││
│  │  - NoRetry      │  │ - NoLimit       │  │ - NoMock    ││
│  └─────────────────┘  └─────────────────┘  └─────────────┘│
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                 Infrastructure Layer                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  Database    │  │  FileSystem   │  │  Monitor     │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## 🏗️ 整体架构设计

### 1. 核心接口定义

#### 1.1 Context 相关接口

```python
# src/collect/framework/context.py

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Generic, TypeVar
from dataclasses import dataclass
from datetime import datetime


T = TypeVar('T')  # Plan 类型
S = TypeVar('S')  # Step 类型


@dataclass
class BasePlanInfo(ABC, Generic[T]):
    """通用计划信息抽象"""
    plan_id: str
    name: str
    status: str
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    extra: Dict[str, Any] | None = None
    
    @abstractmethod
    def to_dict(self) -> Dict[str, Any]:
        pass
    
    @classmethod
    @abstractmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BasePlanInfo':
        pass


@dataclass
class BaseStepInfo(ABC, Generic[S]):
    """通用步骤信息抽象"""
    step_id: str
    plan_id: str
    status: str
    index: int
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_msg: Optional[str] = None
    try_count: int = 0
    extra: Dict[str, Any] | None = None
    
    @abstractmethod
    def get_execution_params(self) -> Dict[str, Any]:
        """获取执行参数（供 Reader 使用）"""
        pass
    
    @abstractmethod
    def to_dict(self) -> Dict[str, Any]:
        pass
    
    @classmethod
    @abstractmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BaseStepInfo':
        pass


class ExecutionContext(ABC, Generic[T, S]):
    """通用执行上下文抽象"""
    
    @abstractmethod
    def get_plan(self) -> BasePlanInfo[T]:
        pass
    
    @abstractmethod
    def begin_step(self) -> Optional['StepContext[S]']:
        pass
    
    @abstractmethod
    def end_step(self) -> None:
        pass
    
    @abstractmethod
    def mark_step_error(self, error_msg: str) -> None:
        pass
    
    @abstractmethod
    def get_pending_count(self) -> int:
        pass
    
    @abstractmethod
    def has_pending_steps(self) -> bool:
        pass


class StepContext(ABC, Generic[S]):
    """通用步骤上下文抽象"""
    
    @abstractmethod
    def get_step_info(self) -> BaseStepInfo[S]:
        pass
    
    @abstractmethod
    def get_data(self) -> Any:
        pass
    
    @abstractmethod
    def set_data(self, data: Any) -> None:
        pass
    
    @abstractmethod
    def mark_ready(self, **kwargs) -> None:
        pass
    
    @abstractmethod
    def mark_error(self, error_msg: str) -> None:
        pass
```

#### 1.2 策略组件接口

```python
# src/collect/framework/policies.py

from abc import ABC, abstractmethod
from typing import Any, Callable, Optional, TypeVar
from dataclasses import dataclass
import time


T = TypeVar('T')


# ============================================================================
# Retry Policy (重试策略)
# ============================================================================

@dataclass
class RetryContext:
    """重试上下文"""
    attempt: int
    max_attempts: int
    last_error: Optional[Exception] = None
    total_delay: float = 0.0


class RetryPolicy(ABC):
    """重试策略接口"""
    
    @abstractmethod
    def should_retry(self, context: RetryContext) -> bool:
        """判断是否应该重试"""
        pass
    
    @abstractmethod
    def get_delay(self, context: RetryContext) -> float:
        """获取重试延迟（秒）"""
        pass
    
    def before_retry(self, context: RetryContext) -> None:
        """重试前的钩子"""
        pass
    
    def after_retry(self, context: RetryContext) -> None:
        """重试后的钩子"""
        pass


class NoRetryPolicy(RetryPolicy):
    """不重试策略"""
    def should_retry(self, context: RetryContext) -> bool:
        return False
    def get_delay(self, context: RetryContext) -> float:
        return 0.0


class FixedDelayRetryPolicy(RetryPolicy):
    """固定延迟重试策略"""
    def __init__(self, max_attempts: int = 3, delay: float = 1.0):
        self.max_attempts = max_attempts
        self.delay = delay
    
    def should_retry(self, context: RetryContext) -> bool:
        return context.attempt < self.max_attempts
    
    def get_delay(self, context: RetryContext) -> float:
        return self.delay


class ExponentialBackoffRetryPolicy(RetryPolicy):
    """指数退避重试策略"""
    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay: float = 1.0,
        backoff_factor: float = 2.0,
        max_delay: Optional[float] = None
    ):
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.backoff_factor = backoff_factor
        self.max_delay = max_delay
    
    def should_retry(self, context: RetryContext) -> bool:
        return context.attempt < self.max_attempts
    
    def get_delay(self, context: RetryContext) -> float:
        delay = self.initial_delay * (self.backoff_factor ** (context.attempt - 1))
        if self.max_delay is not None:
            delay = min(delay, self.max_delay)
        return delay


# ============================================================================
# Rate Limit Policy (流控策略)
# ============================================================================

class RateLimitPolicy(ABC):
    """流控策略接口"""
    
    @abstractmethod
    def acquire(self) -> None:
        """获取令牌，如果需要则等待"""
        pass
    
    @abstractmethod
    def try_acquire(self) -> bool:
        """尝试获取令牌，不等待"""
        pass


class NoLimitPolicy(RateLimitPolicy):
    """无限制策略"""
    def acquire(self) -> None:
        pass
    def try_acquire(self) -> bool:
        return True


class FixedIntervalPolicy(RateLimitPolicy):
    """固定间隔流控策略"""
    def __init__(self, interval: float = 0.5):
        self.interval = interval
        self._last_acquire = 0.0
        import threading
        self._lock = threading.Lock()
    
    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_acquire
            wait_time = max(0.0, self.interval - elapsed)
            if wait_time > 0:
                time.sleep(wait_time)
            self._last_acquire = time.monotonic()
    
    def try_acquire(self) -> bool:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_acquire
            if elapsed >= self.interval:
                self._last_acquire = now
                return True
            return False


class TokenBucketPolicy(RateLimitPolicy):
    """令牌桶流控策略"""
    def __init__(self, max_tokens: int = 10, refill_rate: float = 1.0):
        self.max_tokens = max_tokens
        self.refill_rate = refill_rate
        self._tokens = max_tokens
        self._last_refill = time.monotonic()
        import threading
        self._lock = threading.Lock()
    
    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        new_tokens = elapsed * self.refill_rate
        self._tokens = min(self.max_tokens, self._tokens + new_tokens)
        self._last_refill = now
    
    def acquire(self) -> None:
        while True:
            with self._lock:
                self._refill()
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
            time.sleep(0.01)
    
    def try_acquire(self) -> bool:
        with self._lock:
            self._refill()
            if self._tokens >= 1:
                self._tokens -= 1
                return True
            return False


# ============================================================================
# Mock Policy (Mock 策略)
# ============================================================================

class MockPolicy(ABC):
    """Mock 策略接口"""
    
    @abstractmethod
    def is_enabled(self) -> bool:
        """是否启用 Mock"""
        pass
    
    @abstractmethod
    def get_mock_data(self, step_params: Dict[str, Any]) -> Any:
        """获取 Mock 数据"""
        pass


class NoMockPolicy(MockPolicy):
    """不使用 Mock"""
    def is_enabled(self) -> bool:
        return False
    def get_mock_data(self, step_params: Dict[str, Any]) -> Any:
        raise NotImplementedError("Mock not enabled")


class FileMockPolicy(MockPolicy):
    """文件 Mock 策略"""
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
    
    def is_enabled(self) -> bool:
        return True
    
    def get_mock_data(self, step_params: Dict[str, Any]) -> Any:
        import os
        import pandas as pd
        # 实现文件读取逻辑...
        pass


class MemoryMockPolicy(MockPolicy):
    """内存 Mock 策略"""
    def __init__(self, data_store: Dict[str, Any]):
        self.data_store = data_store
    
    def is_enabled(self) -> bool:
        return True
    
    def get_mock_data(self, step_params: Dict[str, Any]) -> Any:
        key = self._get_key(step_params)
        return self.data_store.get(key)
    
    def _get_key(self, step_params: Dict[str, Any]) -> str:
        return str(sorted(step_params.items()))
```

#### 1.3 Reader 简化接口

```python
# src/collect/framework/reader.py

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseReader(ABC):
    """简化的 Reader 接口 - 只负责读取数据"""
    
    @abstractmethod
    def read(self, params: Dict[str, Any]) -> Any:
        """
        读取数据
        
        Args:
            params: 执行参数（来自 StepInfo.get_execution_params()）
            
        Returns:
            读取的数据
            
        注意：
            - 不包含重试逻辑
            - 不包含流控逻辑
            - 不包含 Mock 逻辑
            - 这些由 CollectorCore 统一调度
        """
        pass
```

---

## 📅 分阶段实施计划

### 阶段 1: 策略组件独立化 (Week 1)

**目标**: 将重试、流控、Mock 等策略从 Reader 中独立出来

**任务清单**:
- [ ] 创建 `src/collect/framework/policies.py`
- [ ] 实现 RetryPolicy 接口和实现类
  - [ ] NoRetryPolicy
  - [ ] FixedDelayRetryPolicy
  - [ ] ExponentialBackoffRetryPolicy
- [ ] 实现 RateLimitPolicy 接口和实现类
  - [ ] NoLimitPolicy
  - [ ] FixedIntervalPolicy
  - [ ] TokenBucketPolicy
- [ ] 实现 MockPolicy 接口和实现类
  - [ ] NoMockPolicy
  - [ ] FileMockPolicy
  - [ ] MemoryMockPolicy
- [ ] 编写单元测试
- [ ] 更新文档

**验收标准**:
- 策略组件可以独立使用
- 可以灵活组合不同策略
- 完整的单元测试覆盖

---

### 阶段 2: Context 模块化 (Week 2)

**目标**: 抽象 Context 接口，金融特定逻辑作为适配器

**任务清单**:
- [ ] 创建 `src/collect/framework/context.py`
- [ ] 定义 BasePlanInfo 抽象基类
- [ ] 定义 BaseStepInfo 抽象基类
- [ ] 定义 ExecutionContext 抽象接口
- [ ] 定义 StepContext 抽象接口
- [ ] 创建金融适配器 `src/collect/finance/context.py`
  - [ ] FinancePlanInfo (继承 BasePlanInfo)
  - [ ] FinanceStepInfo (继承 BaseStepInfo)
  - [ ] FinanceExecutionContext (实现 ExecutionContext)
  - [ ] FinanceReaderStepContext (实现 StepContext)
  - [ ] FinanceMapperStepContext (实现 StepContext)
  - [ ] FinanceWriterStepContext (实现 StepContext)
- [ ] 编写单元测试
- [ ] 更新文档

**验收标准**:
- Context 接口定义清晰
- 金融适配器可以正常工作
- 可以轻松创建新的 Context 适配器

---

### 阶段 3: CollectorCore 核心执行器 (Week 3)

**目标**: 创建核心执行器，统一调度策略

**任务清单**:
- [ ] 创建 `src/collect/framework/core.py`
- [ ] 定义 CollectionStrategy 接口
- [ ] 定义 CollectionStorage 接口
- [ ] 实现 CollectorCore
  - [ ] 策略组合注入 (Retry/RateLimit/Mock)
  - [ ] 执行循环
  - [ ] 状态流转
  - [ ] 错误处理
- [ ] 创建金融适配器 `src/collect/finance/`
  - [ ] FinanceCollectionStrategy
  - [ ] FinanceCollectionStorage
- [ ] 编写集成测试
- [ ] 更新文档

**验收标准**:
- CollectorCore 可以独立运行
- 策略可以灵活注入
- 金融适配器可以正常工作

---

### 阶段 4: Reader 简化和迁移 (Week 4)

**目标**: 简化 Reader 接口，迁移现有实现

**任务清单**:
- [ ] 简化 BaseReader 接口（只保留 read()）
- [ ] 创建兼容层 `src/collect/legacy/`
  - [ ] LegacyReader（包装旧 Reader）
  - [ ] LegacyCollector（包装旧 Collector）
- [ ] 迁移现有 Reader 实现
  - [ ] BaostockReader
  - [ ] TushareReader
- [ ] 更新 ReaderFactory
- [ ] 编写迁移测试
- [ ] 更新文档

**验收标准**:
- 新 Reader 接口简洁清晰
- 旧代码可以通过兼容层继续工作
- 所有测试通过

---

### 阶段 5: 集成和优化 (Week 5)

**目标**: 端到端集成，性能优化

**任务清单**:
- [ ] 创建完整示例
- [ ] 性能测试和优化
- [ ] 边界条件测试
- [ ] 错误处理完善
- [ ] 监控和日志优化
- [ ] 最终文档更新

**验收标准**:
- 端到端流程正常工作
- 性能不低于旧架构
- 完整的文档和示例

---

## 📐 详细设计文档

### 1. 目录结构

```
src/collect/
├── framework/                    # 核心框架（新）
│   ├── __init__.py
│   ├── context.py               # Context 抽象接口
│   ├── policies.py              # 策略组件（Retry/RateLimit/Mock）
│   ├── reader.py                # 简化的 Reader 接口
│   ├── core.py                  # CollectorCore 核心执行器
│   ├── strategy.py              # CollectionStrategy 接口
│   ├── storage.py               # CollectionStorage 接口
│   └── README.md
│
├── finance/                      # 金融特定实现（新）
│   ├── __init__.py
│   ├── context.py               # FinanceContext 适配器
│   ├── strategy.py              # FinanceCollectionStrategy
│   ├── storage.py               # FinanceCollectionStorage
│   └── README.md
│
├── legacy/                       # 兼容层（逐步淘汰）
│   ├── __init__.py
│   ├── collector.py             # 旧 Collector 适配器
│   ├── reader.py                # 旧 Reader 适配器
│   └── README.md
│
├── reader/                       # Reader 实现（保持）
│   ├── base.py                  # 简化后的 BaseReader
│   ├── baostock/
│   └── tushare/
├── mapper/                       # Mapper（保持）
├── writer/                       # Writer（保持）
│
├── context.py                    # 旧 Context（标记 deprecated）
├── collector.py                  # 旧 Collector（标记 deprecated）
├── database.py                   # Database（保持，供 finance 使用）
└── ...
```

### 2. CollectorCore 执行流程

```
CollectorCore.execute(task_name):
│
├─ 1. 获取或创建计划
│   └─ strategy.get_or_create_plan(task_name, config)
│
├─ 2. 如果是新计划，生成步骤
│   └─ strategy.generate_steps(plan, config)
│   └─ storage.save_steps(plan_id, steps)
│
├─ 3. 更新计划状态为 RUNNING
│   └─ storage.update_plan_status(plan_id, "running")
│
├─ 4. 执行步骤循环
│   │
│   └─ while has_pending_steps:
│       │
│       ├─ 4.1 获取下一个步骤
│       │   └─ exec_ctx.begin_step()
│       │
│       ├─ 4.2 策略检查（Mock）
│       │   └─ if mock_policy.is_enabled():
│       │       └─ data = mock_policy.get_mock_data(step_params)
│       │       └─ 跳过后续策略
│       │
│       ├─ 4.3 策略检查（Retry + RateLimit）
│       │   │
│       │   └─ retry_context = RetryContext(attempt=1, max_attempts=N)
│       │   │
│       │   └─ while retry_policy.should_retry(retry_context):
│       │       │
│       │       ├─ a. 流控获取
│       │       │   └─ rate_limit_policy.acquire()
│       │       │
│       │       ├─ b. 执行 Reader
│       │       │   └─ try:
│       │       │       └─ data = reader.read(step_params)
│       │       │       └─ break (成功)
│       │       │   └─ except Exception as e:
│       │       │       └─ retry_context.last_error = e
│       │       │
│       │       ├─ c. 重试处理
│       │       │   └─ if should_retry:
│       │       │       └─ delay = retry_policy.get_delay(retry_context)
│       │       │       └─ sleep(delay)
│       │       │       └─ retry_context.attempt += 1
│       │       │   └─ else:
│       │       │       └─ raise (重试耗尽)
│       │
│       ├─ 4.4 执行 Mapper（如果有）
│       │   └─ if mapper:
│       │       └─ data = mapper.map(data)
│       │
│       ├─ 4.5 执行 Writer（如果有）
│       │   └─ if writer:
│       │       └─ writer.write(data, step_params)
│       │
│       ├─ 4.6 更新步骤状态
│       │   └─ step_ctx.mark_ready(...)
│       │
│       └─ 4.7 结束步骤
│           └─ exec_ctx.end_step()
│
├─ 5. 更新计划最终状态
│   └─ storage.update_plan_status(plan_id, "finished" or "error")
│
└─ 6. 返回结果
```

### 3. 迁移兼容性保证

#### 兼容层设计

```python
# src/collect/legacy/collector.py

from typing import Dict, Any
from ..collector import Collector as OldCollector
from ..context import ExecutionContext as OldExecutionContext
from ..framework.core import CollectorCore
from ..finance.strategy import FinanceCollectionStrategy
from ..finance.storage import FinanceStorage


class LegacyCollectorAdapter:
    """旧 Collector 兼容适配器
    
    保持旧 API 不变，内部使用新架构
    """
    
    def __init__(self, config: Dict[str, Any]):
        self._old_collector = OldCollector(config)
        
        # 内部创建新架构组件
        from ..database import Database
        db = Database(config.get("database", {}))
        
        self._strategy = FinanceCollectionStrategy(db, self._old_collector.utils)
        self._storage = FinanceStorage(db)
        
        # 兼容层：暂时还是用旧 Reader/Mapper/Writer
        self._reader = self._old_collector.reader
        self._mapper = self._old_collector.mapper
        self._writer = self._old_collector.writer
    
    def execute(self, task_name: str = None) -> Dict[str, Any]:
        """保持旧 API 不变"""
        # 可以选择用新架构执行，或者继续用旧的
        # 渐进式迁移阶段，默认先用旧的
        return self._old_collector.execute(task_name)
```

---

## ✅ 风险和应对措施

| 风险 | 影响 | 概率 | 应对措施 |
|------|------|------|----------|
| 迁移周期过长 | 高 | 中 | 分阶段实施，每个阶段都有可交付成果 |
| 兼容性问题 | 高 | 中 | 完善的兼容层，充分的回归测试 |
| 性能下降 | 中 | 低 | 性能基准测试，优化关键路径 |
| 团队学习成本 | 中 | 中 | 完善的文档和示例，代码审查 |

---

## 📚 参考资料

- [前一阶段设计文档](./collector_refactoring_design.md)
- [现有代码](../src/collect/)
- [设计模式：策略模式、适配器模式、模板方法模式]
