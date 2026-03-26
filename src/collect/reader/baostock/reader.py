"""
Baostock Reader 实现

基于模板方法模式，只实现 _read_internal 核心逻辑
"""
import baostock as bs
import pandas as pd
import logging
from typing import Dict, Any

from ..base import BaseReader
from ...context import ExecutionContext
from ...exceptions import DataSourceError

logger = logging.getLogger(__name__)


class BaostockReader(BaseReader):
    """
    Baostock 数据读取器
    
    使用模板方法模式：
    - read() 方法由父类实现（包含重试/流控/Mock）
    - 子类只需实现 _read_internal() 核心逻辑
    """
    
    _logged_in = False

    def __init__(self, config: dict):
        super().__init__(config)
        
        # Baostock 登录（只在非 Mock 模式下）
        if not self.mock_mode and not BaostockReader._logged_in:
            try:
                login_result = bs.login()
                error_code = getattr(login_result, "error_code", "0")
                if isinstance(error_code, str) and error_code not in {"0", ""}:
                    raise DataSourceError(f"Baostock login failed: {login_result.error_msg}")
                BaostockReader._logged_in = True
                logger.info("Baostock login successful")
            except Exception as e:
                logger.error(f"Baostock login failed: {e}")
                raise

    def _read_internal(self, exec_ctx: ExecutionContext) -> None:
        """
        实际数据读取逻辑（实现父类抽象方法）
        
        只负责调用 Baostock API，不包含：
        - 重试逻辑（父类 _read_with_retry 处理）
        - 流控（父类 read 方法处理）
        - Mock 模式（父类 read 方法处理）
        
        子类必须在方法开始时调用 exec_ctx.begin_step() 获取上下文
        并在方法结束前调用 reader_step_ctx.ready() 来标记完成
        
        Args:
            exec_ctx: 执行上下文
        """
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            logger.debug("No pending steps available")
            return
        
        step_info = reader_step_ctx.get_step_info()
        
        # 构建请求参数
        params = {
            "code": step_info.code,
            "start_date": step_info.timeline_start.strftime("%Y-%m-%d") if step_info.timeline_start else None,
            "end_date": step_info.timeline_end.strftime("%Y-%m-%d") if step_info.timeline_end else None
        }
        
        # 执行读取
        if self.reader_type == "daily_stock":
            df = self._read_daily_stock(params)
        elif self.reader_type == "daily_index":
            df = self._read_daily_index(params)
        else:
            logger.warning(f"Unknown reader type: {self.reader_type}")
            df = pd.DataFrame()
        
        # 标记完成
        reader_step_ctx.ready(df)

    def _read_daily_stock(self, params: Dict[str, Any]) -> pd.DataFrame:
        """
        读取股票日线行情
        
        Args:
            params: 请求参数
            
        Returns:
            pd.DataFrame
        """
        rs = bs.query_history_k_data_plus(
            code=params.get("code"),
            fields="date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST",
            start_date=params.get("start_date"),
            end_date=params.get("end_date"),
            frequency="d",
            adjustflag="3",
        )
        return self._rows_to_dataframe(rs)

    def _read_daily_index(self, params: Dict[str, Any]) -> pd.DataFrame:
        """
        读取指数日线行情
        
        Args:
            params: 请求参数
            
        Returns:
            pd.DataFrame
        """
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
        """
        将 Baostock 结果转换为 DataFrame
        
        Args:
            rs: Baostock 查询结果
            
        Returns:
            pd.DataFrame
        """
        if getattr(rs, "error_code", "0") not in {"0", 0}:
            raise DataSourceError(
                f"Baostock query failed: {getattr(rs, 'error_msg', 'Unknown error')}",
                details={"error_code": getattr(rs, "error_code", "unknown")}
            )
        
        rows = []
        while rs.next():
            rows.append(rs.get_row_data())
        
        return pd.DataFrame(rows, columns=rs.fields) if rows else pd.DataFrame()

    def _read_from_mock(self, reader_step_ctx) -> pd.DataFrame:
        """从 Mock 目录读取文件（覆盖父类方法）"""
        return super()._read_from_mock(reader_step_ctx)

    @classmethod
    def logout(cls):
        """登出 Baostock"""
        if cls._logged_in:
            bs.logout()
            cls._logged_in = False
            logger.info("Baostock logout successful")
