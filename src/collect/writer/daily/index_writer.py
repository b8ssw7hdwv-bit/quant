"""指数数据写入器"""
import pandas as pd
import uuid
import os
from ..base import BaseWriter
from ...database import Database
from ...context import ExecutionContext, WriterStepContext


class IndexWriter(BaseWriter):
    """指数数据写入器"""

    def __init__(self, config: dict):
        super().__init__(config)
        self._db = Database(config)
        self.table_name = "t_daily_index"
    
    def _write_internal(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext, prepared_df: pd.DataFrame) -> None:
        """
        实际数据写入逻辑（实现父类抽象方法）
        
        Args:
            exec_ctx: 执行上下文
            writer_step_ctx: Writer 步骤上下文
            prepared_df: 经过数据准备后的数据
        """
        columns = prepared_df.columns.tolist()
        table = self.table_name
        
        temp_file = f"/tmp/temp_import_{uuid.uuid4().hex}.csv"
        
        try:
            prepared_df.to_csv(temp_file, index=False, header=False)
            
            with self._db.get_cursor() as cursor:
                columns_sql = ", ".join([f'"{col}"' for col in columns])
                copy_sql = f"""
                    COPY {table} ({columns_sql}) 
                    FROM STDIN WITH (FORMAT CSV, DELIMITER ',')
                """
                with open(temp_file, 'r') as f:
                    cursor.copy_expert(copy_sql, f)
                
                # 使用 len(prepared_df) 作为插入的行数，而不是查询表的总行数
                # 这样可以避免在表很大时的性能问题
                count = len(prepared_df)
            
            # 标记完成并传递写入的记录数
            writer_step_ctx.ready(count)
            
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)