"""
通用采集框架 - 完整使用示例

运行方式：
    python -m src.collect.framework.usage_example
"""

import logging
import sys
from pathlib import Path

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def print_separator(title=""):
    """打印分隔线"""
    line = "=" * 80
    if title:
        print(f"\n{line}")
        print(f"  {title}")
        print(f"{line}\n")
    else:
        print(f"\n{line}\n")


def example_1_simple_csv():
    """示例1：简单的 CSV 文件处理"""
    print_separator("示例1：简单的 CSV 文件处理")
    
    try:
        from .core import DataType, DataChunk
        from .registry import PluginRegistry
        from .examples import (
            CsvFileDataSource,
            FieldFilterProcessor,
            JsonFileDataSink,
            ConsoleDataSink,
        )
        from .orchestrator import CollectPipeline, CollectOrchestrator
        
        # 创建测试 CSV 文件
        test_csv = Path("test_input.csv")
        with open(test_csv, 'w', encoding='utf-8') as f:
            f.write("name,email,age,city\n")
            f.write("张三,zhangsan@example.com,25,北京\n")
            f.write("李四,lisi@example.com,30,上海\n")
            f.write("王五,wangwu@example.com,28,广州\n")
        
        print(f"✓ 已创建测试文件: {test_csv}")
        
        # 配置流水线
        pipeline_config = {
            "name": "csv_to_json_example",
            "task_type": "file",
            "data_source": {
                "type": "csv_file",
                "config": {
                    "file_path": str(test_csv),
                    "delimiter": ",",
                    "encoding": "utf-8",
                    "batch_size": 2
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
                "type": "console",
                "config": {
                    "pretty_print": True,
                    "max_rows": 10
                }
            }
        }
        
        # 创建并执行
        pipeline = CollectPipeline.from_config(pipeline_config)
        orchestrator = CollectOrchestrator()
        
        # 注册钩子
        def on_start(ctx):
            print(f"▶ 任务开始: {ctx.task_name}")
        
        def on_chunk(ctx, chunk, num):
            print(f"  已处理 {num} 个数据块")
        
        def on_finish(ctx, result):
            print(f"▶ 任务完成!")
        
        orchestrator.register_hook("on_start", on_start)
        orchestrator.register_hook("on_chunk", on_chunk)
        orchestrator.register_hook("on_finish", on_finish)
        
        result = orchestrator.execute(pipeline)
        
        # 输出结果
        print_separator("执行结果")
        print(f"  任务ID: {result.task_id}")
        print(f"  成功: {'✓' if result.success else '✗'}")
        print(f"  处理块数: {result.chunks_processed}")
        print(f"  写入记录: {result.records_written}")
        if result.duration:
            print(f"  耗时: {result.duration:.2f}秒")
        
        # 清理
        test_csv.unlink(missing_ok=True)
        print(f"\n✓ 已清理测试文件")
        
        return result.success
        
    except Exception as e:
        logger.error(f"示例1执行失败: {e}", exc_info=True)
        return False


def example_2_framework_overview():
    """示例2：框架功能概览"""
    print_separator("示例2：框架功能概览")
    
    try:
        from .core import DataType, TaskType
        from .registry import PluginRegistry
        
        print("📦 支持的数据类型:")
        for dt in DataType:
            print(f"  - {dt.value}")
        
        print("\n🎯 支持的任务类型:")
        for tt in TaskType:
            print(f"  - {tt.value}")
        
        print("\n🔌 已注册的插件:")
        print("  数据源:")
        for name, info in PluginRegistry.list_data_sources().items():
            print(f"    - {name}: {info['class']}")
        
        print("  处理器:")
        for name, info in PluginRegistry.list_processors().items():
            print(f"    - {name}: {info['class']}")
        
        print("  输出:")
        for name, info in PluginRegistry.list_sinks().items():
            print(f"    - {name}: {info['class']}")
        
        return True
        
    except Exception as e:
        logger.error(f"示例2执行失败: {e}", exc_info=True)
        return False


def example_3_create_custom_plugin():
    """示例3：创建自定义插件"""
    print_separator("示例3：创建自定义插件")
    
    try:
        from .core import (
            DataSource,
            DataProcessor,
            DataSink,
            DataChunk,
            CollectContext,
            WriteResult,
            DataType,
        )
        from .registry import (
            register_data_source,
            register_processor,
            register_sink,
            PluginRegistry,
        )
        
        print("✓ 定义自定义数据源...")
        
        @register_data_source("simple_list", metadata={"version": "1.0", "author": "example"})
        class SimpleListDataSource(DataSource):
            """简单的列表数据源"""
            
            def __init__(self, config):
                super().__init__(config)
                self.data = config.get("data", [])
                self.current_index = 0
            
            def fetch(self, context):
                if self.current_index >= len(self.data):
                    return None
                
                item = self.data[self.current_index]
                self.current_index += 1
                
                return DataChunk(
                    data_type=DataType.UNSTRUCTURED,
                    content=[item],
                    metadata={"index": self.current_index - 1}
                )
            
            def has_more(self):
                return self.current_index < len(self.data)
            
            def reset(self):
                self.current_index = 0
        
        print("✓ 定义自定义处理器...")
        
        @register_processor("upper_case", metadata={"version": "1.0"})
        class UpperCaseProcessor(DataProcessor):
            """将字符串转为大写"""
            
            def process(self, chunk, context):
                if chunk.data_type != DataType.UNSTRUCTURED:
                    return chunk
                
                content = chunk.content
                if isinstance(content, list):
                    processed = []
                    for item in content:
                        if isinstance(item, dict):
                            processed_item = {}
                            for k, v in item.items():
                                if isinstance(v, str):
                                    processed_item[k] = v.upper()
                                else:
                                    processed_item[k] = v
                            processed.append(processed_item)
                        else:
                            processed.append(item)
                    
                    return DataChunk(
                        data_type=chunk.data_type,
                        content=processed,
                        metadata=chunk.metadata.copy()
                    )
                
                return chunk
        
        print("✓ 定义自定义输出...")
        
        @register_sink("memory", metadata={"version": "1.0"})
        class MemoryDataSink(DataSink):
            """内存输出（存储在列表中）"""
            
            def __init__(self, config):
                super().__init__(config)
                self.stored_data = []
            
            def write(self, chunk, context):
                if not chunk.is_empty():
                    self.stored_data.append(chunk.content)
                return WriteResult.success(len(chunk.content) if hasattr(chunk.content, '__len__') else 1)
            
            def flush(self):
                pass
        
        print("\n✓ 使用自定义插件...")
        
        from .orchestrator import CollectPipeline, CollectOrchestrator
        
        pipeline_config = {
            "name": "custom_plugin_example",
            "task_type": "custom",
            "data_source": {
                "type": "simple_list",
                "config": {
                    "data": [
                        {"name": "apple", "color": "red"},
                        {"name": "banana", "color": "yellow"},
                        {"name": "cherry", "color": "red"}
                    ]
                }
            },
            "processors": [
                {"type": "upper_case", "config": {}}
            ],
            "data_sink": {
                "type": "memory",
                "config": {}
            }
        }
        
        pipeline = CollectPipeline.from_config(pipeline_config)
        orchestrator = CollectOrchestrator()
        result = orchestrator.execute(pipeline)
        
        # 获取存储的数据
        sink_instance = pipeline.data_sink
        if hasattr(sink_instance, 'stored_data'):
            print("\n📝 处理后的数据:")
            for i, data in enumerate(sink_instance.stored_data):
                print(f"  块{i}: {data}")
        
        print(f"\n✓ 执行完成: {'成功' if result.success else '失败'}")
        
        return True
        
    except Exception as e:
        logger.error(f"示例3执行失败: {e}", exc_info=True)
        return False


def main():
    """主函数"""
    print_separator("通用采集框架 - 使用示例")
    
    results = {}
    
    # 运行示例
    results["示例1"] = example_1_simple_csv()
    results["示例2"] = example_2_framework_overview()
    results["示例3"] = example_3_create_custom_plugin()
    
    # 汇总
    print_separator("汇总")
    all_passed = True
    for name, passed in results.items():
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"  {name}: {status}")
        if not passed:
            all_passed = False
    
    print_separator()
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
