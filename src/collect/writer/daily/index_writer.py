"""指数数据写入器"""
import pandas as pd
import uuid
import os
from ..base import BaseWriter
from ...database import Database
from ...context import ExecutionContext, WriterStepContext


class IndexWriter(BaseWriter):
    """指数数据写入器"""

    def __init__(self, source: str, writer_subtype: str, config: dict):
        super().__init__(source, writer_subtype, config)
        self._db = Database(config)
        self.table_name = "t_daily_index"
    
    def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
        """写入数据"""
        df = writer_step_ctx.get_mapped_data_frame()
        
        if df.empty:
            writer_step_ctx.ready(0)
            return

        columns = df.columns.tolist()
        table = self.table_name
        
        temp_file = f"/tmp/temp_import_{uuid.uuid4().hex}.csv"
        
        try:
            df.to_csv(temp_file, index=False, header=False)
            
            with self._db.get_cursor() as cursor:
                columns_sql = ", ".join([f'"{col}"' for col in columns])
                copy_sql = f"""
                    COPY {table} ({columns_sql}) 
                    FROM STDIN WITH (FORMAT CSV, DELIMITER ',')
                """
                with open(temp_file, 'r') as f:
                    cursor.copy_expert(copy_sql, f)
                
                # 使用 len(df) 作为插入的行数，而不是查询表的总行数
                # 这样可以避免在表很大时的性能问题
                count = len(df)
            
            writer_step_ctx.ready(count)
            
        except Exception as e:
            writer_step_ctx.fail(str(e))
            raise
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)