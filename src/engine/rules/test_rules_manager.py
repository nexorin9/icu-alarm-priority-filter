"""
RulesManager 单元测试
"""

import os
import json
import tempfile
import time
import threading
import pytest
from pathlib import Path

from rules_manager import RulesManager, create_default_rules


class TestRulesManager:
    """RulesManager 测试套件"""

    @pytest.fixture
    def temp_config_file(self):
        """创建临时配置文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            default_rules = create_default_rules()
            json.dump(default_rules, f)
            temp_path = f.name

        yield temp_path

        # 清理
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    @pytest.fixture
    def rules_manager(self, temp_config_file):
        """创建 RulesManager 实例"""
        return RulesManager(temp_config_file)

    def test_load_rules_from_file(self, temp_config_file):
        """测试从文件加载规则"""
        manager = RulesManager(temp_config_file)
        rules = manager.get_current_rules()

        assert "priority_weights" in rules
        assert rules["priority_weights"]["level"] == 0.4

    def test_update_rule(self, rules_manager):
        """测试动态更新单条规则"""
        initial_rules = rules_manager.get_current_rules()
        original_level = initial_rules["priority_weights"]["level"]

        # 更新 level 权重
        rules_manager.update_rule("priority_weights", {"level": 0.5})
        updated_rules = rules_manager.get_current_rules()

        assert updated_rules["priority_weights"]["level"] == 0.5
        assert updated_rules["priority_weights"]["duration"] == initial_rules["priority_weights"]["duration"]  # duration 保持原值

    def test_get_rule(self, rules_manager):
        """测试获取指定规则"""
        rule = rules_manager.get_rule("priority_weights")

        assert rule is not None
        assert "level" in rule

    def test_get_current_rules_returns_copy(self, rules_manager):
        """测试 get_current_rules 返回深拷贝"""
        rules1 = rules_manager.get_current_rules()
        rules2 = rules_manager.get_current_rules()

        # 验证返回的是不同对象
        assert rules1 is not rules2
        assert rules1 == rules2

    def test_rules_changed_event(self, rules_manager):
        """测试规则变更监听"""
        change_count = [0]
        last_rules = [None]

        def on_change(rules):
            change_count[0] += 1
            last_rules[0] = rules

        unsub = rules_manager.rules_changed_event()
        unsub(on_change)

        # 触发更新
        rules_manager.update_rule("priority_weights", {"level": 0.6})

        assert change_count[0] == 1
        assert last_rules[0]["priority_weights"]["level"] == 0.6

    def test_watchdog_detects_file_change(self, temp_config_file):
        """测试文件监控检测到外部文件变更"""
        manager = RulesManager(temp_config_file)

        # 启动监控
        manager.start_watchdog(interval=0.5)

        # 等待启动
        time.sleep(0.2)

        # 修改文件
        with open(temp_config_file, 'r') as f:
            rules = json.load(f)
        rules["priority_weights"]["level"] = 0.8
        with open(temp_config_file, 'w') as f:
            json.dump(rules, f)

        # 等待监控检测
        time.sleep(1.5)

        # 停止监控
        manager.stop_watchdog()

        # 验证规则已更新
        assert manager.get_rule("priority_weights")["level"] == 0.8

    def test_watchdog_multiple_updates(self, temp_config_file):
        """测试多次文件变更"""
        manager = RulesManager(temp_config_file)
        manager.start_watchdog(interval=0.3)

        time.sleep(0.2)

        # 第一次修改
        with open(temp_config_file, 'r') as f:
            rules = json.load(f)
        rules["test_key"] = "test_value"
        with open(temp_config_file, 'w') as f:
            json.dump(rules, f)

        time.sleep(1.0)

        # 第二次修改
        with open(temp_config_file, 'r') as f:
            rules = json.load(f)
        rules["priority_weights"]["level"] = 0.9
        with open(temp_config_file, 'w') as f:
            json.dump(rules, f)

        time.sleep(1.0)
        manager.stop_watchdog()

        # 验证最新值
        assert manager.get_rule("test_key") == "test_value"
        assert manager.get_rule("priority_weights")["level"] == 0.9

    def test_is_watching(self, temp_config_file):
        """测试监控状态查询"""
        manager = RulesManager(temp_config_file)

        assert not manager.is_watching()

        manager.start_watchdog(interval=1.0)
        assert manager.is_watching()

        manager.stop_watchdog()
        assert not manager.is_watching()

    def test_concurrent_updates(self, temp_config_file):
        """测试并发更新"""
        manager = RulesManager(temp_config_file)

        def update_worker(worker_id):
            for i in range(10):
                manager.update_rule("test_concurrent", {"worker": worker_id, "iter": i})
                time.sleep(0.01)

        threads = [threading.Thread(target=update_worker, args=(i,)) for i in range(3)]

        for t in threads:
            t.start()

        for t in threads:
            t.join()

        # 验证最终状态（不关心具体值，只关心不崩溃）
        final_rules = manager.get_current_rules()
        assert "test_concurrent" in final_rules


class TestCreateDefaultRules:
    """默认规则配置测试"""

    def test_create_default_rules_structure(self):
        """测试默认规则结构"""
        rules = create_default_rules()

        assert "priority_weights" in rules
        assert "level_thresholds" in rules
        assert "filter_threshold" in rules
        assert "dedup_window_minutes" in rules
        assert "top_n" in rules

    def test_create_default_rules_values(self):
        """测试默认规则值"""
        rules = create_default_rules()

        # 验证权重和为 1
        weights = rules["priority_weights"]
        total = weights["level"] + weights["duration"] + weights["vital_signs"]
        assert abs(total - 1.0) < 0.001

        # 验证阈值顺序
        thresholds = rules["level_thresholds"]
        assert thresholds["critical"] > thresholds["medium"]
        assert thresholds["medium"] > thresholds["low"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])