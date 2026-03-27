"""
v2框架使用示例

展示如何使用完整的通用采集框架
"""

import logging
import sys
from typing import Dict, Any

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)

logger = logging.getLogger(__name__)


def example_financial_data_collection():
    """示例1：金融数据采集"""
    logger.info("=" * 60)
    logger.info("示例1：金融数据采集")
    logger.info("=" * 60)
    
    from . import (
        Job, Task, MemoryStateStorage, JobExecutor,
        get_monitor, AlertLevel
    )
    
    # 创建存储
    storage = MemoryStateStorage()
    
    # 创建作业
    job = Job(
        name="每日行情数据采集",
        description="采集A股、港股、美股的每日行情数据",
        execution_strategy="parallel",
        max_concurrent_tasks=3
    )
    
    # 创建A股行情采集任务
    task_a = Task(
        name="A股行情采集",
        config={
            "collector_type": "financial",
            "source_type": "api",
            "api_url": "https://api.example.com/a-stock/market",
            "destination_type": "database",
            "table_name": "a_stock_market"
        },
        priority=10
    )
    job.add_task(task_a)
    
    # 创建港股行情采集任务
    task_hk = Task(
        name="港股行情采集",
        config={
            "collector_type": "financial",
            "source_type": "csv",
            "file_path": "/data/hk_stock.csv",
            "destination_type": "database",
            "table_name": "hk_stock_market"
        },
        priority=5
    )
    job.add_task(task_hk)
    
    # 创建美股行情采集任务（依赖于A股和港股完成）
    task_us = Task(
        name="美股行情采集",
        config={
            "collector_type": "financial",
            "source_type": "api",
            "api_url": "https://api.example.com/us-stock/market",
            "destination_type": "database",
            "table_name": "us_stock_market"
        },
        dependencies=[task_a.task_id, task_hk.task_id],
        priority=1
    )
    job.add_task(task_us)
    
    # 保存作业
    storage.save_job(job)
    logger.info(f"作业已创建并保存: {job.job_id}")
    
    # 创建执行器
    executor = JobExecutor(storage=storage, max_concurrent_tasks=3)
    
    # 执行作业
    logger.info("开始执行作业...")
    job = executor.execute(job)
    
    # 查看结果
    logger.info(f"\n作业执行完成: {job.name}")
    logger.info(f"状态: {job.status}")
    logger.info(f"进度: {job.get_progress() * 100:.1f}%")
    logger.info(f"任务数: {len(job.tasks)}")
    
    for task in job.tasks:
        logger.info(f"  - 任务: {task.name}, 状态: {task.status}, 进度: {task.get_progress() * 100:.1f}%")
        for step in task.steps:
            logger.info(f"    - 步骤: {step.name}, 状态: {step.status}, 写入记录: {step.records_written}")
    
    # 查看监控摘要
    monitor = get_monitor()
    summary = monitor.get_summary()
    logger.info(f"\n监控摘要: {summary}")
    
    # 查看告警
    alerts = monitor.get_alerts(job_id=job.job_id)
    logger.info(f"\n告警记录 ({len(alerts)} 条):")
    for alert in alerts[:5]:
        logger.info(f"  [{alert.level.value}] {alert.message}")
    
    return job


def example_webpage_crawling():
    """示例2：网页采集"""
    logger.info("\n" + "=" * 60)
    logger.info("示例2：网页采集")
    logger.info("=" * 60)
    
    from . import (
        Job, Task, MemoryStateStorage, JobExecutor
    )
    
    storage = MemoryStateStorage()
    
    job = Job(
        name="新闻网站采集",
        description="采集多个新闻网站的首页内容",
        execution_strategy="sequential"
    )
    
    task = Task(
        name="科技新闻采集",
        config={
            "collector_type": "webpage",
            "urls": [
                "https://tech.example.com/news",
                "https://ai.example.com/research"
            ],
            "selectors": {
                "title": "h1.title",
                "content": "div.content",
                "date": "span.date"
            }
        }
    )
    job.add_task(task)
    
    executor = JobExecutor(storage=storage)
    job = executor.execute(job)
    
    logger.info(f"网页采集完成: {job.status}")
    return job


