"""Tushare日线Mapper"""
import pandas as pd
from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class TushareDailyMapper(BaseMapper):
    """Tushare日线数据映射器"""

    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        """映射数据"""
        df = mapper_step_ctx.get_data_frame()
        
        if df.empty:
            mapper_step_ctx.set_mapped_data_frame(df)
            mapper_step_ctx.ready(0)
            return
        
        mapping = {
            "ts_code": "stock_code",
            "trade_date": "trade_date",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price",
            "pre_close": "pre_close_price",
            "vol": "volume_qty",
            "amount": "turnover_amt",
            "change": "change_price",
            "pct_chg": "change_pct",
            "turnover_rate": "turnover_rate",
        }
        df = df.rename(columns=mapping)

        if "volume_qty" in df.columns:
            df["volume_qty"] = pd.to_numeric(df["volume_qty"], errors="coerce").fillna(0).astype("int64")

        if "turnover_amt" in df.columns:
            df["turnover_amt"] = pd.to_numeric(df["turnover_amt"], errors="coerce").fillna(0)

        df["data_source"] = "tushare"

        mapper_step_ctx.set_mapped_data_frame(df)
        mapper_step_ctx.ready(len(df))
