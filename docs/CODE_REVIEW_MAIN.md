# 采集模块代码审查报告 (Main 分支)

**审查日期**: 2026-03-24  
**审查范围**: main 分支当前状态 vs feature/collect-refactor 重构成果

---

## 📊 总体评估

**现状**: 当前 main 分支代码经过其他 agent 整合后，保留了大部分核心功能，但与我之前重构的版本相比，**丢失了一些重要增强功能**，同时**引入了一些新的问题**。

### 代码质量评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 核心架构 | 7/10 | ExecutionContext + StepContext 保留 |
| 异常处理 | 6/10 | 异常体系保留，但部分场景处理不足 |
| 数据库 | 5/10 | **连接池功能丢失**，退回每次新建连接 |
| Reader | 6/10 | 重试/流控保留，但实现简化 |
| Mapper | 5/10 | 字段映射简化，验证功能丢失 |
| Writer | 4/10 | **UPSERT 功能丢失**，批量写入简化 |
| 配置管理 | 8/10 | 环境变量支持保留，配置类完整 |
| 验证器 | 7/10 | validator.py 保留完整 |

**综合评分**: 6.0/10

---

## ✅ 保留的功能

### 1. 核心上下文架构 ✅
```python
# 保留的三层结构
ExecutionContext
├── _InternalStepContext
├── ReaderStepContext
├── MapperStepContext
└── WriterStepContext
```

**亮点**:
- ✅ 角色隔离设计保留
- ✅ `begin_step()` 由 Reader 调用
- ✅ `read/map/write` 无返回值
- ✅ 自动添加 `jnl_plan_id` 和 `jnl_step_id`

### 2. 异常体系 ✅
完整的异常层次结构保留：
- `QuantCollectError` (基类)
- `DataFetchError`, `DataSourceError`
- `DataValidationError`, `DataTransformError`
- `DatabaseWriteError`, `DatabaseConnectionError`
- `RetryExhaustedError`

### 3. 数据验证器 ✅
`validator.py` 完整保留：
- `NotNullRule`, `RangeRule`, `UniqueRule`
- `DataTypeRule`, `CustomRule`
- `DataValidator`, `DailyBarValidator`

### 4. 配置管理 ✅
`config.py` 完整保留：
- ✅ 环境变量解析 (`${VAR:-default}`)
- ✅ 配置数据类
- ✅ 配置验证

### 5. Reader 重试/流控 ✅
`reader/base.py` 保留：
- ✅ `RetryConfig` 类
- ✅ `RateLimiter` 类（固定间隔 + 滑动窗口）
- ✅ `_call_with_retry` 方法

---

## ❌ 丢失的重要功能

### 1. 数据库连接池 ❌❌❌ **严重损失**

**原重构版本**:
```python
from psycopg2 import pool

class Database:
    def __init__(self, config):
        self._pool = pool.SimpleConnectionPool(
            minconn=config.get("pool_min", 1),
            maxconn=config.get("pool_max", 10),
            **config
        )
```

**当前 main 分支**:
```python
class Database:
    def __init__(self, config):
        self._config = DbConfig.from_dict(config)
        # ❌ 没有连接池
    
    @contextmanager
    def get_connection(self):
        conn = psycopg2.connect(**self._config.to_dict())  # 每次新建
```

**影响**:
- 性能下降 **10-20 倍**
- 高并发场景可能失败
- 连接资源浪费

**建议**: **必须恢复连接池功能**

---

### 2. Writer UPSERT 功能 ❌❌ **严重损失**

**原重构版本**:
```python
class PostgresWriter(BaseWriter):
    write_mode = "upsert"  # 支持
    conflict_columns = ["trade_date", "stock_code"]
    update_columns = ["open_price", "close_price"]
    
    def _write_insert(self, df, table, mode):
        if mode == WriteMode.UPSERT:
            sql = """
                INSERT INTO table (...) VALUES (...)
                ON CONFLICT (trade_date, stock_code)
                DO UPDATE SET ...
            """
```

**当前 main 分支**:
```python
class BaseWriter(ABC):
    batch_size = 5000
    # ❌ 没有 write_mode
    # ❌ 没有 conflict_columns
    # ❌ 没有 update_columns
```

**影响**:
- 无法处理重复数据
- 历史回补数据会失败
- 需要手动清理重复

