"""
示例插件 - 展示如何使用通用采集框架

包含示例：
- CSV 文件数据源
- 简单数据处理器
- 控制台输出
- 完整的使用示例
"""

import os
import csv
import json
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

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
)
from .orchestrator import CollectPipeline, CollectOrchestrator


logger = logging.getLogger(__name__)


# ============================================================================
# 示例 1: CSV 文件数据源
# ============================================================================

@register_data_source("csv_file", metadata={"version": "1.0", "author": "framework"})
class CsvFileDataSource(DataSource):
    """CSV 文件数据源"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.file_path = config.get("file_path", "")
        self.delimiter = config.get("delimiter", ",")
        self.encoding = config.get("encoding", "utf-8")
        self.batch_size = config.get("batch_size", 100)
        self._reader = None
        self._file = None
        self._has_more = True
    
    def _initialize_internal(self, context: CollectContext) -> None:
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"CSV file not found: {self.file_path}")
        
        logger.info(f"Opening CSV file: {self.file_path}")
        self._file = open(self.file_path, 'r', encoding=self.encoding)
        self._reader = csv.DictReader(self._file, delimiter=self.delimiter)
        self._has_more = True
    
    def fetch(self, context: CollectContext) -> Optional[DataChunk]:
        if not self._has_more:
            return None
        
        rows = []
        try:
            for _ in range(self.batch_size):
                if self._reader is None:
                    break
                row = next(self._reader, None)
                if row is None:
                    self._has_more = False
                    break
                rows.append(row)
        except StopIteration:
            self._has_more = False
        
        if not rows:
            return None
        
        return DataChunk(
            data_type=DataType.UNSTRUCTURED,
            content=rows,
            metadata={
                "source": "csv_file",
                "file_path": self.file_path,
                "row_count": len(rows)
            }
        )
    
    def has_more(self) -> bool:
        return self._has_more
    
    def reset(self) -> None:
        self.close()
        self._has_more = True
        self._reader = None
        self._file = None
    
    def close(self) -> None:
        if self._file:
            self._file.close()
            self._file = None
            logger.info(f"Closed CSV file: {self.file_path}")


# ============================================================================
# 示例 2: 简单字段过滤处理器
# ============================================================================

@register_processor("field_filter", metadata={"version": "1.0", "author": "framework"})
class FieldFilterProcessor(DataProcessor):
    """字段过滤处理器 - 只保留指定字段"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.keep_fields = config.get("keep_fields", [])
        self.remove_fields = config.get("remove_fields", [])
    
    def process(self, chunk: DataChunk, context: CollectContext) -> DataChunk:
        if chunk.is_empty():
            return chunk
        
        if chunk.data_type == DataType.UNSTRUCTURED:
            content = chunk.content
            if isinstance(content, list):
                filtered_rows = []
                for row in content:
                    filtered_row = {}
                    
                    if self.keep_fields:
                        for field in self.keep_fields:
                            if field in row:
                                filtered_row[field] = row[field]
                    elif self.remove_fields:
                        filtered_row = {k: v for k, v in row.items() if k not in self.remove_fields}
                    else:
                        filtered_row = row.copy()
                    
                    filtered_rows.append(filtered_row)
                
                return DataChunk(
                    data_type=chunk.data_type,
                    content=filtered_rows,
                    metadata=chunk.metadata.copy()
                )
        
        return chunk


# ============================================================================
# 示例 3: 控制台输出
# ============================================================================

