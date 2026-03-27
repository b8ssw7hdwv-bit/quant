# 快速上手指南

## 目录
1. [快速开始（3步）](#快速开始3步)
2. [与现有金融数据集成](#与现有金融数据集成)
3. [创建新的采集类型](#创建新的采集类型)
4. [完整示例](#完整示例)

---

## 快速开始（3步）

### 第1步：导入框架

```python
from src.collect.framework import (
    CollectPipeline,
    CollectOrchestrator,
    create_finance_pipeline_config,
)
```

### 第2步：创建配置

```python
# 方式1：使用便捷函数（推荐用于金融数据）
pipeline_config = create_finance_pipeline_config(
    name="my_stock_collect",
    source="baostock",
    reader_type="daily",
    mapper_type="baostock_daily",
    writer_type="pg",
    business_type="行情",
    matching_strategy="code",
    code_pattern="*",
    timeline_cut_strategy="day",
    database_config={
        "host": "localhost",
        "port": 5432,
        "database": "quant",
        "user": "postgres",
        "password": "your_password"
    }
)

# 方式2：手动配置（灵活）
pipeline_config = {
    "name": "csv_to_json",
    "task_type": "file",
    "data_source": {
        "type": "csv_file",
        "config": {
            "file_path": "input.csv",
            "batch_size": 50
        }
    },
    "processors": [],
    "data_sink": {
        "type": "json_file",
        "config": {
            "file_path": "output.json"
        }
    }
}
```

### 第3步：执行！

```python
# 创建流水线
pipeline = CollectPipeline.from_config(pipeline_config)

# 创建编排器
orchestrator = CollectOrchestrator()

# 执行
result = orchestrator.execute(pipeline)

# 查看结果
print(f"成功: {result.success}")
print(f"处理块数: {result.chunks_processed}")
print(f"写入记录: {result.records_written}")
print(f"耗时: {result.duration:.2f}秒")
```

---

## 与现有金融数据集成

### 方式A：使用适配器（推荐，完全兼容）

现有代码完全不需要修改！只需使用适配器：

```python
from src.collect.framework import (
    CollectPipeline,
    CollectOrchestrator,
    create_finance_pipeline_config,
)

# 1. 创建配置（和旧配置几乎一样）
db_config = {
    "host": "localhost",
    "port": 5432,
    "database": "quant",
    "user": "postgres",
    "password": ""
}

pipeline_config = create_finance_pipeline_config(
    name="test_code_60m",  # 你的任务名称
    source="baostock",       # 数据源
    reader_type="daily",     # Reader 类型
    mapper_type="baostock_daily",  # Mapper 类型
    writer_type="pg",        # Writer 类型
    business_type="行情",
    matching_strategy="code",
    code_pattern="*",
    timeline_cut_strategy="day",
    database_config=db_config
)

# 2. 执行
pipeline = CollectPipeline.from_config(pipeline_config)
orchestrator = CollectOrchestrator()
result = orchestrator.execute(pipeline)
```

### 方式B：渐进式迁移

保留旧的 Collector 不变，新功能用新框架：

```python
# 旧代码继续使用
from src.collect.collector import Collector

old_collector = Collector(old_config)
old_result = old_collector.execute()

# 新功能用新框架
from src.collect.framework import CollectPipeline, CollectOrchestrator

# ... 新框架代码 ...
```

### 方式C：逐步重构（长期）

将旧的 Reader/Mapper/Writer 直接实现为新框架的插件：

```python
from src.collect.framework import DataSource, register_data_source

@register_data_source("my_new_reader")
class MyNewReader(DataSource):
    def __init__(self, config):
        super().__init__(config)
        # ...
    
    def fetch(self, context):
        # 实现读取逻辑
        pass
    
    def has_more(self):
        pass
    
    def reset(self):
        pass
```

---

## 创建新的采集类型

### 示例1：创建网页采集插件

```python
import requests
from bs4 import BeautifulSoup
from src.collect.framework import (
    DataSource,
    DataProcessor,
    DataSink,
    DataChunk,
    CollectContext,
    WriteResult,
    DataType,
    register_data_source,
    register_processor,
    register_sink,
)

# 1. 创建数据源
@register_data_source("webpage", metadata={"version": "1.0"})
class WebPageDataSource(DataSource):
    def __init__(self, config):
        super().__init__(config)
        self.urls = config.get("urls", [])
        self.current_index = 0
    
    def fetch(self, context):
        if self.current_index >= len(self.urls):
            return None
        
        url = self.urls[self.current_index]
        self.current_index += 1
        
        response = requests.get(url)
        html = response.text
        
        return DataChunk(
            data_type=DataType.TEXT,
            content=html,
            metadata={"url": url}
        )
    
    def has_more(self):
        return self.current_index < len(self.urls)
    
    def reset(self):
        self.current_index = 0

# 2. 创建处理器
@register_processor("html_extractor", metadata={"version": "1.0"})
class HtmlExtractor(DataProcessor):
    def __init__(self, config):
        super().__init__(config)
        self.selectors = config.get("selectors", {})
    
    def process(self, chunk, context):
        if chunk.data_type != DataType.TEXT:
            return chunk
        
        soup = BeautifulSoup(chunk.content, "html.parser")
        extracted = {}
        
        for key, selector in self.selectors.items():
            elements = soup.select(selector)
            extracted[key] = [elem.get_text(strip=True) for elem in elements]
        
        return DataChunk(
            data_type=DataType.UNSTRUCTURED,
            content=extracted,
            metadata=chunk.metadata.copy()
        )

# 3. 使用
pipeline_config = {
    "name": "news_collect",
    "task_type": "webpage",
    "data_source": {
        "type": "webpage",
        "config": {
            "urls": [
                "https://news.example.com/page1",
                "https://news.example.com/page2"
            ]
        }
    },
    "processors": [
        {
            "type": "html_extractor",
            "config": {
                "selectors": {
                    "titles": ".news-title",
                    "contents": ".news-content"
                }
            }
        }
    ],
    "data_sink": {
        "type": "json_file",
        "config": {
            "file_path": "news.json"
        }
    }
}

pipeline = CollectPipeline.from_config(pipeline_config)
orchestrator = CollectOrchestrator()
result = orchestrator.execute(pipeline)
```

---

## 完整示例

### 示例：金融数据采集（使用适配器）

```python
import logging
from src.collect.framework import (
    CollectPipeline,
    CollectOrchestrator,
    create_finance_pipeline_config,
)

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 1. 配置数据库
db_config = {
    "host": "localhost",
    "port": 5432,
    "database": "quant",
    "user": "postgres",
    "password": ""
}

# 2. 创建流水线配置
pipeline_config = create_finance_pipeline_config(
    name="stock_daily_collect",
    source="baostock",
    reader_type="daily",
    mapper_type="baostock_daily",
    writer_type="pg",
    business_type="行情",
    matching_strategy="code",
    code_pattern="*",
    timeline_cut_strategy="day",
    database_config=db_config
)

# 3. 创建编排器并注册钩子
orchestrator = CollectOrchestrator()

def on_start(context):
    print(f"任务开始: {context.task_name}")

def on_chunk(context, chunk, chunk_num):
    print(f"已处理 {chunk_num} 个数据块")

def on_finish(context, result):
    print(f"任务完成! 成功: {result.success}")

orchestrator.register_hook("on_start", on_start)
orchestrator.register_hook("on_chunk", on_chunk)
orchestrator.register_hook("on_finish", on_finish)

# 4. 执行
pipeline = CollectPipeline.from_config(pipeline_config)
result = orchestrator.execute(pipeline)

# 5. 输出结果
print("\n" + "="*80)
print("执行结果:")
print(f"  任务ID: {result.task_id}")
print(f"  任务名: {result.task_name}")
print(f"  成功: {result.success}")
print(f"  处理块数: {result.chunks_processed}")
print(f"  写入记录: {result.records_written}")
print(f"  失败记录: {result.records_failed}")
if result.duration:
    print(f"  耗时: {result.duration:.2f}秒")
if result.error_message:
    print(f"  错误: {result.error_message}")
print("="*80 + "\n")
```

### 示例：CSV 文件处理

```python
from src.collect.framework import (
    CollectPipeline,
    CollectOrchestrator,
)

# 确保导入了示例插件
from src.collect.framework.examples import (
    CsvFileDataSource,
    FieldFilterProcessor,
    JsonFileDataSink,
    ConsoleDataSink,
)

pipeline_config = {
    "name": "csv_processing",
    "task_type": "file",
    "data_source": {
        "type": "csv_file",
        "config": {
            "file_path": "input.csv",
            "delimiter": ",",
            "encoding": "utf-8",
            "batch_size": 100
        }
    },
    "processors": [
        {
            "type": "field_filter",
            "config": {
                "keep_fields": ["name", "email", "age"]
            }
        }
    ],
    "data_sink": {
        "type": "json_file",
        "config": {
            "file_path": "output.json",
            "indent": 2
        }
    }
}

pipeline = CollectPipeline.from_config(pipeline_config)
orchestrator = CollectOrchestrator()
result = orchestrator.execute(pipeline)

print(f"处理完成: {result.success}")
```

---

## 常见问题

### Q: 旧代码需要改吗？
A: 不需要！使用适配器可以让旧代码完全兼容。

### Q: 性能有影响吗？
A: 适配器有轻微开销（约5-10%），但可以接受。后续可以直接重构为原生插件。

### Q: 怎么调试？
A:
```python
# 1. 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 2. 使用钩子
orchestrator.register_hook("on_error", lambda ctx, e: print(f"错误: {e}"))

# 3. 使用控制台输出
pipeline_config["data_sink"]["type"] = "console"
```

### Q: 怎么添加新的数据源？
A:
```python
from src.collect.framework import DataSource, register_data_source

@register_data_source("my_source")
class MySource(DataSource):
    def __init__(self, config):
        super().__init__(config)
        # 初始化
    
    def fetch(self, context):
        # 获取数据
        return DataChunk(...)
    
    def has_more(self):
        # 是否还有数据
        return True/False
    
    def reset(self):
        # 重置
        pass
```

---

## 下一步

- 查看 [FRAMEWORK_DESIGN.md](./FRAMEWORK_DESIGN.md) 了解完整架构
- 查看 [examples.py](./examples.py) 更多示例
- 开始创建你自己的插件！