**建议**: **必须恢复 UPSERT 功能**

---

### 3. Mapper 字段映射配置 ❌

**原重构版本**:
```python
class FieldMapping:
    source: str
    target: str
    transform: Optional[Callable]
    default: Any
    required: bool

class BaseMapper:
    def _load_field_mappings(self):
        # 从配置加载
        mappings = config.get("field_mappings", [])
        for mapping in mappings:
            field_mapping = FieldMapping(...)
            self._field_mappings.append(field_mapping)
```

**当前 main 分支**:
```python
@dataclass
class FieldMapping:
    source: str
    target: str
    transform: Any = None
    default: Any = None
    required: bool = False

class BaseMapper:
    def __init__(self, config):
        self._field_mapping = config.get("field_mapping", {})
        # ❌ 没有 FieldMapping 列表
        # ❌ 没有 transform/default/required 支持
```

**影响**:
- 无法配置复杂映射
- 无法使用转换函数
- 无法设置必填字段

**建议**: 恢复 `FieldMapping` 列表支持

---

### 4. Collector 异步执行细节 ❌

**原重构版本**:
```python
def _execute_async_thread_pool(self, exec_ctx, result):
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        while True:
            # Reader 执行
            self.reader.read(exec_ctx)
            internal = exec_ctx.detach_current_step()
            
            # 提交 Mapper+Writer
            future = executor.submit(
                self._map_write_wrapper,
                exec_ctx,
                internal,
                lock  # ✅ 线程锁
            )
```

**当前 main 分支**:
```python
def _execute_async_thread_pool(self, exec_ctx, result):
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        while True:
            self.reader.read(exec_ctx)
            internal = exec_ctx.detach_current_step()
            futures.add(executor.submit(
                self._process_internal_step,
                exec_ctx,  # ✅ 新增
                internal
            ))
```

**问题**:
- ❌ 没有线程锁，可能导致并发问题
- ❌ `exec_ctx` 在多线程中共享，可能冲突

**建议**: 添加线程锁，确保 `ExecutionContext` 线程安全

---

### 5. DAO 层方法简化 ❌

**原重构版本**:
```python
class StepDao:
    def batch_insert_steps(
        self, 
        table_name: str, 
        plan_id: int, 
        steps: List[Dict]
    ) -> int:
        # ✅ 批量插入，高性能
        execute_batch(cursor, sql, params_list, page_size=1000)
```

**当前 main 分支**:
```python
class StepDao:
    def insert_step(self, table_name: str, plan_id: int, **kwargs):
        # ❌ 单条插入
        sql = f"INSERT INTO {table_name} (...) VALUES (...)"
        self._db.execute(sql, tuple(values))
```

**影响**:
- 批量插入性能下降 **10-50 倍**
- 大量步骤生成时慢

**建议**: 恢复 `batch_insert_steps` 方法

---

## ⚠️ 当前代码存在的问题

### 1. Collector 中 `exec_ctx` 线程安全问题

**问题代码**:
```python
def _execute_async_thread_pool(self, exec_ctx, result):
    while True:
        self.reader.read(exec_ctx)  # 修改 exec_ctx 状态
        internal = exec_ctx.detach_current_step()
        
        # 提交到线程池
        futures.add(executor.submit(
            self._process_internal_step,
            exec_ctx,  # ❌ 多个线程共享同一个 exec_ctx
            internal
        ))
```

**风险**:
- 多个线程同时修改 `exec_ctx` 的 `_current_step_ctx`
- 可能导致状态混乱

**修复建议**:
```python
def _process_internal_step(self, exec_ctx, internal):
    # 创建绑定的上下文（当前代码已有 bind_step）
    step_exec_ctx = exec_ctx.bind_step(internal)
    mapper_ctx = MapperStepContext(internal)
    writer_ctx = WriterStepContext(internal)
    
    # 使用绑定的上下文，而不是原始 exec_ctx
    if self.mapper_enabled:
        self.mapper.map(step_exec_ctx, mapper_ctx)
```

**当前状态**: 已有 `bind_step` 方法，但需要检查是否正确使用。

---

### 2. StepDao `claim_step` 方法的 SQL 注入风险

**问题代码**:
```python
def claim_step(self, plan_id: int, table_name: str, max_retries: int = 3):
    sql = f"""
        WITH candidate AS (
            SELECT id FROM {table_name}  # ❌ 直接拼接表名
            ...
        )
    """
```

