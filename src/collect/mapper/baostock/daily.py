"""Baostock日线Mapper"""
import pandas as pd
from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class BaostockDailyMapper(BaseMapper):
    """Baostock日线数据映射器"""

    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        """映射数据"""
        df = mapper_step_ctx.get_data_frame()
        
        if df.empty:
            mapper_step_ctx.set_mapped_data_frame(df)
            mapper_step_ctx.ready(0)
            return
        
        mapping = {
            "date": "trade_date",
            "code": "code",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price",
            "preclose": "pre_close_price",
            "volume": "volume_qty",
            "amount": "turnover_amt",
            "adjustflag": "adj_type",
            "turn": "turnover_rate",
            "tradestatus": "is_suspended",
            "pctChg": "change_pct",
            "peTTM": "pe_ttm",
            "pbMRQ": "pb_ratio",
            "psTTM": "ps_ttm",
            "pcfNcfTTM": "pcf_ncf_ttm",
            "isST": "is_st",
        }
        df = df.rename(columns=mapping)

        if "code" in df.columns:
            df["code"] = df["code"].apply(self._convert_code)
            df["stock_code"] = df["code"]

        if "close_price" in df.columns and "pre_close_price" in df.columns:
            df["change_price"] = pd.to_numeric(df["close_price"], errors='coerce') - pd.to_numeric(df["pre_close_price"], errors='coerce')

        if "adj_type" in df.columns:
            df["adj_type"] = df["adj_type"].map({"1": "1", "2": "2", "3": "3"}).fillna("3")

        if "is_suspended" in df.columns:
            df["is_suspended"] = df["is_suspended"].astype(str).map({"0": False, "1": True}).fillna(True).astype(bool)

        if "is_st" in df.columns:
            df["is_st"] = df["is_st"].astype(str).map({"0": False, "1": True}).fillna(False).astype(bool)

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
