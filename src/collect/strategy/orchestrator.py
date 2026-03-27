"""策略调度器"""
from typing import List, Optional
import logging
import time

from .base import ReadPolicy, StrategyContext
from ..context import ExecutionContext
from ..reader.base import BaseReader

logger = logging.getLogger(__name__)


class StrategyOrchestrator:
    """策略调度器
    
    职责：
    1. 管理多个策略的执行顺序
    2. 在 Reader 执行前后调用策略
    3. 处理重试逻辑
    4. 保持 Reader 完全不变
    """
    
    def __init__(self, policies: Optional[List[ReadPolicy]] = None):
        self.policies = policies or []
    
    def execute_with_strategy(
        self, 
        reader: BaseReader, 
        exec_ctx: ExecutionContext,
        plan_id: int,
        source: str
    ) -> None:
        """带策略的 Reader 执行
        
        关键点：
        - Reader.read() 签名完全不变
        - Reader 内部仍然通过 ctx.ready() 传递数据
        - 策略只在外层调度，不侵入 Reader
        """
        strategy_ctx = StrategyContext(
            plan_id=plan_id,
            source=source,
            attempt=0
        )
        
        last_error = None
        
        while True:
            strategy_ctx.attempt += 1
            
            try:
                # 1. 执行所有策略的 before_read
                for policy in self.policies:
                    policy.before_read(strategy_ctx)
                
                # 2. 执行 Reader（完全不变）
                # Reader 内部仍然通过 ctx.ready() 传递数据
                reader.read(exec_ctx)
                
                # 3. 执行所有策略的 after_read（成功）
                for policy in self.policies:
                    policy.after_read(strategy_ctx, success=True)
                
                return
                
            except Exception as e:
                last_error = e
                
                # 执行所有策略的 after_read（失败）
                for policy in self.policies:
                    policy.after_read(strategy_ctx, success=False, error=e)
                
                # 检查是否需要重试
                should_retry = False
                retry_delay = 0.0
                
                for policy in self.policies:
                    if policy.should_retry(strategy_ctx, e):
                        should_retry = True
                        retry_delay = max(retry_delay, policy.get_retry_delay(strategy_ctx))
                
                if should_retry:
                    logger.warning(
                        f"Read failed (attempt {strategy_ctx.attempt}), retrying in {retry_delay:.2f}s: {e}"
                    )
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Read failed after {strategy_ctx.attempt} attempts: {e}")
                    raise