def example_news_collection():
    """示例3：新闻资讯采集"""
    logger.info("\n" + "=" * 60)
    logger.info("示例3：新闻资讯采集")
    logger.info("=" * 60)
    
    from . import (
        Job, Task, MemoryStateStorage, JobExecutor
    )
    
    storage = MemoryStateStorage()
    
    job = Job(
        name="财经新闻采集",
        description="采集各大财经媒体的新闻资讯",
        execution_strategy="parallel"
    )
    
    task = Task(
        name="财新网新闻采集",
        config={
            "collector_type": "news",
            "source": "caixin",
            "batch_size": 20,
            "output": "database"
        }
    )
    job.add_task(task)
    
    executor = JobExecutor(storage=storage)
    job = executor.execute(job)
    
    logger.info(f"新闻采集完成: {job.status}")
    return job


def example_checkpoint_recovery():
    """示例4：断点续传"""
    logger.info("\n" + "=" * 60)
    logger.info("示例4：断点续传")
    logger.info("=" * 60)
    
    from . import (
        Job, Task, MemoryStateStorage, JobExecutor,
        get_default_storage
    )
    
    storage = MemoryStateStorage()
    
    # 创建一个有多个步骤的作业
    job = Job(
        name="断点续传测试",
        description="测试断点续传功能",
        execution_strategy="sequential"
    )
    
    task = Task(
        name="金融数据采集任务",
        config={
            "collector_type": "financial",
            "source_type": "api",
            "api_url": "https://api.example.com/market"
        }
    )
    job.add_task(task)
    
    # 保存初始状态
    storage.save_job(job)
    logger.info(f"初始作业已保存: {job.job_id}")
    
    # 假设执行了一半失败了，现在从存储中恢复
    logger.info("\n模拟从断点恢复...")
    recovered_job = storage.get_job(job.job_id)
    
    if recovered_job:
        logger.info(f"已恢复作业: {recovered_job.name}")
        
        # 继续执行
        executor = JobExecutor(storage=storage)
        recovered_job = executor.execute(recovered_job)
        
        logger.info(f"恢复后执行完成: {recovered_job.status}")
    
    return recovered_job


def example_monitoring_and_alerts():
    """示例5：监控和告警"""
    logger.info("\n" + "=" * 60)
    logger.info("示例5：监控和告警")
    logger.info("=" * 60)
    
    from . import (
        Job, Task, MemoryStateStorage, JobExecutor,
        get_monitor, CallbackAlertHandler, Alert
    )
    
    storage = MemoryStateStorage()
    monitor = get_monitor()
    
    # 注册自定义告警处理器
    alerts_received = []
    
    def custom_alert_handler(alert: Alert):
        alerts_received.append(alert)
        logger.info(f"[自定义告警处理器] 收到告警: {alert.level} - {alert.message}")
    
    monitor.register_alert_handler(CallbackAlertHandler(custom_alert_handler))
    
    # 创建并执行作业
    job = Job(
        name="监控测试作业",
        description="测试监控和告警功能"
    )
    
    task = Task(
        name="测试任务",
        config={
            "collector_type": "financial",
            "source_type": "api"
        }
    )
    job.add_task(task)
    
    executor = JobExecutor(storage=storage)
    job = executor.execute(job)
    
    # 查看监控数据
    logger.info(f"\n监控摘要: {monitor.get_summary()}")
    
    job_state = monitor.get_job_state(job.job_id)
    if job_state:
        logger.info(f"作业状态: {job_state}")
    
    logger.info(f"自定义处理器收到的告警数: {len(alerts_received)}")
    
    return job


def main():
    """运行所有示例"""
    logger.info("开始运行v2框架示例\n")
    
    try:
        example_financial_data_collection()
        example_webpage_crawling()
        example_news_collection()
        example_checkpoint_recovery()
        example_monitoring_and_alerts()
        
        logger.info("\n" + "=" * 60)
        logger.info("所有示例运行完成！")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"示例运行出错: {e}", exc_info=True)


if __name__ == "__main__":
    main()