@register_sink("console", metadata={"version": "1.0", "author": "framework"})
class ConsoleDataSink(DataSink):
    """控制台输出"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.pretty_print = config.get("pretty_print", True)
        self.max_rows = config.get("max_rows", 10)
    
    def write(self, chunk: DataChunk, context: CollectContext) -> WriteResult:
        if chunk.is_empty():
            return WriteResult.success(0)
        
        print(f"\n{'='*80}")
        print(f"Data Chunk: {chunk.chunk_id}")
        print(f"Data Type: {chunk.data_type.value}")
        print(f"Metadata: {json.dumps(chunk.metadata, ensure_ascii=False, indent=2)}")
        print(f"{'='*80}\n")
        
        row_count = 0
        if chunk.data_type == DataType.UNSTRUCTURED:
            content = chunk.content
            if isinstance(content, list):
                for i, row in enumerate(content[:self.max_rows]):
                    if self.pretty_print:
                        print(f"Row {i + 1}:")
                        print(json.dumps(row, ensure_ascii=False, indent=2))
                    else:
                        print(row)
                    print()
                    row_count += 1
                
                if len(content) > self.max_rows:
                    print(f"... and {len(content) - self.max_rows} more rows\n")
        
        elif chunk.data_type == DataType.TEXT:
            print(chunk.content)
            row_count = 1
        
        elif chunk.data_type == DataType.BINARY:
            print(f"Binary data, size: {len(chunk.content)} bytes")
            row_count = 1
        
        return WriteResult.success(row_count)
    
    def flush(self) -> None:
        pass


# ============================================================================
# 示例 4: JSON 文件输出
# ============================================================================

@register_sink("json_file", metadata={"version": "1.0", "author": "framework"})
class JsonFileDataSink(DataSink):
    """JSON 文件输出"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.file_path = config.get("file_path", "output.json")
        self.indent = config.get("indent", 2)
        self._all_data = []
    
    def write(self, chunk: DataChunk, context: CollectContext) -> WriteResult:
        if chunk.is_empty():
            return WriteResult.success(0)
        
        row_count = 0
        if chunk.data_type in (DataType.UNSTRUCTURED, DataType.STRUCTURED):
            content = chunk.content
            if isinstance(content, list):
                self._all_data.extend(content)
                row_count = len(content)
            else:
                self._all_data.append(content)
                row_count = 1
        
        return WriteResult.success(row_count)
    
    def flush(self) -> None:
        if self._all_data:
            logger.info(f"Writing {len(self._all_data)} records to {self.file_path}")
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(self._all_data, f, ensure_ascii=False, indent=self.indent)
            logger.info(f"Successfully wrote to {self.file_path}")


# ============================================================================
# 使用示例
# ============================================================================

def example_csv_to_json():
    """示例：从 CSV 文件读取，过滤字段，输出到 JSON 文件"""
    
    pipeline_config = {
        "name": "csv_to_json_example",
        "task_type": "file",
        "data_source": {
            "type": "csv_file",
            "config": {
                "file_path": "input.csv",
                "batch_size": 50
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
                "file_path": "output.json"
            }
        }
    }
    
    pipeline = CollectPipeline.from_config(pipeline_config)
    orchestrator = CollectOrchestrator()
    
    result = orchestrator.execute(pipeline)
    
    print(f"\n{'='*80}")
    print(f"Task Finished: {result.success}")
    print(f"Chunks Processed: {result.chunks_processed}")
    print(f"Records Written: {result.records_written}")
    print(f"Duration: {result.duration:.2f}s")
    print(f"{'='*80}\n")
    
    return result


def example_with_console():
    """示例：从 CSV 文件读取，输出到控制台"""
    
    pipeline_config = {
        "name": "csv_to_console_example",
        "task_type": "file",
        "data_source": {
            "type": "csv_file",
            "config": {
                "file_path": "input.csv",
                "batch_size": 10
            }
        },
        "processors": [],
        "data_sink": {
            "type": "console",
            "config": {
                "pretty_print": True,
                "max_rows": 5
            }
        }
    }
    
    pipeline = CollectPipeline.from_config(pipeline_config)
    orchestrator = CollectOrchestrator()
    
    def on_chunk(context, chunk, chunk_num):
        print(f"Processed chunk {chunk_num}")
    
    orchestrator.register_hook("on_chunk", on_chunk)
    
    result = orchestrator.execute(pipeline)
    
    return result


if __name__ == "__main__":
    import sys
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    if len(sys.argv) > 1 and sys.argv[1] == "console":
        example_with_console()
    else:
        example_csv_to_json()
