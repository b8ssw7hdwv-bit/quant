"""Tushare Reader实现"""
import pandas as pd
import tushare as ts

from ..base import BaseReader
from ...context import ExecutionContext


class TushareReader(BaseReader):
    """Tushare数据读取器"""

    _initialized = False

    def __init__(self, source: str, reader_type: str, config: dict):
        super().__init__(source, reader_type, config)
        if not self.mock_mode and not TushareReader._initialized:
            token = config.get("token") or config.get("config", {}).get("token")
            if token:
                ts.set_token(token)
            TushareReader._initialized = True

    def read(self, exec_ctx: ExecutionContext) -> None:
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return

        step_info = reader_step_ctx.get_step_info()
        params = self._build_params(step_info)

        try:
            if self.mock_mode:
                df = self._read_from_mock(params, exec_ctx.get_plan(), date_key="trade_date")
            else:
                df = self._call_with_retry(lambda: self._read_remote(params))
            self._finalize_read(exec_ctx, reader_step_ctx, df)
        except Exception as exc:
            reader_step_ctx.fail(str(exc))
            raise

    def _build_params(self, step_info) -> dict:
        params = {}
        if step_info.code:
            params["code"] = step_info.code
        if step_info.period:
            params["period"] = step_info.period
        if step_info.freq:
            params["freq"] = step_info.freq
        if step_info.timeline_date:
            params["trade_date"] = step_info.timeline_date.strftime("%Y%m%d")
        if step_info.timeline_start:
            params["start_date"] = step_info.timeline_start.strftime("%Y%m%d")
        if step_info.timeline_end:
            params["end_date"] = step_info.timeline_end.strftime("%Y%m%d")
        return params

    def _read_remote(self, params: dict) -> pd.DataFrame:
        if self.reader_type == "daily_stock":
            return self.read_daily_stock(params)
        if self.reader_type == "daily_index":
            return self.read_daily_index(params)
        return pd.DataFrame()

    def read_daily_stock(self, params: dict) -> pd.DataFrame:
        pro = ts.pro_api()
        trade_date = params.get("trade_date")
        ts_code = params.get("code")
        start_date = params.get("start_date")
        end_date = params.get("end_date")

        if trade_date:
            return pro.daily(trade_date=trade_date)
        if ts_code:
            return pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        return pd.DataFrame()

    def read_daily_index(self, params: dict) -> pd.DataFrame:
        pro = ts.pro_api()
        ts_code = params.get("code", "000001.SH")
        return pro.index_daily(ts_code=ts_code, start_date=params.get("start_date"), end_date=params.get("end_date"))
