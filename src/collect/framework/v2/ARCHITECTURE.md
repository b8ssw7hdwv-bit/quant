# 通用采集框架 v2 - 完整架构设计

## 设计理念

从简单的 ETL 流程升级为**企业级数据采集平台**，包含：
- 作业/任务/步骤 三级管理
- 状态持久化与状态机
- 步骤生成与策略引擎
- 断点续传与重试机制
- 监控与告警系统
- 执行引擎与调度

---

## 整体架构

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              API 层 & UI 层                                      │
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐ │
│  │   任务管理 API        │  │   监控告警 API        │  │   配置管理 API        │ │
│  └──────────────────────┘  └──────────────────────┘  └──────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────────┘
                                        ↓
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              编排层 (Orchestration)                               │
│  ┌──────────────────────────────────────────────────────────────────────────┐  │
│  │                        作业引擎 (Job Engine)                              │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  作业管理器   │  │  任务调度器   │  │  依赖解析器   │  │  资源分配器 │ │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └──────────────────────────────────────────────────────────────────────────┘  │
│                                        ↓                                        │
│  ┌──────────────────────────────────────────────────────────────────────────┐  │
│  │                       执行引擎 (Execution Engine)                          │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  步骤执行器   │  │  状态机      │  │  重试管理器   │  │  进度追踪器 │ │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └──────────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────────┘
                                        ↓
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           核心层 (Core Layer)                                    │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐            │
│  │   Job Model      │  │   Task Model     │  │   Step Model     │            │
│  │   (作业模型)      │  │   (任务模型)      │  │   (步骤模型)      │            │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐            │
│  │  Step Generator  │  │  Strategy Engine │  │  State Machine   │            │
│  │  (步骤生成器)     │  │  (策略引擎)      │  │  (状态机)        │            │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐            │
│  │  DataSource     │  │  DataProcessor  │  │  DataSink        │            │
│  │  (数据源)        │  │  (数据处理)      │  │  (数据输出)      │            │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘            │
└─────────────────────────────────────────────────────────────────────────────────┘
                                        ↓
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           基础设施层 (Infrastructure)                            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐            │
│  │  State Storage   │  │  Monitor & Alert │  │  Config Manager  │            │
│  │  (状态存储)       │  │  (监控告警)       │  │  (配置管理)       │            │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐            │
│  │  Logging        │  │  Metrics        │  │  Tracing        │            │
│  │  (日志)          │  │  (指标)          │  │  (追踪)          │            │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘            │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 核心概念

### 1. 三级模型

```
Job (作业)
  └── Task (任务)
        └── Step (步骤)
```

#### Job（作业）
- 最高级别的抽象
- 包含一个或多个 Task
- 定义作业级别的配置和策略
- 状态：pending, running, paused, completed, failed, cancelled

#### Task（任务）
- 作业的子单元
- 包含一个或多个 Step
- 定义任务级别的配置和策略
- 支持任务间依赖
- 状态：pending, waiting, running, completed, failed, skipped

#### Step（步骤）
- 最小执行单元
- 对应一次 DataSource → DataProcessor → DataSink 的执行
- 包含步骤级别的配置和元数据
- 支持重试
- 状态：pending, queued, running, completed, failed, retrying

### 2. 状态机

#### Step 状态转换
```
pending → queued → running → completed
              ↓         ↓
           retrying ← failed
```

#### Task 状态转换
```
pending → waiting → running → completed
              ↓         ↓
           skipped    failed
```

#### Job 状态转换
```
pending → running → completed
    ↓         ↓
  paused    failed
    ↓
  cancelled
```

### 3. 步骤生成器 (StepGenerator)

根据策略自动生成步骤：
- 时间分片策略（按日、周、月、季、年）
- 代码分片策略（按股票代码）
- 自定义策略

### 4. 策略引擎 (StrategyEngine)

支持多种执行策略：
- 顺序执行
- 并发执行
- 优先级调度
- 依赖关系调度

### 5. 状态持久化

支持多种存储后端：
- 数据库（PostgreSQL, MySQL）
- 键值存储（Redis）
- 文件（JSON, YAML）

