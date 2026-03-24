"""Baostock日线Mapper"""
import pandas as pd

from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class BaostockDailyMapper(BaseMapper):
    """Baostock日线数据映射器"""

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
            },
            default_values={"data_source": "baostock"},
        )

        is_index_data = self._is_index_dataframe(df)
        code_column = "index_code" if is_index_data else "code"
        mapped = mapped.rename(columns={"code": code_column})
        mapped["trade_date"] = pd.to_datetime(mapped["trade_date"], errors="coerce").dt.date

        if code_column in mapped.columns:
            mapped[code_column] = mapped[code_column].apply(self._convert_code)
            if not is_index_data:
                mapped["stock_code"] = mapped[code_column]

        if "close_price" in mapped.columns and "pre_close_price" in mapped.columns:
            mapped["change_price"] = pd.to_numeric(mapped["close_price"], errors="coerce") - pd.to_numeric(
                mapped["pre_close_price"], errors="coerce"
            )

        if "adj_type" in mapped.columns:
            mapped["adj_type"] = mapped["adj_type"].map({"1": "1", "2": "2", "3": "3"}).fillna("3")

        if "is_suspended" in mapped.columns:
            mapped["is_suspended"] = mapped["is_suspended"].astype(str).map({"0": False, "1": True}).fillna(True)

        if "is_st" in mapped.columns:
            mapped["is_st"] = mapped["is_st"].astype(str).map({"0": False, "1": True}).fillna(False)

        mapper_step_ctx.set_mapped_data_frame(mapped)
        self.finalize_mapping(exec_ctx, mapper_step_ctx, mapped)

    @staticmethod
    def _is_index_dataframe(df: pd.DataFrame) -> bool:
        if df.empty or "code" not in df.columns:
            return False
        first_code = df["code"].iloc[0]
        return isinstance(first_code, str) and first_code.startswith(("sh.", "sz.")) and "peTTM" not in df.columns

    @staticmethod
    def _convert_code(code: str) -> str:
        if pd.isna(code) or not isinstance(code, str):
            return code
        parts = code.split(".")
        if len(parts) == 2:
            return f"{parts[1]}.{parts[0].upper()}"
        return code
