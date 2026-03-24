"""Baostock指数Mapper"""
import pandas as pd

from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class BaostockIndexMapper(BaseMapper):
    """Baostock指数数据映射器"""

    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        df = mapper_step_ctx.get_data_frame()
        if df.empty:
            mapper_step_ctx.set_mapped_data_frame(df)
            mapper_step_ctx.ready(0)
            return

        mapped = self.apply_common_transformers(
            df,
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

        mapper_step_ctx.set_mapped_data_frame(mapped)
        self.finalize_mapping(exec_ctx, mapper_step_ctx, mapped)

    @staticmethod
    def _convert_code(code: str) -> str:
        if pd.isna(code) or not isinstance(code, str):
            return code
        parts = code.split(".")
        if len(parts) == 2:
            return f"{parts[1]}.{parts[0].upper()}"
        return code
