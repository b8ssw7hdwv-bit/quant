"""Baostock Reader实现"""
import baostock as bs
import pandas as pd

from ..base import BaseReader
from ...context import ExecutionContext


class BaostockReader(BaseReader):
    """Baostock数据读取器"""

    _logged_in = False

    def __init__(self, source: str, reader_type: str, config: dict):
        super().__init__(source, reader_type, config)
        if not self.mock_mode and not BaostockReader._logged_in:
            login_result = bs.login()
            error_code = getattr(login_result, "error_code", "0")
            if isinstance(error_code, str) and error_code not in {"0", ""}:
                raise RuntimeError(f"Baostock login failed: {login_result.error_msg}")
            BaostockReader._logged_in = True

    def read(self, exec_ctx: ExecutionContext) -> None:
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return

        step_info = reader_step_ctx.get_step_info()
        params = self._build_params(step_info)

        try:
            if self.mock_mode:
                df = self._read_from_mock(params, exec_ctx.get_plan(), date_key="date")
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
            params["date"] = step_info.timeline_date.strftime("%Y-%m-%d")
        if step_info.timeline_start:
            params["start_date"] = step_info.timeline_start.strftime("%Y-%m-%d")
        if step_info.timeline_end:
            params["end_date"] = step_info.timeline_end.strftime("%Y-%m-%d")
        return params

    def _read_remote(self, params: dict) -> pd.DataFrame:
        if self.reader_type == "daily_stock":
            return self.read_daily_stock(params)
        if self.reader_type == "daily_index":
            return self.read_daily_index(params)
        return pd.DataFrame()

    def read_daily_stock(self, params: dict) -> pd.DataFrame:
        rs = bs.query_history_k_data_plus(
            code=params.get("code"),
            fields="date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST",
            start_date=params.get("start_date"),
            end_date=params.get("end_date"),
            frequency="d",
            adjustflag="3",
        )
        return self._rows_to_dataframe(rs)

    def read_daily_index(self, params: dict) -> pd.DataFrame:
        rs = bs.query_history_k_data_plus(
            code=params.get("code", "sh.000001"),
            fields="date,code,open,high,low,close,preclose,volume,amount,pctChg",
            start_date=params.get("start_date"),
            end_date=params.get("end_date"),
            frequency="d",
            adjustflag="3",
        )
        return self._rows_to_dataframe(rs)

    @staticmethod
    def _rows_to_dataframe(rs) -> pd.DataFrame:
        if getattr(rs, "error_code", "0") not in {"0", 0}:
            raise RuntimeError(getattr(rs, "error_msg", "Baostock query failed"))
        rows = []
        while rs.next():
            rows.append(rs.get_row_data())
        return pd.DataFrame(rows, columns=rs.fields) if rows else pd.DataFrame()
