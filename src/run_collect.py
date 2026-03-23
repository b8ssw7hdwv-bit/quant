"""采集任务示例"""
from datetime import datetime, timedelta
import logging
from src.collect.collector import Collector
from src.schedule.state import TaskStateManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def collect_ts_stock_daily(state_manager: TaskStateManager, config: dict):
    """采集Tushare股票日线数据"""
    task_name = "ts_stock_daily"
    
    context = state_manager.get_context(task_name)
    last_date = context.get("last_date")
    
    if last_date:
        trade_date = (datetime.strptime(last_date, "%Y%m%d") + timedelta(days=1)).strftime("%Y%m%d")
    else:
        trade_date = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    
    collector_config = {
        "name": task_name,
        "source": "tushare",
        "reader": {"type": "tushare"},
        "mapper": {"type": "daily", "source": "tushare"},
        "writer": {"type": "pg", "table_name": "t_daily_bar"}
    }
    
    collector = Collector(collector_config)
    result = collector.execute_sync(
        params={"api": "daily", "trade_date": trade_date},
        date_str=trade_date
    )
    
    if result.error:
        state_manager.update_status(task_name, "failed", error=result.error)
    else:
        record_count = result.writer_context.imported_record_count if result.writer_context else 0
        state_manager.update_status(
            task_name, "success", 
            record_count=record_count,
            context={"last_date": trade_date}
        )


def collect_bs_index_daily(state_manager: TaskStateManager, config: dict):
    """采集Baostock指数日线数据"""
    task_name = "bs_index_daily"
    
    collector_config = {
        "name": task_name,
        "source": "baostock",
        "reader": {"type": "baostock"},
        "mapper": {"type": "daily", "source": "baostock"},
        "writer": {"type": "pg", "table_name": "t_daily_index"}
    }
    
    import pandas as pd
    index_df = pd.read_csv("data/output/all_index.csv")
    matched_indexes = index_df[index_df['match_flag'].isin([1, 2])]
    
    total_count = 0
    for _, row in matched_indexes.iterrows():
        ts_code = row['ts_code']
        code = f"sh.{ts_code.split('.')[0]}"
        
        collector = Collector(collector_config)
        result = collector.execute_sync(
            params={
                "api": "query_history_k_data_plus",
                "code": code,
                "start_date": "2015-01-01",
                "end_date": datetime.now().strftime("%Y-%m-%d")
            },
            date_str=datetime.now().strftime("%Y%m%d")
        )
        
        if not result.error:
            total_count += result.writer_context.imported_record_count if result.writer_context else 0
    
    state_manager.update_status(task_name, "success", record_count=total_count)


if __name__ == "__main__":
    db_config = {
        "host": "localhost",
        "port": 5432,
        "database": "quant",
        "user": "postgres",
        "password": ""
    }
    
    state_manager = TaskStateManager(db_config)
    
    logger.info("Starting collection tasks...")
    collect_ts_stock_daily(state_manager, {})
    collect_bs_index_daily(state_manager, {})
    logger.info("Collection tasks completed")
