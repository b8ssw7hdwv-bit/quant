"""Tushare日线Mapper"""
import pandas as pd

from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class TushareDailyMapper(BaseMapper):
    """Tushare日线数据映射器"""

    def map(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext) -> None:
        df = mapper_step_ctx.get_data_frame()
        if df.empty:
            mapper_step_ctx.set_mapped_data_frame(df)
            mapper_step_ctx.ready(0)
            return

        mapped = self.apply_common_transformers(
            df,
            field_mapping={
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
            },
            type_converters={
                "volume_qty": "int64",
                "turnover_amt": "float64",
                "change_price": "float64",
                "change_pct": "float64",
                "turnover_rate": "float64",
            },
            default_values={"data_source": "tushare", "adj_type": "3"},
        )
        mapped["trade_date"] = pd.to_datetime(mapped["trade_date"], format="%Y%m%d", errors="coerce").dt.date
        mapper_step_ctx.set_mapped_data_frame(mapped)
        self.finalize_mapping(exec_ctx, mapper_step_ctx, mapped)
