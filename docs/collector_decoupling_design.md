# Collector 模块解耦设计（保持Context模式）

## 一、核心原则（绝对不能改变）

### 1.1 必须保持的工作模式

```
ExecutionContext.begin_step()
    ↓
ReaderStepContext (内部通过 ready(df) 传递数据)
    ↓
MapperStepContext (内部通过 ready(df) 传递数据)
    ↓
WriterStepContext (内部通过 ready(count) 传递结果)
    ↓
ExecutionContext.end_step()
```

### 1.2 Reader/Mapper/Writer 签名（绝对不变）

```python
# Reader 签名（绝对不变）
def read(self, exec_ctx: ExecutionContext) -> None:
    # 内部通过 reader_step_ctx.ready(df) 传递数据
    pass

# Mapper 签名（绝对不变）
def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
    # 内部通过 mapper_step_ctx.ready(df) 传递数据
    pass

# Writer 签名（绝对不变）
def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
    # 内部通过 writer_step_ctx.ready(count) 传递结果
    pass
```

### 1.3 Context 模式（绝对不变）

- **ExecutionContext**: 任务级上下文，全局
- **ReaderStepContext**: Reader 专用步骤上下文
- **MapperStepContext**: Mapper 专用步骤上下文
- **WriterStepContext**: Writer 专用步骤上下文
- **传递方式**: 只能通过 `ctx.ready(T result)`，无返回值

---

## 二、解耦目标

### 2.1 当前耦合点

1. **策略与 Reader 耦合**: Retry/RateLimit/Mock 逻辑嵌入在 `BaseReader` 中
2. **金融特定逻辑扩散**: `jnl_plan`/`jnl_xxxx` 表逻辑与通用采集逻辑混在一起
3. **配置硬编码**: 策略配置硬编码在 Reader 初始化中

### 2.2 解耦目标

1. **策略独立化**: Retry/RateLimit/Mock 从 Reader 剥离，独立成可配置组件
2. **依赖注入**: 通过依赖注入方式支持多种策略组合
3. **金融Context适配器**: 保持现有金融 Context，同时支持扩展其他 Context
4. **最小改动**: 不改变现有 Reader/Mapper/Writer 的实现，只在外层增加调度层

---

## 三、架构设计

### 3.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                     Collector (保持不变)                     │
├─────────────────────────────────────────────────────────────┤
│  StrategyOrchestrator (新增：策略调度层)                     │
│  ├─ RetryPolicy (独立)                                        │
│  ├─ RateLimitPolicy (独立)                                    │
│  └─ MockPolicy (独立)                                         │
├─────────────────────────────────────────────────────────────┤
│  Reader/Mapper/Writer (保持不变)                             │
│  ├─ BaseReader (保持不变，但去掉策略逻辑)                    │
│  ├─ BaseMapper (保持不变)                                    │
│  └─ BaseWriter (保持不变)                                    │
├─────────────────────────────────────────────────────────────┤
│  Context Layer (保持不变)                                     │
│  ├─ ExecutionContext                                          │
│  ├─ ReaderStepContext                                         │
│  ├─ MapperStepContext                                         │
│  └─ WriterStepContext                                         │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 核心设计理念

**核心思想**: 策略从 Reader 中剥离，由外层调度器统一管理，Reader 只负责纯数据读取。

---

## 四、策略组件独立化设计

### 4.1 策略接口定义

