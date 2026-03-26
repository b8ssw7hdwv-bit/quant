"""Baostock指数Mapper"""
import pandas as pd

from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class BaostockIndexMapper(BaseMapper):
    """Baostock指数数据映射器"""

    def _map_internal(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext, mapped: pd.DataFrame) -> None:
        """
        实际数据映射逻辑（实现父类抽象方法）
        
        只负责业务特定的字段映射和转换
        
        Args:
            exec_ctx: 执行上下文
            mapper_step_ctx: Mapper 步骤上下文
            mapped: 经过通用转换后的数据
        """
        # 复制数据以避免修改原始数据
        mapped = mapped.copy()
        
        # 应用额外的字段映射和转换
        mapped = self.apply_common_transformers(
            mapped,
            field_mapping={
                "date": "trade_date",
                "code": "index_code",
                "open": "open_price",
                "high": "high_price",
                "low": "low_price",
                "close": "close_price",
                "preclose": "pre_close_price",
                "volume": "volume_qty",
                "amount": "turnover_amt",
                "pctChg": "change_pct",
            },
            default_values={"data_source": "baostock", "adj_type": "3"},
        )
        mapped["trade_date"] = pd.to_datetime(mapped["trade_date"], errors="coerce").dt.date
        mapped["index_code"] = mapped["index_code"].apply(self._convert_code)
        if "close_price" in mapped.columns and "pre_close_price" in mapped.columns:
            mapped["change_price"] = pd.to_numeric(mapped["close_price"], errors="coerce") - pd.to_numeric(
                mapped["pre_close_price"], errors="coerce"
            )

        # 标记完成并传递映射后的数据
        mapper_step_ctx.ready(mapped)

    @staticmethod
    def _convert_code(code: str) -> str:
        if pd.isna(code) or not isinstance(code, str):
            return code
        parts = code.split(".")
        if len(parts) == 2:
            return f"{parts[1]}.{parts[0].upper()}"
        return code