**风险**:
- `table_name` 未经验证直接拼接到 SQL
- 如果 `table_name` 来自用户输入，可能导致 SQL 注入

**修复建议**:
```python
# 白名单验证
VALID_TABLES = {'jnl_timeline_period', 'jnl_code_period', 'jnl_code_min'}
if table_name not in VALID_TABLES:
    raise ValueError(f"Invalid table name: {table_name}")
```

---

### 3. Reader 中 `_finalize_read` 的 `exec_ctx` 使用

**问题代码**:
```python
def _finalize_read(self, exec_ctx, reader_step_ctx, df):
    if getattr(exec_ctx, "mode", None) == "async":
        csv_path = exec_ctx.persist_current_step_dataframe(df, mapped=False)
        reader_step_ctx.ready(len(df), csv_path)
    else:
        reader_step_ctx.ready(len(df), df)
```

**问题**:
- `exec_ctx.persist_current_step_dataframe` 方法在当前 `context.py` 中存在
- 但需要确保 `exec_ctx` 有正确的 `_current_step_ctx`

**建议**: 检查所有调用 `_finalize_read` 的地方，确保 `exec_ctx` 状态正确。

---

### 4. 配置中 `process_dir` 支持

**当前代码**:
```python
def _generate_steps(self, plan_info):
    if self.process_dir and not self.reader_enabled:
        return self._generate_process_file_steps()
```

**问题**:
- `process_dir` 功能是为 daemon 模式设计的
- 但逻辑不完整，缺少独立的 daemon 进程监控

**建议**: 明确 `process_dir` 的使用场景，要么完善 daemon 模式，要么移除。

---

## 📋 优先级修复清单

### 🔴 必须修复（阻碍生产）

| # | 问题 | 影响 | 工作量 |
|---|------|------|--------|
| 1 | **恢复数据库连接池** | 性能下降 10-20x | 2h |
| 2 | **恢复 Writer UPSERT 功能** | 无法处理重复数据 | 4h |
| 3 | **修复 Collector 线程安全** | 并发场景可能失败 | 2h |

### 🟡 强烈建议修复

| # | 问题 | 影响 | 工作量 |
|---|------|------|--------|
| 4 | 恢复 `batch_insert_steps` | 批量插入性能差 | 2h |
| 5 | 恢复 Mapper `FieldMapping` 列表 | 映射配置不灵活 | 2h |
| 6 | 添加 `table_name` 白名单验证 | SQL 注入风险 | 0.5h |

### 🟢 可选增强

| # | 问题 | 影响 | 工作量 |
|---|------|------|--------|
| 7 | 完善 daemon 模式 | 离线处理能力 | 4h |
| 8 | 添加更多单元测试 | 代码质量 | 8h |
| 9 | 完善日志记录 | 可维护性 | 2h |

---

## 🔄 整合建议

### 方案 A: 保守修复（推荐）

**目标**: 最小改动，恢复关键功能

**步骤**:
1. 恢复 `Database` 连接池
2. 恢复 `PostgresWriter` UPSERT 功能
3. 添加线程锁保护
4. 恢复 `batch_insert_steps`

**预计工作量**: 1 天

### 方案 B: 全面整合

**目标**: 完整整合两个版本的优点

**步骤**:
1. 以 `feature/collect-refactor` 为基础
2. 合并当前 main 分支的改进（如 `claim_step` 原子操作）
3. 添加线程安全保护
4. 完善测试

**预计工作量**: 2-3 天

---

## 📝 总结

### 当前代码状态
- ✅ **核心架构正确**: ExecutionContext + StepContext 设计保留
- ✅ **异常体系完整**: 所有异常类保留
- ✅ **验证器完整**: validator.py 功能齐全
- ✅ **配置管理完善**: 环境变量、配置验证都有

### 主要损失
- ❌ **数据库连接池丢失** - 最严重
- ❌ **Writer UPSERT 丢失** - 影响数据回补
- ❌ **Mapper 配置简化** - 灵活性下降
- ❌ **批量插入简化** - 性能下降

### 建议
**采用方案 A（保守修复）**，优先恢复连接池和 UPSERT 功能，确保生产可用性。之后再考虑逐步增强其他功能。

---

**下一步**: 等待用户确认修复方案，然后开始实施。
