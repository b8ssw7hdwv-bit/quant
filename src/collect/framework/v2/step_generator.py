"""
步骤生成器 - 根据不同策略生成执行步骤
"""

import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

from .models import Step, Task


logger = logging.getLogger(__name__)


@dataclass
class StepGenerationContext:
    """步骤生成上下文"""
    task: Task
    job_config: Dict[str, Any]
    task_config: Dict[str, Any]
    existing_steps: List[Step]


class StepGenerator(ABC):
    """步骤生成器抽象接口"""
    
    @abstractmethod
    def generate(self, context: StepGenerationContext) -> List[Step]:
        """生成步骤列表"""
        pass
    
    @abstractmethod
    def can_handle(self, context: StepGenerationContext) -> bool:
        """判断是否能处理该任务"""
        pass


class FinancialDataStepGenerator(StepGenerator):
    """金融数据采集步骤生成器"""
    
    def can_handle(self, context: StepGenerationContext) -> bool:
        """判断是否是金融数据采集任务"""
        return context.task_config.get('collector_type') in ['financial', 'market', 'quote']
    
    def generate(self, context: StepGenerationContext) -> List[Step]:
        """生成金融数据采集步骤"""
        steps = []
        
        step1 = Step(
            name="验证数据源配置",
            config={"action": "validate_config"},
            metadata={"phase": "validation"}
        )
        steps.append(step1)
        
        source_type = context.task_config.get('source_type', 'csv')
        
        if source_type == 'csv':
            step2 = Step(
                name="读取CSV文件",
                config={"action": "read_csv", "file_path": context.task_config.get('file_path')},
                metadata={"phase": "read"}
            )
        elif source_type == 'api':
            step2 = Step(
                name="调用API获取数据",
                config={"action": "fetch_api", "url": context.task_config.get('api_url')},
                metadata={"phase": "read"}
            )
        else:
            step2 = Step(
                name="读取数据源",
                config={"action": "read_source"},
                metadata={"phase": "read"}
            )
        steps.append(step2)
        
        step3 = Step(
            name="数据清洗和转换",
            config={"action": "transform", "rules": context.task_config.get('transform_rules', {})},
            metadata={"phase": "transform"}
        )
        steps.append(step3)
        
        step4 = Step(
            name="数据验证",
            config={"action": "validate_data", "rules": context.task_config.get('validation_rules', {})},
            metadata={"phase": "validation"}
        )
        steps.append(step4)
        
        destination_type = context.task_config.get('destination_type', 'database')
        
        if destination_type == 'database':
            step5 = Step(
                name="写入数据库",
                config={"action": "write_database", "table": context.task_config.get('table_name')},
                metadata={"phase": "write"}
            )
        elif destination_type == 'file':
            step5 = Step(
                name="写入文件",
                config={"action": "write_file", "path": context.task_config.get('output_path')},
                metadata={"phase": "write"}
            )
        else:
            step5 = Step(
                name="存储数据",
                config={"action": "write_data"},
                metadata={"phase": "write"}
            )
        steps.append(step5)
        
        logger.info(f"Generated {len(steps)} steps for financial data task")
        return steps


class WebPageStepGenerator(StepGenerator):
    """网页采集步骤生成器"""
    
    def can_handle(self, context: StepGenerationContext) -> bool:
        """判断是否是网页采集任务"""
        return context.task_config.get('collector_type') in ['webpage', 'crawler', 'scraper']
    
    def generate(self, context: StepGenerationContext) -> List[Step]:
        """生成网页采集步骤"""
        steps = []
        
        step1 = Step(
            name="初始化爬虫",
            config={"action": "init_crawler", "headers": context.task_config.get('headers', {})},
            metadata={"phase": "init"}
        )
        steps.append(step1)
        
        urls = context.task_config.get('urls', [])
        for i, url in enumerate(urls):
            step = Step(
                name=f"抓取页面 {i+1}",
                config={"action": "fetch_page", "url": url},
                metadata={"phase": "fetch", "url_index": i}
            )
            steps.append(step)
            
            parse_step = Step(
                name=f"解析页面 {i+1}",
                config={"action": "parse_page", "selectors": context.task_config.get('selectors', {})},
                metadata={"phase": "parse", "url_index": i}
            )
            steps.append(parse_step)
        
        step_last = Step(
            name="存储结果",
            config={"action": "save_results", "output": context.task_config.get('output')},
            metadata={"phase": "save"}
        )
        steps.append(step_last)
        
        logger.info(f"Generated {len(steps)} steps for webpage crawl task")
        return steps


class NewsStepGenerator(StepGenerator):
    """新闻资讯采集步骤生成器"""
    
    def can_handle(self, context: StepGenerationContext) -> bool:
        """判断是否是新闻采集任务"""
        return context.task_config.get('collector_type') in ['news', 'article', 'media']
    
    def generate(self, context: StepGenerationContext) -> List[Step]:
        """生成新闻采集步骤"""
        steps = []
        
        step1 = Step(
            name="获取新闻列表",
            config={"action": "fetch_list", "source": context.task_config.get('source')},
            metadata={"phase": "list"}
        )
        steps.append(step1)
        
        step2 = Step(
            name="过滤已采集新闻",
            config={"action": "filter_existing"},
            metadata={"phase": "filter"}
        )
        steps.append(step2)
        
        step3 = Step(
            name="批量采集新闻详情",
            config={"action": "fetch_details", "batch_size": context.task_config.get('batch_size', 10)},
            metadata={"phase": "details"}
        )
        steps.append(step3)
        
        step4 = Step(
            name="内容提取和清洗",
            config={"action": "extract_content"},
            metadata={"phase": "extract"}
        )
        steps.append(step4)
        
        step5 = Step(
            name="去重和分类",
            config={"action": "deduplicate_and_classify"},
            metadata={"phase": "process"}
        )
        steps.append(step5)
        
        step6 = Step(
            name="存储新闻数据",
            config={"action": "save_news"},
            metadata={"phase": "save"}
        )
        steps.append(step6)
        
        logger.info(f"Generated {len(steps)} steps for news collection task")
        return steps


class StepGeneratorRegistry:
    """步骤生成器注册表"""
    
    def __init__(self):
        self._generators: List[StepGenerator] = []
        self._register_default_generators()
    
    def _register_default_generators(self):
        """注册默认的步骤生成器"""
        self.register_generator(FinancialDataStepGenerator())
        self.register_generator(WebPageStepGenerator())
        self.register_generator(NewsStepGenerator())
    
    def register_generator(self, generator: StepGenerator) -> None:
        """注册步骤生成器"""
        self._generators.append(generator)
        logger.info(f"Registered step generator: {generator.__class__.__name__}")
    
    def get_generator(self, context: StepGenerationContext) -> Optional[StepGenerator]:
        """获取适合的步骤生成器"""
        for generator in self._generators:
            if generator.can_handle(context):
                return generator
        return None
    
    def generate_steps(self, context: StepGenerationContext) -> List[Step]:
        """生成步骤"""
        generator = self.get_generator(context)
        if generator:
            return generator.generate(context)
        
        logger.warning(f"No step generator found for task: {context.task.task_id}")
        return self._generate_default_steps(context)
    
    def _generate_default_steps(self, context: StepGenerationContext) -> List[Step]:
        """生成默认步骤"""
        step = Step(
            name="执行默认采集",
            config={"action": "default_collect"},
            metadata={"phase": "default"}
        )
        return [step]


# 全局注册表实例
_step_generator_registry = StepGeneratorRegistry()


def get_step_generator_registry() -> StepGeneratorRegistry:
    """获取步骤生成器注册表"""
    return _step_generator_registry
