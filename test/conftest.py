"""测试配置文件"""
import sys
import os
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

import pytest


@pytest.fixture
def mock_db_config():
    """模拟数据库配置"""
    return {
        "host": "localhost",
        "port": 5432,
        "database": "test_quant",
        "user": "test_user",
        "password": "test_pass"
    }


@pytest.fixture
def mock_plan_info():
    """模拟计划信息"""
    from collect.context import PlanInfo
    return PlanInfo(
        id=1,
        name="test_plan",
        source="baostock",
        business_type="行情",
        matching_strategy="timeline",
        code_pattern="*",
        trade_date_pattern="today",
        timeline_cut_strategy="day",
        status="running"
    )


@pytest.fixture
def mock_step_info():
    """模拟步骤信息"""
    from collect.context import StepInfo
    from datetime import date
    return StepInfo(
        id=1,
        plan_id=1,
        code="600000.SH",
        period="D",
        freq=None,
        timeline_date=date.today(),
        timeline_start=date.today(),
        timeline_end=date.today(),
        status="pending"
    )


@pytest.fixture
def sample_dataframe():
    """模拟 DataFrame"""
    import pandas as pd
    return pd.DataFrame({
        "date": ["2024-01-01", "2024-01-02"],
        "code": ["sh.600000", "sh.600000"],
        "open": [10.0, 10.5],
        "high": [10.5, 11.0],
        "low": [9.5, 10.0],
        "close": [10.2, 10.8]
    })
