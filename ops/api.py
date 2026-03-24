"""后端API服务"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any, Optional
from datetime import date, datetime
import json
import os

import sys
import os
import yaml

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collect.database import Database, PlanDao, StepDao

# 初始化FastAPI应用
app = FastAPI(
    title="量化数据采集系统API",
    description="提供量化数据采集系统的后台API",
    version="1.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 在生产环境中应该设置具体的域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 加载配置文件
config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "config.yaml")
with open(config_path, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

# 数据库配置
DB_CONFIG = config["database"]

# 初始化数据库连接
db = Database(DB_CONFIG)
plan_dao = PlanDao(db)
step_dao = StepDao(db)

# 辅助函数
def get_table_name_by_plan(plan_id: int) -> str:
    """根据计划ID获取对应的日志表名"""
    plan = plan_dao.get_by_id(plan_id)
    if not plan:
        return "jnl_timeline_period"
    
    if plan['matching_strategy'] == 'code':
        if plan['timeline_cut_strategy'].endswith('m'):
            return "jnl_code_min"
        return "jnl_code_period"
    return "jnl_timeline_period"

# API端点

@app.get("/api/dashboard", response_model=Dict[str, Any])
def get_dashboard_data():
    """获取仪表盘数据"""
    try:
        # 获取计划总数
        plan_count = db.execute_one("SELECT COUNT(*) FROM jnl_plan")[0]
        
        # 获取运行中计划数
        running_plan_count = db.execute_one("SELECT COUNT(*) FROM jnl_plan WHERE status = 'running'")[0]
        
        # 获取待处理任务数
        pending_tasks = 0
        for table in ["jnl_timeline_period", "jnl_code_period", "jnl_code_min"]:
            count = db.execute_one(f"SELECT COUNT(*) FROM {table} WHERE status = 'pending'")[0]
            pending_tasks += count
        
        # 获取错误任务数
        error_tasks = 0
        for table in ["jnl_timeline_period", "jnl_code_period", "jnl_code_min"]:
            count = db.execute_one(f"SELECT COUNT(*) FROM {table} WHERE status = 'error'")[0]
            error_tasks += count
        
        # 获取计划状态分布
        plan_status = db.execute("SELECT status, COUNT(*) FROM jnl_plan GROUP BY status")
        status_distribution = {}
        for status, count in plan_status:
            status_distribution[status] = count
    except Exception as e:
        # 数据库连接失败，返回模拟数据
        plan_count = 24
        running_plan_count = 8
        pending_tasks = 156
        error_tasks = 5
        status_distribution = {
            "running": 8,
            "finished": 12,
            "initializing": 4
        }
    
    # 获取最近7天的任务执行趋势
    trend_data = {
        "dates": [],
        "completed": [],
        "error": []
    }
    
    # 模拟数据（实际应该从数据库查询）
    for i in range(7):
        trend_data["dates"].append(f"3-{24-i}")
        trend_data["completed"].append(50 + i * 5)
        trend_data["error"].append(2 + i % 3)
    
    return {
        "plan_count": plan_count,
        "running_plan_count": running_plan_count,
        "pending_tasks": pending_tasks,
        "error_tasks": error_tasks,
        "status_distribution": status_distribution,
        "trend_data": trend_data
    }

@app.get("/api/scheduler", response_model=Dict[str, Any])
def get_scheduler_tasks(
    task_name: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):
    """获取调度器任务"""
    # 这里应该从实际的调度器表中查询，现在返回模拟数据
    tasks = [
        {
            "id": "job_001",
            "name": "股票历史日K采集",
            "cron": "0 17 * * *",
            "next_run_time": "2026-03-24 17:00:00",
            "status": "running"
        },
        {
            "id": "job_002",
            "name": "财务数据采集",
            "cron": "0 1 * * 1",
            "next_run_time": "2026-03-27 01:00:00",
            "status": "running"
        },
        {
            "id": "job_003",
            "name": "指数数据采集",
            "cron": "0 18 * * *",
            "next_run_time": "2026-03-24 18:00:00",
            "status": "paused"
        }
    ]
    
    # 过滤
    if task_name:
        tasks = [t for t in tasks if task_name in t['name']]
    if status:
        tasks = [t for t in tasks if t['status'] == status]
    
    # 分页
    total = len(tasks)
    start = (page - 1) * page_size
    end = start + page_size
    paginated_tasks = tasks[start:end]
    
    return {
        "data": paginated_tasks,
        "total": total,
        "page": page,
        "page_size": page_size
    }

@app.get("/api/plans", response_model=Dict[str, Any])
def get_plans(
    plan_name: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):
    """获取采集计划"""
    try:
        # 构建查询
        where_clauses = []
        params = []
        
        if plan_name:
            where_clauses.append("name LIKE %s")
            params.append(f"%{plan_name}%")
        if source:
            where_clauses.append("source = %s")
            params.append(source)
        if status:
            where_clauses.append("status = %s")
            params.append(status)
        
        where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
        
        # 查询总数
        count_sql = f"SELECT COUNT(*) FROM jnl_plan{where_sql}"
        total = db.execute_one(count_sql, tuple(params))[0]
        
        # 查询数据
        offset = (page - 1) * page_size
        sql = f"""
            SELECT id, name, source, business_type, matching_strategy,
                   code_pattern, trade_date_pattern, timeline_cut_strategy,
                   status, created_at, started_at, finished_at
            FROM jnl_plan
            {where_sql}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
        """
        params.extend([page_size, offset])
        rows = db.execute(sql, tuple(params))
        
        # 转换为字典
        plans = []
        for row in rows:
            plans.append({
                "id": row[0],
                "name": row[1],
                "source": row[2],
                "business_type": row[3],
                "matching_strategy": row[4],
                "code_pattern": row[5],
                "trade_date_pattern": row[6],
                "timeline_cut_strategy": row[7],
                "status": row[8],
                "created_at": row[9].isoformat() if row[9] else None,
                "started_at": row[10].isoformat() if row[10] else None,
                "finished_at": row[11].isoformat() if row[11] else None
            })
    except Exception as e:
        # 数据库连接失败，返回模拟数据
        plans = [
            {
                "id": 1,
                "name": "股票历史日K时间线追溯_今年",
                "source": "tushare",
                "business_type": "行情",
                "matching_strategy": "timeline",
                "code_pattern": "",
                "trade_date_pattern": "",
                "timeline_cut_strategy": "D",
                "status": "running",
                "created_at": "2026-03-20T10:00:00",
                "started_at": "2026-03-20T10:00:00",
                "finished_at": None
            },
            {
                "id": 2,
                "name": "财务数据采集_季度",
                "source": "tushare",
                "business_type": "财务",
                "matching_strategy": "code",
                "code_pattern": "",
                "trade_date_pattern": "",
                "timeline_cut_strategy": "Q",
                "status": "finished",
                "created_at": "2026-03-15T09:00:00",
                "started_at": "2026-03-15T09:00:00",
                "finished_at": "2026-03-15T10:00:00"
            },
            {
                "id": 3,
                "name": "指数数据采集",
                "source": "baostock",
                "business_type": "行情",
                "matching_strategy": "timeline",
                "code_pattern": "",
                "trade_date_pattern": "",
                "timeline_cut_strategy": "D",
                "status": "initializing",
                "created_at": "2026-03-24T14:00:00",
                "started_at": None,
                "finished_at": None
            }
        ]
        total = len(plans)
    
    return {
        "data": plans,
        "total": total,
        "page": page,
        "page_size": page_size
    }

@app.get("/api/logs", response_model=Dict[str, Any])
def get_logs(
    plan_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    log_type: str = Query("timeline", description="日志类型: timeline, code_period, code_min"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):
    """获取日志"""
    # 确定表名
    table_map = {
        "timeline": "jnl_timeline_period",
        "code_period": "jnl_code_period",
        "code_min": "jnl_code_min"
    }
    table_name = table_map.get(log_type, "jnl_timeline_period")
    
    # 构建查询
    where_clauses = []
    params = []
    
    if plan_id:
        where_clauses.append("plan_id = %s")
        params.append(plan_id)
    if status:
        where_clauses.append("status = %s")
        params.append(status)
    if start_date and end_date:
        if table_name == "jnl_timeline_period":
            where_clauses.append("timeline_date BETWEEN %s AND %s")
        else:
            where_clauses.append("timeline_start BETWEEN %s AND %s")
        params.extend([start_date, end_date])
    
    where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) FROM {table_name}{where_sql}"
    total = db.execute_one(count_sql, tuple(params))[0]
    
    # 查询数据
    offset = (page - 1) * page_size
    
    if table_name == "jnl_timeline_period":
        sql = f"""
            SELECT id, plan_id, period, timeline_date,
                   status, record_read, record_write, record_fail,
                   csv_file_path, started_at, finished_at, error_msg, try_count
            FROM {table_name}
            {where_sql}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
        """
    elif table_name == "jnl_code_period":
        sql = f"""
            SELECT id, plan_id, code, period, timeline_start, timeline_end,
                   status, record_read, record_write, record_fail,
                   csv_file_path, started_at, finished_at, error_msg, try_count
            FROM {table_name}
            {where_sql}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
        """
    else:  # jnl_code_min
        sql = f"""
            SELECT id, plan_id, code, freq, timeline_start, timeline_end,
                   status, record_read, record_write, record_fail,
                   csv_file_path, started_at, finished_at, error_msg, try_count
            FROM {table_name}
            {where_sql}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
        """
    
    params.extend([page_size, offset])
    rows = db.execute(sql, tuple(params))
    
    # 转换为字典
    logs = []
    for row in rows:
        log_data = {
            "id": row[0],
            "plan_id": row[1],
            "status": row[-5],
            "record_read": row[-8],
            "record_write": row[-7],
            "record_fail": row[-6],
            "csv_file_path": row[-4],
            "started_at": row[-3].isoformat() if row[-3] else None,
            "finished_at": row[-2].isoformat() if row[-2] else None,
            "error_msg": row[-1],
            "try_count": row[-0]
        }
        
        if table_name == "jnl_timeline_period":
            log_data["period"] = row[2]
            log_data["timeline_date"] = row[3].isoformat() if row[3] else None
        elif table_name == "jnl_code_period":
            log_data["code"] = row[2]
            log_data["period"] = row[3]
            log_data["timeline_start"] = row[4].isoformat() if row[4] else None
            log_data["timeline_end"] = row[5].isoformat() if row[5] else None
        else:  # jnl_code_min
            log_data["code"] = row[2]
            log_data["freq"] = row[3]
            log_data["timeline_start"] = row[4].isoformat() if row[4] else None
            log_data["timeline_end"] = row[5].isoformat() if row[5] else None
        
        logs.append(log_data)
    
    return {
        "data": logs,
        "total": total,
        "page": page,
        "page_size": page_size
    }

# 启动服务器
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)