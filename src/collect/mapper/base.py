"""
Mapper 基类 - 模板方法模式

设计原则：
1. 模板方法定义流程框架（map 方法）
2. 抽象方法由子类实现核心映射逻辑（_map_internal）
3. 通用逻辑（字段映射/类型转换/验证）在父类实现
4. 子类只关注业务特定的映射规则

使用示例：
```python
class BaostockDailyMapper(BaseMapper):
    def _map_internal(self, df):
        # 只负责字段映射和转换
        mapped = df.rename(columns={
            "date": "trade_date",
            "open": "open_price",
            ...
        })
        return mapped
```
"""
import pandas as pd
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from ..context import ExecutionContext, MapperStepContext
from ..exceptions import DataValidationError, DataTransformError, MappingConfigError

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
    
    模板方法定义流程：
    1. map() - 模板方法（final），定义整体流程
    2. _map_internal() - 抽象方法，子类实现核心映射逻辑
    3. _build_field_mappings() - 钩子方法，可选覆盖
    4. _validate_mapped_data() - 钩子方法，可选覆盖
    
    通用功能：
    - 字段映射
    - 类型转换
    - 默认值填充
    - 数据验证
    """

    def __init__(self, config: dict):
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
        8. 标记完成
        
        子类不需要覆盖此方法，只需实现 _map_internal()
        """
        # 1. 获取原始数据
        df = mapper_step_ctx.get_data_frame()
        
        # 2. 空数据检查
        if df.empty:
            logger.debug("Empty data, skipping map")
            mapper_step_ctx.set_mapped_data_frame(df)
            mapper_step_ctx.ready(0)
            return
        
        logger.info(f"Mapping data: {len(df)} rows")
        
        try:
            # 3-5. 通用转换
            mapped = self._apply_common_transformers(df)
            
            # 6. 子类核心映射
            mapped = self._map_internal(mapped)
            
            # 7. 数据验证
            self._validate_mapped_data(mapped)
            
            # 8. 标记完成
            self._finalize_mapping(exec_ctx, mapper_step_ctx, mapped)
            
            logger.info(f"Map completed: {len(mapped)} rows")
            
        except Exception as e:
            logger.error(f"Map failed: {e}", exc_info=True)
            mapper_step_ctx.fail(str(e))
            raise

    # ========================================================================
    # 抽象方法 - 子类必须实现
    # ========================================================================
    
    @abstractmethod
    def _map_internal(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        实际数据映射逻辑（子类实现）
        
        只负责业务特定的字段映射和转换，不包含：
        - 通用字段映射（父类 _apply_common_transformers 处理）
        - 类型转换（父类处理）
        - 验证（父类 _validate_mapped_data 处理）
        
        Args:
            df: 已经过通用转换的 DataFrame
            
        Returns:
            pd.DataFrame: 映射后的数据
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
    
    def _validate_mapped_data(self, df: pd.DataFrame) -> None:
        """
        数据验证（钩子方法，可选覆盖）
        
        默认实现：检查必填列是否存在
        
        Args:
            df: 映射后的数据
        """
        pass  # 子类可以覆盖以实现更复杂的验证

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
    
    def _finalize_mapping(
        self, 
        exec_ctx: ExecutionContext, 
        mapper_step_ctx: MapperStepContext, 
        df: pd.DataFrame
    ) -> None:
        """
        标记映射完成
        
        Args:
            exec_ctx: 执行上下文
            mapper_step_ctx: Mapper 步骤上下文
            df: 映射后的数据
        """
        if getattr(exec_ctx, "mode", None) == "async":
            # 异步模式：保存 CSV
            mapped_path = exec_ctx.persist_current_step_dataframe(df, mapped=True)
            mapper_step_ctx.ready(len(df), mapped_path)
        else:
            # 同步模式：内存传递
            mapper_step_ctx.ready(len(df), df)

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
