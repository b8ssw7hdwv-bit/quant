# 通用采集框架 (Universal Collection Framework)

## 1. 设计理念

### 1.1 核心思想
将当前的金融数据采集系统升级为**通用数据采集框架**，支持多种数据类型的采集：
- 金融行情数据（当前功能）
- 网页爬虫数据
- 资讯新闻数据
- 媒体文件数据（图片、视频、音频）
- API 数据
- 文件数据（CSV、JSON、Excel 等）
- 数据库数据

### 1.2 设计原则
1. **开闭原则**：对扩展开放，对修改关闭
2. **依赖倒置**：依赖抽象，不依赖具体实现
3. **接口隔离**：定义细粒度的接口
4. **单一职责**：每个组件只做一件事
5. **配置驱动**：通过配置组合不同的组件
6. **插件化**：支持动态加载和注册插件

---

## 2. 整体架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          采集任务编排层 (Orchestrator)                       │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐        │
│  │ 任务调度器       │  │ 任务执行器       │  │ 任务监控器       │        │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘        │
└─────────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│                          核心抽象层 (Core Abstractions)                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐        │
│  │ DataSource       │  │ DataProcessor    │  │ DataSink         │        │
│  │ (数据源)         │  │ (数据处理)       │  │ (数据输出)       │        │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘        │
│         ↓                       ↓                       ↓                   │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐        │
│  │ DataChunk        │  │ DataTransformer  │  │ DataStorage      │        │
│  │ (数据块)         │  │ (数据转换)       │  │ (数据存储)       │        │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘        │
└─────────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│                          插件层 (Plugins)                                    │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │
│  │ 网页采集 │ │ 资讯采集 │ │ 媒体采集 │ │ API采集  │ │ 文件采集 │   │
│  │ 插件    │ │ 插件    │ │ 插件    │ │ 插件    │ │ 插件    │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘   │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                      金融数据采集（兼容层）                            │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│                          基础设施层 (Infrastructure)                         │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐        │
│  │ 配置管理         │  │ 日志监控         │  │ 持久化存储       │        │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. 核心抽象层

### 3.1 DataSource（数据源）
```python
class DataSource(ABC):
    """数据源抽象基类"""
    
    @abstractmethod
    def fetch(self, context: CollectContext) -> DataChunk:
        """获取数据"""
        pass
    
    @abstractmethod
    def has_more(self) -> bool:
        """是否还有更多数据"""
        pass
    
    @abstractmethod
    def reset(self) -> None:
        """重置数据源"""
        pass
```

### 3.2 DataProcessor（数据处理）
```python
class DataProcessor(ABC):
    """数据处理器抽象基类"""
    
    @abstractmethod
    def process(self, chunk: DataChunk, context: CollectContext) -> DataChunk:
        """处理数据"""
        pass
```

### 3.3 DataSink（数据输出）
```python
class DataSink(ABC):
    """数据输出抽象基类"""
    
    @abstractmethod
    def write(self, chunk: DataChunk, context: CollectContext) -> WriteResult:
        """写入数据"""
        pass
    
    @abstractmethod
    def flush(self) -> None:
        """刷新缓冲区"""
        pass
```

### 3.4 DataChunk（数据块）
```python
@dataclass
class DataChunk:
    """数据块 - 统一的数据表示"""
    data_type: str  # 数据类型：structured, unstructured, binary, text
    content: Any    # 实际内容：DataFrame, dict, bytes, str
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据
    chunk_id: str = field(default_factory=lambda: str(uuid.uuid4()))
```

### 3.5 CollectContext（采集上下文）
```python
@dataclass
class CollectContext:
    """采集上下文"""
    task_id: str
    task_name: str
    task_type: str  # 任务类型：finance, webpage, news, media, api, file
    config: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)
    progress: float = 0.0
    status: str = "pending"
```

---

## 4. 插件化扩展机制

### 4.1 插件注册
```python
class PluginRegistry:
    """插件注册表"""
    
    _data_sources: Dict[str, Type[DataSource]] = {}
    _processors: Dict[str, Type[DataProcessor]] = {}
    _sinks: Dict[str, Type[DataSink]] = {}
    
    @classmethod
    def register_data_source(cls, name: str, cls: Type[DataSource]):
        """注册数据源插件"""
        pass
    
    @classmethod
    def register_processor(cls, name: str, cls: Type[DataProcessor]):
        """注册处理器插件"""
        pass
    
    @classmethod
    def register_sink(cls, name: str, cls: Type[DataSink]):
        """注册输出插件"""
        pass
```

### 4.2 装饰器注册
```python
def register_data_source(name: str):
    """数据源注册装饰器"""
    def decorator(cls):
        PluginRegistry.register_data_source(name, cls)
        return cls
    return decorator

def register_processor(name: str):
    """处理器注册装饰器"""
    pass

def register_sink(name: str):
    """输出注册装饰器"""
    pass
```

---

## 5. 配置示例

### 5.1 金融数据采集配置（兼容旧格式）
```yaml
collect:
  name: stock_daily
  task_type: finance
  data_source:
    type: baostock
    config:
      source: baostock
      type: daily
  processors:
    - type: baostock_daily_mapper
      config:
        field_mapping: {}
  data_sink:
    type: postgres
    config:
      table_name: stock_daily
```

### 5.2 网页采集配置
```yaml
collect:
  name: tech_news
  task_type: webpage
  data_source:
    type: webpage
    config:
      urls:
        - https://techcrunch.com
        - https://news.ycombinator.com
      selectors:
        title: ".post-title"
        content: ".post-content"
        date: ".post-date"
  processors:
    - type: html_cleaner
    - type: content_extractor
    - type: sentiment_analyzer
  data_sink:
    type: mongodb
    config:
      database: news
      collection: tech_articles
```

### 5.3 媒体采集配置
```yaml
collect:
  name: image_download
  task_type: media
  data_source:
    type: image_api
    config:
      api_url: "https://api.example.com/images"
      query: "nature"
  processors:
    - type: image_resizer
      config:
        width: 800
        height: 600
    - type: watermark
      config:
        text: "My Company"
  data_sink:
    type: file
    config:
      output_dir: "./data/images"
      format: "jpg"
```

---

## 6. 升级路径

### 6.1 第一阶段：核心抽象层
- 创建核心抽象接口
- 实现插件注册机制
- 保持现有功能不变

### 6.2 第二阶段：兼容层
- 将现有金融数据采集实现为兼容层
- 通过适配器模式适配新框架
- 确保现有配置和功能正常工作

### 6.3 第三阶段：新插件开发
- 开发网页采集插件
- 开发资讯采集插件
- 开发媒体采集插件

### 6.4 第四阶段：优化完善
- 性能优化
- 监控增强
- 文档完善

---

## 7. 关键改进点

### 7.1 数据模型通用化
- 移除金融特定字段（code、period、freq 等）
- 使用通用的 metadata 字典
- 支持多种数据类型（structured、unstructured、binary、text）

### 7.2 插件化架构
- 装饰器自动注册
- 动态加载插件
- 插件依赖管理

### 7.3 配置灵活化
- YAML + JSON 配置
- 环境变量支持
- 配置验证

### 7.4 监控可观测性
- 统一的指标收集
- 分布式追踪支持
- 可插拔的监控后端

---

## 8. 总结

这个通用采集框架将：
1. ✅ 保持现有金融数据采集功能完全兼容
2. ✅ 支持多种新的数据采集类型（网页、资讯、媒体等）
3. ✅ 提供插件化扩展机制，易于添加新功能
4. ✅ 配置驱动，灵活组合不同的组件
5. ✅ 清晰的抽象层，便于理解和维护
