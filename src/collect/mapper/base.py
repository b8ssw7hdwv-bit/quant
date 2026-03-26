import pandas as pd
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from ..context import ExecutionContext, MapperStepContext
from ..exceptions import DataValidationError
from src.config import MapperConfig

logger = logging.getLogger(__name__)


@dataclass
class FieldMapping:
    """字段映射配置"""
    source: str
    target: str
    transform: Optional[Callable] = None
    default: Any = None
    required: bool = False

    def apply(self, df: pd.DataFrame) -> pd.DataFrame:
        """应用字段映射"""
        if self.source not in df.columns:
            if self.required:
                raise DataValidationError(f"Required column '{self.source}' not found")
            result = df.copy()
            result[self.target] = self.default
            return result

        result = df.copy()
        result[self.target] = result[self.source]
        
        if self.transform is not None:
            result[self.target] = result[self.target].apply(self.transform)
        
        if self.default is not None:
            result[self.target] = result[self.target].fillna(self.default)
        
        return result


class BaseMapper(ABC):
    """
    Mapper 抽象基类（模板方法模式）
    
    设计原则：
    1. 父类负责通用逻辑，子类负责核心业务逻辑
    2. 模板方法定义整体流程，抽象方法由子类实现
    3. 明确职责边界，避免子类干预父类逻辑
    
    模板方法定义流程：
    1. map() - 模板方法（final），定义整体流程
    2. _map_internal() - 抽象方法，子类实现核心映射逻辑
    3. _build_field_mappings() - 钩子方法，可选覆盖
    4. _validate_mapped_data() - 钩子方法，可选覆盖
    
    通用功能（父类自动处理）：
    - 空数据检查：自动跳过空数据
    - 字段映射：根据配置自动重命名字段
    - 类型转换：根据配置自动转换数据类型
    - 默认值填充：根据配置自动填充默认值
    - 错误处理：统一捕获和传播异常
    
    使用方式：
    1. 子类必须实现 _map_internal() 方法
    2. 子类在 _map_internal() 中必须：
       - 接收 mapped 参数（经过通用转换后的数据）
       - 实现具体的映射逻辑
       - 调用 mapper_step_ctx.ready(mapped_df) 标记完成并传递映射后的数据
    3. 子类不应重写 map() 方法
    4. 子类可选择性覆盖：
       - _build_field_mappings()：自定义字段映射逻辑
       - _validate_mapped_data()：自定义数据验证逻辑
    
    配置说明：
    - field_mapping: 字段映射配置
    - type_converters: 类型转换器配置
    - default_values: 默认值配置
    
    自动逻辑与子类接管边界：
    - 自动逻辑：字段重命名、类型转换、默认值填充等通用操作
    - 子类接管：业务特定的映射逻辑、派生字段计算、特殊数据验证
    """

    def __init__(self, config: dict):
        if config is None:
            raise ValueError("config is required")
        if not isinstance(config, dict):
            raise ValueError("config must be a dictionary")
        
        # 使用 MapperConfig 验证配置
        mapper_config = MapperConfig.from_dict(config)
        errors = mapper_config.validate()
        if errors:
            raise ValueError(f"Invalid mapper config: {errors}")
        
        self.config = config
        self._field_mapping = config.get("field_mapping", {})
        self._type_converters = config.get("type_converters", {})
        self._default_values = config.get("default_values", {})
        
        logger.info(f"Mapper initialized: {self.__class__.__name__}")

    # ========================================================================
    # 模板方法（final）- 定义整体流程
    # ========================================================================
    
    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        """
        映射数据（模板方法，final）
        
        流程：
        1. 获取原始数据
        2. 空数据检查
        3. 应用字段映射
        4. 应用类型转换
        5. 填充默认值
        6. 子类核心映射（_map_internal）
        7. 数据验证
        
        子类需要在 _map_internal 中手动调用 mapper_step_ctx.ready(mapped_df) 来标记完成
        """
        # 1. 获取原始数据
        df = mapper_step_ctx.get_data_frame()
        # 2. 空数据检查
        if df.empty:
            logger.debug("Empty data, skipping map")
            mapper_step_ctx.ready(df)
            return
        
        logger.info(f"Mapping data: {len(df)} rows")
        
        try:
            # 3-5. 通用转换
            mapped = self._apply_common_transformers(df)
            
            # 6. 子类核心映射（子类必须在其中调用 ready(mapped_df)）
            self._map_internal(exec_ctx, mapper_step_ctx, mapped)
            
        except Exception as e:
            logger.error(f"Map failed: {e}", exc_info=True)
            raise

    # ========================================================================
    # 抽象方法 - 子类必须实现
    # ========================================================================
    
    @abstractmethod
    def _map_internal(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext, mapped: pd.DataFrame) -> None:
        """
        实际数据映射逻辑（子类实现）
        
        只负责业务特定的字段映射和转换，不包含：
        - 通用字段映射（父类 _apply_common_transformers 处理）
        - 类型转换（父类处理）
        - 验证（父类 _validate_mapped_data 处理）
        
        子类必须在方法结束前调用 mapper_step_ctx.ready(mapped_df) 来标记完成
        
        Args:
            exec_ctx: 执行上下文
            mapper_step_ctx: Mapper 步骤上下文
            mapped: 经过通用转换后的数据
        """
        pass

    # ========================================================================
    # 钩子方法 - 子类可选覆盖
    # ========================================================================
    
    def _build_field_mappings(self) -> List[FieldMapping]:
        """
        构建字段映射列表（钩子方法，可选覆盖）
        
        默认实现从配置读取
        
        Returns:
            FieldMapping 列表
        """
        mappings = []
        for source, target in self._field_mapping.items():
            mappings.append(FieldMapping(source=source, target=target))
        return mappings


    # ========================================================================
    # 通用方法 - 模板方法调用
    # ========================================================================
    
    def _apply_common_transformers(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        应用通用转换
        
        包括：
        1. 字段重命名
        2. 类型转换
        3. 默认值填充
        
        Args:
            df: 原始 DataFrame
            
        Returns:
            pd.DataFrame: 转换后的数据
        """
        transformed = df.copy()
        
        # 1. 字段重命名
        if self._field_mapping:
            transformed = transformed.rename(columns=self._field_mapping)
        
        # 2. 类型转换
        for column, converter in self._type_converters.items():
            if column in transformed.columns:
                transformed[column] = self._convert_series(transformed[column], converter)
        
        # 3. 默认值填充
        for column, value in self._default_values.items():
            if column in transformed.columns:
                transformed[column] = transformed[column].fillna(value)
            else:
                transformed[column] = value
        
        return transformed
    


    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def _convert_series(self, series: pd.Series, converter: Any) -> pd.Series:
        """
        转换 Series 类型
        
        Args:
            series: 要转换的 Series
            converter: 转换器（函数或类型名）
            
        Returns:
            pd.Series: 转换后的 Series
        """
        if callable(converter):
            return series.apply(converter)
        
        if converter in {"int", "int64"}:
            return pd.to_numeric(series, errors="coerce").fillna(0).astype("int64")
        if converter in {"float", "float64"}:
            return pd.to_numeric(series, errors="coerce")
        if converter == "bool":
            return series.astype(bool)
        if converter == "str":
            return series.astype(str)
        if converter == "date":
            return pd.to_datetime(series, errors="coerce").dt.date
        
        # 未知转换器，返回原数据
        logger.warning(f"Unknown converter: {converter}")
        return series

    def apply_common_transformers(
        self,
        df: pd.DataFrame,
        field_mapping: Optional[Dict[str, str]] = None,
        type_converters: Optional[Dict[str, Any]] = None,
        default_values: Optional[Dict[str, Any]] = None,
    ) -> pd.DataFrame:
        """
        应用通用转换器（便捷方法，供子类调用）
        
        Args:
            df: DataFrame
            field_mapping: 字段映射
            type_converters: 类型转换器
            default_values: 默认值
            
        Returns:
            pd.DataFrame: 转换后的数据
        """
        transformed = df.copy()
        
        # 合并配置
        effective_mapping = {**(field_mapping or {}), **self._field_mapping}
        effective_converters = {**(type_converters or {}), **self._type_converters}
        effective_defaults = {**(default_values or {}), **self._default_values}
        
        # 字段重命名
        if effective_mapping:
            transformed = transformed.rename(columns=effective_mapping)
        
        # 类型转换
        for column, converter in effective_converters.items():
            if column in transformed.columns:
                transformed[column] = self._convert_series(transformed[column], converter)
        
        # 默认值填充
        for column, value in effective_defaults.items():
            if column not in transformed.columns:
                transformed[column] = value
            else:
                transformed[column] = transformed[column].fillna(value)
        
        return transformed


class MapperFactory:
    """Mapper 工厂类"""
    
    _mappers = {}

    @classmethod
    def register(cls, mapper_type: str, mapper_class: type):
        """注册 Mapper 类"""
        cls._mappers[mapper_type] = mapper_class
        logger.info(f"Registered mapper: {mapper_type} -> {mapper_class.__name__}")

    @classmethod
    def get(cls, mapper_type: str, config: dict = None) -> BaseMapper:
        """
        获取 Mapper 实例
        
        Args:
            mapper_type: Mapper 类型
            config: 配置
            
        Returns:
            Mapper 实例
        """
        config = config or {}

        if mapper_type not in cls._mappers:
            if "baostock" in mapper_type:
                if "index" in mapper_type:
                    from .baostock.index import BaostockIndexMapper
                    cls._mappers[mapper_type] = BaostockIndexMapper
                else:
                    from .baostock.daily import BaostockDailyMapper
                    cls._mappers[mapper_type] = BaostockDailyMapper
            elif "tushare" in mapper_type:
                from .tushare.daily import TushareDailyMapper
                cls._mappers[mapper_type] = TushareDailyMapper
            else:
                from .baostock.daily import BaostockDailyMapper
                cls._mappers[mapper_type] = BaostockDailyMapper

        return cls._mappers[mapper_type](config)