```python
# src/collect/strategy/base.py

from abc import ABC, abstractmethod
from typing import Callable, Any, Optional
from dataclasses import dataclass


@dataclass
class StrategyContext:
    """策略执行上下文"""
    plan_id: int
    step_id: Optional[int] = None
    source: Optional[str] = None
    attempt: int = 0


class ReadPolicy(ABC):
    """读取策略接口"""
    
    @abstractmethod
    def before_read(self, ctx: StrategyContext) -> None:
        """读取前执行"""
        pass
    
    @abstractmethod
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        """读取后执行"""
        pass
    
    @abstractmethod
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        """是否应该重试"""
        pass
    
    @abstractmethod
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        """获取重试延迟"""
        pass


class RetryPolicy(ReadPolicy):
    """重试策略"""
    
    def __init__(self, max_retries: int = 3, delay: float = 1.0, backoff_factor: float = 2.0):
        self.max_retries = max_retries
        self.delay = delay
        self.backoff_factor = backoff_factor
    
    def before_read(self, ctx: StrategyContext) -> None:
        pass
    
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        pass
    
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        return ctx.attempt < self.max_retries
    
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        return self.delay * (self.backoff_factor ** (ctx.attempt - 1))


class RateLimitPolicy(ReadPolicy):
    """流控策略"""
    
    def __init__(self, interval: float = 0.0):
        self.interval = interval
        self._last_request_at = 0.0
    
    def before_read(self, ctx: StrategyContext) -> None:
        import time
        now = time.monotonic()
        elapsed = now - self._last_request_at
        wait_seconds = max(0.0, self.interval - elapsed)
        if wait_seconds > 0:
            time.sleep(wait_seconds)
        self._last_request_at = time.monotonic()
    
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        pass
    
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        return False
    
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        return 0.0


class MockPolicy(ReadPolicy):
    """Mock策略"""
    
    def __init__(self, enabled: bool = False, mock_data_dir: str = "data/input/daily"):
        self.enabled = enabled
        self.mock_data_dir = mock_data_dir
    
    def before_read(self, ctx: StrategyContext) -> None:
        pass
    
    def after_read(self, ctx: StrategyContext, success: bool, error: Optional[Exception] = None) -> None:
        pass
    
    def should_retry(self, ctx: StrategyContext, error: Exception) -> bool:
        return False
    
    def get_retry_delay(self, ctx: StrategyContext) -> float:
        return 0.0
    
    def is_mock_enabled(self) -> bool:
        return self.enabled
```

### 4.2 策略调度器（新增）

```python
# src/collect/strategy/orchestrator.py

from typing import List, Optional
import logging

from .base import ReadPolicy, StrategyContext
from ..context import ExecutionContext
from ..reader.base import BaseReader

logger = logging.getLogger(__name__)


class StrategyOrchestrator:
    """策略调度器
    
    职责：
    1. 管理多个策略的执行顺序
    2. 在 Reader 执行前后调用策略
    3. 处理重试逻辑
    4. 保持 Reader 完全不变
    """
    
    def __init__(self, policies: Optional[List[ReadPolicy]] = None):
        self.policies = policies or []
    
    def execute_with_strategy(
        self, 
        reader: BaseReader, 
        exec_ctx: ExecutionContext,
        plan_id: int,
        source: str
    ) -> None:
        """带策略的 Reader 执行
        
        关键点：
        - Reader.read() 签名完全不变
        - Reader 内部仍然通过 ctx.ready() 传递数据
        - 策略只在外层调度，不侵入 Reader
        """
        strategy_ctx = StrategyContext(
            plan_id=plan_id,
            source=source,
            attempt=0
        )
        
        last_error = None
        
        while True:
            strategy_ctx.attempt += 1
            
            try:
                # 1. 执行所有策略的 before_read
                for policy in self.policies:
                    policy.before_read(strategy_ctx)
                
                # 2. 执行 Reader（完全不变）
                # Reader 内部仍然通过 ctx.ready() 传递数据
                reader.read(exec_ctx)
                
                # 3. 执行所有策略的 after_read（成功）
                for policy in self.policies:
                    policy.after_read(strategy_ctx, success=True)
                
                return
                
            except Exception as e:
                last_error = e
                
                # 执行所有策略的 after_read（失败）
                for policy in self.policies:
                    policy.after_read(strategy_ctx, success=False, error=e)
                
                # 检查是否需要重试
                should_retry = False
                retry_delay = 0.0
                
                for policy in self.policies:
                    if policy.should_retry(strategy_ctx, e):
                        should_retry = True
                        retry_delay = max(retry_delay, policy.get_retry_delay(strategy_ctx))
                
                if should_retry:
                    logger.warning(
                        f"Read failed (attempt {strategy_ctx.attempt}), retrying in {retry_delay:.2f}s: {e}"
                    )
                    import time
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Read failed after {strategy_ctx.attempt} attempts: {e}")
                    raise
```

---

## 五、Reader 简化（保持接口不变）

### 5.1 BaseReader 简化版

