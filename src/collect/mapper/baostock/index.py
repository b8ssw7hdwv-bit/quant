"""Baostock指数Mapper"""
import pandas as pd
from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class BaostockIndexMapper(BaseMapper):
    """Baostock指数数据映射器"""

    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        """映射数据"""
        df = mapper_step_ctx.get_data_frame()
        
        if df.empty:
            mapper_step_ctx.set_mapped_data_frame(df)
            mapper_step_ctx.ready(0)
            return
        
        mapping = {
            "date": "trade_date",
            "code": "index_code",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price",
            "preclose": "pre_close_price",
            "volume": "volume_qty",
            "amount": "turnover_amt",
            "pctChg": "change_pct"
        }
        
        df = df.rename(columns=mapping)

        if "index_code" in df.columns:
            df["index_code"] = df["index_code"].apply(self._convert_code)

        if "close_price" in df.columns and "pre_close_price" in df.columns:
            df["change_price"] = pd.to_numeric(df["close_price"], errors='coerce') - pd.to_numeric(df["pre_close_price"], errors='coerce')

        df["data_source"] = "baostock"

        mapper_step_ctx.set_mapped_data_frame(df)
        mapper_step_ctx.ready(len(df))

    def _convert_code(self, code: str) -> str:
        """转换Baostock代码格式: sh.600000 -> 600000.SH"""
        if pd.isna(code) or not isinstance(code, str):
            return code
        parts = code.split(".")
        if len(parts) == 2:
            return f"{parts[1]}.{parts[0].upper()}"
        return code