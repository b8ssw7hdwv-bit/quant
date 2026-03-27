# 策略组件使用示例

## 基本使用

### 1. 创建策略组合

```python
from src.collect.strategy import (
    StrategyOrchestrator,
    RetryPolicy,
    RateLimitPolicy,
    MockPolicy,
)

# 创建策略组合
policies = [
    RateLimitPolicy(interval=0.5),  # 0.5秒流控
    RetryPolicy(max_retries=3, delay=1.0, backoff_factor=2.0),  # 3次重试
]

# 创建策略调度器
orchestrator = StrategyOrchestrator(policies=policies)
```

### 2. 在 CollectorExecutor 中使用

```python
# 在 CollectorExecutor.execute_sync() 中替换原有的 reader.read() 调用

# 原代码（保持不变，可选）
# self.collector.reader.read(exec_ctx)

# 新代码：使用策略调度器
if self.collector.use_strategy_orchestrator:  # 新增配置开关
    orchestrator.execute_with_strategy(
        reader=self.collector.reader,
        exec_ctx=exec_ctx,
        plan_id=exec_ctx.get_plan_id(),
        source=self.collector.source
    )
else:
    # 保持原有行为
    self.collector.reader.read(exec_ctx)
```

### 3. Mock 模式使用

```python
# Mock 模式策略
policies = [
    MockPolicy(enabled=True, mock_data_dir="data/input/daily"),
]

orchestrator = StrategyOrchestrator(policies=policies)
```

## 完整配置示例

```python
# config.yaml 中的策略配置示例
collector:
  name: "daily_data"
  strategy:
    enabled: true
    rate_limit:
      interval: 0.5
    retry:
      max_retries: 3
      delay: 1.0
      backoff_factor: 2.0
    mock:
      enabled: false
      mock_data_dir: "data/input/daily"
```

## 策略组件说明

### RetryPolicy
- **职责**: 处理重试逻辑
- **参数**:
  - `max_retries`: 最大重试次数（默认3）
  - `delay`: 初始延迟（默认1.0秒）
  - `backoff_factor`: 退避因子（默认2.0）
  - `max_delay`: 最大延迟（可选）

### RateLimitPolicy
- **职责**: 处理流控逻辑
- **参数**:
  - `interval`: 请求间隔（秒）

### MockPolicy
- **职责**: Mock 模式开关
- **参数**:
  - `enabled`: 是否启用 Mock
  - `mock_data_dir`: Mock 数据目录

## 关键保证

✅ Reader/Mapper/Writer 签名完全不变  
✅ Context.ready() 模式完全不变  
✅ 工作流程完全不变  
✅ 策略只在外层调度，不侵入 Reader
