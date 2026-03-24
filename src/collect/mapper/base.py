"""Mapper基类"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import pandas as pd

from ..context import ExecutionContext, MapperStepContext
from ..exceptions import DataValidationError


@dataclass
class FieldMapping:
    source: str
    target: str
    transform: Any = None
    default: Any = None
    required: bool = False

    def apply(self, df: pd.DataFrame) -> pd.DataFrame:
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
    """Mapper抽象基类"""

    def __init__(self, config: dict):
        self.config = config
        self._field_mapping = config.get("field_mapping", {})
        self._type_converters = config.get("type_converters", {})
        self._default_values = config.get("default_values", {})

    @abstractmethod
    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        pass

    def apply_common_transformers(
        self,
        df: pd.DataFrame,
        field_mapping: dict[str, str] | None = None,
        type_converters: dict[str, Any] | None = None,
        default_values: dict[str, Any] | None = None,
    ) -> pd.DataFrame:
        transformed = df.copy()
        effective_mapping = {**(field_mapping or {}), **self._field_mapping}
        if effective_mapping:
            transformed = transformed.rename(columns=effective_mapping)

        for column, converter in {**(type_converters or {}), **self._type_converters}.items():
            if column not in transformed.columns:
                continue
            transformed[column] = self._convert_series(transformed[column], converter)

        for column, value in {**(default_values or {}), **self._default_values}.items():
            if column not in transformed.columns:
                transformed[column] = value
            else:
                transformed[column] = transformed[column].fillna(value)

        return transformed

    def finalize_mapping(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext, df: pd.DataFrame) -> None:
        if getattr(exec_ctx, "mode", None) == "async":
            mapped_path = exec_ctx.persist_current_step_dataframe(df, mapped=True)
            mapper_step_ctx.ready(len(df), mapped_path)
        else:
            mapper_step_ctx.ready(len(df), df)

    @staticmethod
    def _convert_series(series: pd.Series, converter: Any) -> pd.Series:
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
        return series


class MapperFactory:
    """Mapper工厂类"""

    _mappers = {}

    @classmethod
    def register(cls, mapper_type: str, mapper_class: type):
        cls._mappers[mapper_type] = mapper_class

    @classmethod
    def get(cls, mapper_type: str, config: dict = None) -> BaseMapper:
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