---

## 核心接口定义

### Job 接口
```python
class Job:
    job_id: str
    name: str
    config: Dict[str, Any]
    tasks: List[Task]
    status: JobStatus
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    
    def add_task(self, task: Task) -> None
    def get_tasks(self) -> List[Task]
    def get_task(self, task_id: str) -> Optional[Task]
```

### Task 接口
```python
class Task:
    task_id: str
    name: str
    job_id: str
    config: Dict[str, Any]
    steps: List[Step]
    status: TaskStatus
    dependencies: List[str]  # 依赖的 task_id
    priority: int
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    
    def add_step(self, step: Step) -> None
    def get_steps(self) -> List[Step]
    def get_step(self, step_id: str) -> Optional[Step]
```

### Step 接口
```python
class Step:
    step_id: str
    name: str
    task_id: str
    job_id: str
    config: Dict[str, Any]
    metadata: Dict[str, Any]
    status: StepStatus
    retry_count: int
    max_retries: int
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    error_message: Optional[str]
```

---

## 工作流程

### 1. 作业创建
```
1. 创建 Job
2. 创建 Task(s)
3. 配置 StepGenerator
4. 生成 Step(s)
5. 持久化状态
```

### 2. 作业执行
```
1. 启动 Job
2. 调度 Task(s)（考虑依赖和优先级）
3. 对于每个 Task：
   a. 调度 Step(s)
   b. 对于每个 Step：
      i. 执行 DataSource
      ii. 执行 DataProcessor(s)
      iii. 执行 DataSink
      iv. 更新状态
      v. 如果失败，重试（达到最大重试次数后标记失败）
4. 更新 Task 状态
5. 更新 Job 状态
```

### 3. 断点续传
```
1. 从持久化存储恢复 Job/Task/Step 状态
2. 跳过已完成的 Step
3. 重试失败的 Step（根据重试策略）
4. 继续执行 pending/running 的 Step
```

---

## 配置示例

### 完整的作业配置
```yaml
job:
  name: "stock_data_collection"
  description: "股票数据采集作业"
  
  tasks:
    - name: "daily_data"
      description: "日行情数据"
      priority: 1
      dependencies: []
      
      step_generator:
        type: "finance_code"
        config:
          source: "baostock"
          business_type: "行情"
          matching_strategy: "code"
          code_pattern: "*"
          timeline_cut_strategy: "day"
      
      pipeline:
        data_source:
          type: "finance_reader"
          config: {}
        
        processors:
          - type: "finance_mapper"
            config: {}
        
        data_sink:
          type: "finance_writer"
          config: {}
      
      retry_policy:
        max_retries: 3
        retry_delay: 1.0
        backoff_factor: 2.0
    
    - name: "index_data"
      description: "指数数据"
      priority: 2
      dependencies: ["daily_data"]
      
      step_generator:
        type: "finance_timeline"
        config:
          source: "baostock"
          business_type: "行情"
          timeline_cut_strategy: "day"
      
      pipeline:
        data_source:
          type: "finance_reader"
          config: {}
        
        processors:
          - type: "finance_mapper"
            config: {}
        
        data_sink:
          type: "finance_writer"
          config: {}

execution:
  strategy: "parallel"
  max_concurrent_tasks: 5
  max_concurrent_steps: 10

notification:
  on_start: true
  on_complete: true
  on_error: true
  channels: ["email", "webhook"]
```

---

## 监控与告警

### 指标收集
- Job 级别：总数、成功数、失败数、平均耗时
- Task 级别：执行状态、进度、耗时
- Step 级别：执行状态、重试次数、数据量

### 告警规则
- Job 失败
- Task 失败
- Step 重试次数超过阈值
- 执行超时
- 数据量异常

---

## 总结

这个完整的架构提供了：
1. ✅ 作业/任务/步骤 三级管理
2. ✅ 状态持久化与状态机
3. ✅ 步骤生成器与策略引擎
4. ✅ 断点续传与重试机制
5. ✅ 监控与告警系统
6. ✅ 灵活的配置与扩展
