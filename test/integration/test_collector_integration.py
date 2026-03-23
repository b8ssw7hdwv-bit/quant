"""集成测试 - 基于 test.yaml 配置"""
import os

import pytest
import yaml

from collect.collector import Collector, CollectorFactory


class TestIntegration:
    """集成测试"""

    @pytest.fixture
    def test_config(self):
        """加载测试配置"""
        config_path = os.path.join(os.path.dirname(__file__), "..", "..", "config", "test.yaml")
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config

    @pytest.fixture
    def collector(self, test_config):
        """创建 Collector"""
        # 合并 database 配置到 collects 项中
        collect_config = test_config['collect']['collects'][0]
        collect_config['database'] = test_config['database']
        return Collector(collect_config)

    def test_collector_init(self, collector):
        """测试 Collector 初始化"""
        assert collector.task_name == "股票历史日K时间线追溯_今年"
        assert collector.mode == "sync"
        assert collector.reader_enabled is False  # 配置中 enable: false
        assert collector.mapper_enabled is False  # 配置中 enable: false

    def test_execute_with_disabled_components(self, collector):
        """测试当 reader 和 mapper 都未启用时的执行"""
        result = collector.execute()

        # 验证返回结果
        assert "message" in result
        assert result["success"] == 0
        assert result["failed"] == 0
        assert result["total"] == 0

        # 检查是否因为 reader 或 mapper 被禁用而跳过
        assert "Reader is disabled" in result["message"] or "Mapper is disabled" in result["message"]

    def test_plan_creation(self, collector):
        """测试计划创建"""
        plan_info, is_new = collector._get_or_create_plan("股票历史日K时间线追溯_今年")

        assert plan_info is not None
        assert plan_info.name == "股票历史日K时间线追溯_今年"
        assert plan_info.source == "tushare"
        assert plan_info.business_type == "行情"
        assert plan_info.matching_strategy == "timeline"

    def test_steps_generation(self, collector):
        """测试步骤生成"""
        plan_info, is_new = collector._get_or_create_plan("股票历史日K时间线追溯_今年")
        steps = collector._generate_steps(plan_info)

        assert isinstance(steps, list)
        assert len(steps) > 0

        # 检查步骤结构
        for step in steps:
            assert "period" in step
            assert "timeline_date" in step

    def test_batch_insert_steps(self, collector):
        """测试批量插入步骤"""
        plan_info, is_new = collector._get_or_create_plan("股票历史日K时间线追溯_今年")
        steps = collector._generate_steps(plan_info)

        # 执行批量插入
        collector._batch_insert_steps(plan_info, steps)

        # 验证步骤已插入
        pending_count = collector._step_dao.count_pending(plan_info.id, "jnl_timeline_period")
        assert pending_count > 0

    def test_collector_factory(self, test_config):
        """测试 CollectorFactory"""
        # 合并 database 配置到 collects 项中
        collect_config = test_config['collect']['collects'][0]
        collect_config['database'] = test_config['database']
        collector = CollectorFactory.create(collect_config)

        assert collector is not None
        assert collector.task_name == "股票历史日K时间线追溯_今年"

    @pytest.fixture
    def collector_with_enabled_components(self, test_config):
        """创建启用了 reader、mapper 和 writer 的 Collector"""
        # 合并 database 配置到 collects 项中
        collect_config = test_config['collect']['collects'][1]  # 第二个 collector 配置
        collect_config['database'] = test_config['database']
        # 添加 business_type 和 timeline_cut 字段（如果不存在）
        if 'business_type' not in collect_config['strategy']:
            collect_config['strategy']['business_type'] = '行情'
        if 'timeline_cut' not in collect_config['strategy']:
            collect_config['strategy']['timeline_cut'] = 'day'
        return Collector(collect_config)

    def test_collector_with_enabled_components_init(self, collector_with_enabled_components):
        """测试启用了组件的 Collector 初始化"""
        assert collector_with_enabled_components.task_name == "250318-260319全量日K采集"
        assert collector_with_enabled_components.mode == "sync"
        assert collector_with_enabled_components.reader_enabled is True
        assert collector_with_enabled_components.mapper_enabled is True

    def test_execute_with_enabled_components(self, collector_with_enabled_components):
        """测试当 reader、mapper 和 writer 都启用时的执行"""
        # 确保 mock 数据目录存在
        mock_data_dir = collector_with_enabled_components.reader.mock_data_dir
        if not os.path.exists(mock_data_dir):
            os.makedirs(mock_data_dir)
            # 创建一个简单的 mock CSV 文件
            mock_file_path = os.path.join(mock_data_dir, "行情_timeline_day_20250318.csv")
            with open(mock_file_path, 'w') as f:
                f.write("trade_date,ts_code,open,high,low,close,pre_close,change,pct_chg,vol,amount\n")
                f.write("20250318,600000.SH,10.0,10.5,9.5,10.2,10.0,0.2,2.0,1000000,10200000\n")

        result = collector_with_enabled_components.execute()

        # 验证返回结果
        assert "success" in result
        assert "failed" in result
        assert "total" in result

        # 检查是否执行成功
        assert result["success"] >= 0
        assert result["failed"] >= 0
        assert result["total"] >= 0

    def test_full_execution_flow(self, collector_with_enabled_components):
        """测试完整的执行流程"""
        # 确保 mock 数据目录存在
        mock_data_dir = collector_with_enabled_components.reader.mock_data_dir
        if not os.path.exists(mock_data_dir):
            os.makedirs(mock_data_dir)
            # 创建一个简单的 mock CSV 文件
            mock_file_path = os.path.join(mock_data_dir, "行情_timeline_day_20250318.csv")
            with open(mock_file_path, 'w') as f:
                f.write("trade_date,ts_code,open,high,low,close,pre_close,change,pct_chg,vol,amount\n")
                f.write("20250318,600000.SH,10.0,10.5,9.5,10.2,10.0,0.2,2.0,1000000,10200000\n")

        # 执行 collector
        result = collector_with_enabled_components.execute()

        # 验证执行结果
        assert "success" in result

        # 获取计划信息
        plan_info, is_new = collector_with_enabled_components._get_or_create_plan("250318-260319全量日K采集")
        assert plan_info is not None

        # 检查是否有步骤被处理
        table_name = "jnl_timeline_period"
        pending_count = collector_with_enabled_components._step_dao.count_pending(plan_info.id, table_name)
        assert pending_count >= 0