```python
# src/collect/reader/base.py (简化后，去掉策略逻辑)

from abc import ABC, abstractmethod
import logging
from typing import Dict, Any

import pandas as pd

from ..context import ExecutionContext

logger = logging.getLogger(__name__)


class BaseReader(ABC):
    """Reader 抽象基类（简化版，去掉策略逻辑）
    
    关键变化：
    1. 去掉 Retry/RateLimit/Mock 逻辑
    2. 只保留纯数据读取
    3. 接口完全不变
    4. 仍然通过 ctx.ready() 传递数据
    """
    
    def __init__(self, config: dict):
        if config is None:
            raise ValueError("config is required")
        
        self.source = config.get("source")
        self.reader_type = config.get("type")
        self.config = config
        
        logger.info(f"Reader initialized: {self.__class__.__name__}, source={self.source}")
    
    def read(self, exec_ctx: ExecutionContext) -> None:
        """读取数据（接口完全不变）
        
        关键点：
        - 签名完全不变
        - 内部仍然通过 ctx.ready() 传递数据
        - 策略逻辑移到外层 StrategyOrchestrator
        """
        try:
            self._read_internal(exec_ctx)
        except Exception as e:
            logger.error(f"Read failed: {e}", exc_info=True)
            raise
    
    @abstractmethod
    def _read_internal(self, exec_ctx: ExecutionContext) -> None:
        """实际数据读取逻辑（子类实现）
        
        子类必须：
        1. 调用 exec_ctx.begin_step() 获取上下文
        2. 实现数据读取逻辑
        3. 调用 reader_step_ctx.ready(df) 标记完成
        """
        pass
```

---

## 六、Context 抽象（支持扩展）

### 6.1 Context 接口抽象（可选，用于扩展）

```python
# src/collect/context/abc.py (新增，用于扩展)

from abc import ABC, abstractmethod
from typing import Optional, Generic, TypeVar
import pandas as pd

T = TypeVar('T')


class IStepContext(ABC, Generic[T]):
    """步骤上下文接口"""
    
    @abstractmethod
    def ready(self, result: T) -> None:
        """标记步骤完成，传递结果"""
        pass


class IReaderStepContext(IStepContext[pd.DataFrame]):
    """Reader 步骤上下文接口"""
    
    @abstractmethod
    def get_step_info(self):
        """获取步骤信息"""
        pass
    
    @abstractmethod
    def get_data_frame(self) -> pd.DataFrame:
        """获取数据"""
        pass


class IMapperStepContext(IStepContext[pd.DataFrame]):
    """Mapper 步骤上下文接口"""
    
    @abstractmethod
    def get_step_info(self):
        """获取步骤信息"""
        pass
    
    @abstractmethod
    def get_data_frame(self) -> pd.DataFrame:
        """获取原始数据"""
        pass
    
    @abstractmethod
    def get_mapped_data_frame(self) -> pd.DataFrame:
        """获取映射后的数据"""
        pass


class IWriterStepContext(IStepContext[int]):
    """Writer 步骤上下文接口"""
    
    @abstractmethod
    def get_step_info(self):
        """获取步骤信息"""
        pass
    
    @abstractmethod
    def get_mapped_data_frame(self) -> pd.DataFrame:
        """获取映射后的数据"""
        pass
```

### 6.2 现有 Context 保持不变

现有 `ReaderStepContext`/`MapperStepContext`/`WriterStepContext` 完全不变，继续使用。

---

## 七、实施计划

### 阶段 1: 策略组件独立化（0 风险）

- [ ] 创建 `src/collect/strategy/` 目录
- [ ] 实现 `RetryPolicy`、`RateLimitPolicy`、`MockPolicy`
- [ ] 实现 `StrategyOrchestrator` 策略调度器
- [ ] 单元测试策略组件

### 阶段 2: Reader 简化（兼容）

- [ ] 保留现有 `BaseReader` 不变
- [ ] 创建 `BaseReaderV2`（简化版，去掉策略逻辑）
- [ ] 新 Reader 继承 `BaseReaderV2`
- [ ] 旧 Reader 继续使用 `BaseReader`

### 阶段 3: CollectorExecutor 升级

- [ ] 在 `CollectorExecutor` 中集成 `StrategyOrchestrator`
- [ ] 通过配置选择使用策略调度器
- [ ] 默认保持旧行为，渐进式迁移

### 阶段 4: Context 扩展（可选）

- [ ] 定义 Context 抽象接口
- [ ] 现有 Context 实现接口
- [ ] 支持其他业务 Context（非金融）

---

## 八、关键保证清单

✅ **Reader/Mapper/Writer 签名完全不变**  
✅ **Context.ready() 模式完全不变**  
✅ **工作流程（begin_step → read → map → write → end_step）完全不变**  
✅ **策略独立化，由外层调度**  
✅ **完全兼容旧代码**  
✅ **支持渐进式迁移**
