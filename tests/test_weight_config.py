"""
权重配置管理模块测试
"""

import os
import json
import pytest
import sys

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'engine', 'rules'))

from weight_config import WeightConfig, create_default_config


class TestWeightConfig:
    """WeightConfig 测试类"""

    def test_default_weights(self):
        """测试默认权重配置"""
        config = WeightConfig()
        assert config.weights == {
            "level_weight": 0.4,
            "duration_weight": 0.3,
            "vital_weight": 0.3
        }
        assert config.is_valid()
        assert abs(config.get_total() - 1.0) < 0.001

    def test_custom_weights(self):
        """测试自定义权重配置"""
        weights = {
            "level_weight": 0.5,
            "duration_weight": 0.25,
            "vital_weight": 0.25
        }
        config = WeightConfig(weights)
        assert config.get("level_weight") == 0.5
        assert config.get("duration_weight") == 0.25
        assert config.get("vital_weight") == 0.25

    def test_invalid_weights_sum(self):
        """测试权重和不为1的配置"""
        weights = {
            "level_weight": 0.5,
            "duration_weight": 0.5,
            "vital_weight": 0.5
        }
        config = WeightConfig(weights)
        assert not config.is_valid()

    def test_missing_field(self):
        """测试缺少必需字段"""
        weights = {
            "level_weight": 0.5,
            "duration_weight": 0.5
            # 缺少 vital_weight
        }
        config = WeightConfig(weights)
        assert not config.is_valid()

    def test_update_weight(self):
        """测试更新单个权重"""
        config = WeightConfig()
        assert config.update("level_weight", 0.5)
        assert config.get("level_weight") == 0.5
        # 总和变为 1.1，不再合法
        assert not config.is_valid()

    def test_update_invalid_field(self):
        """测试更新无效字段"""
        config = WeightConfig()
        assert not config.update("invalid_field", 0.5)

    def test_update_out_of_range(self):
        """测试更新超出范围的权重"""
        config = WeightConfig()
        assert not config.update("level_weight", 1.5)
        assert not config.update("level_weight", -0.5)

    def test_set_weights(self):
        """测试设置完整权重配置"""
        config = WeightConfig()
        new_weights = {
            "level_weight": 0.6,
            "duration_weight": 0.2,
            "vital_weight": 0.2
        }
        assert config.set_weights(new_weights)
        assert config.weights == new_weights

    def test_set_invalid_weights(self):
        """测试设置无效权重配置"""
        config = WeightConfig()
        invalid_weights = {
            "level_weight": 0.5,
            "duration_weight": 0.5,
            "vital_weight": 0.5
        }
        assert not config.set_weights(invalid_weights)
        # 原有配置不变
        assert config.is_valid()

    def test_reset_to_default(self):
        """测试重置为默认配置"""
        config = WeightConfig({
            "level_weight": 0.6,
            "duration_weight": 0.2,
            "vital_weight": 0.2
        })
        config.reset_to_default()
        assert config.weights == {
            "level_weight": 0.4,
            "duration_weight": 0.3,
            "vital_weight": 0.3
        }

    def test_save_and_load_file(self, tmp_path):
        """测试保存和加载配置文件"""
        config = WeightConfig({
            "level_weight": 0.5,
            "duration_weight": 0.3,
            "vital_weight": 0.2
        })
        filepath = str(tmp_path / "weights.json")
        assert config.save_to_file(filepath)

        config2 = WeightConfig()
        assert config2.load_from_file(filepath)
        assert config2.weights == config.weights

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        config = WeightConfig()
        assert not config.load_from_file("nonexistent.json")

    def test_validate_weights_valid(self):
        """测试校验有效权重"""
        config = WeightConfig()
        valid, errors = config.validate_weights({
            "level_weight": 0.4,
            "duration_weight": 0.3,
            "vital_weight": 0.3
        })
        assert valid
        assert len(errors) == 0

    def test_validate_weights_invalid_sum(self):
        """测试校验权重和无效"""
        config = WeightConfig()
        valid, errors = config.validate_weights({
            "level_weight": 0.5,
            "duration_weight": 0.5,
            "vital_weight": 0.5
        })
        assert not valid
        assert any("权重之和必须为 1.0" in e for e in errors)

    def test_validate_weights_missing_field(self):
        """测试校验缺少字段"""
        config = WeightConfig()
        valid, errors = config.validate_weights({
            "level_weight": 0.5,
            "duration_weight": 0.5
        })
        assert not valid
        assert any("缺少必需字段" in e for e in errors)

    def test_validate_weights_out_of_range(self):
        """测试校验权重超出范围"""
        config = WeightConfig()
        valid, errors = config.validate_weights({
            "level_weight": 1.5,
            "duration_weight": -0.5,
            "vital_weight": 0.0
        })
        assert not valid
        assert any("超出范围" in e for e in errors)

    def test_get_config(self):
        """测试 get_config 方法"""
        config = WeightConfig()
        cfg = config.get_config()
        assert cfg == config.weights
        # 确保返回的是副本，不是引用
        cfg["level_weight"] = 0.99
        assert config.get("level_weight") == 0.4

    def test_to_dict(self):
        """测试导出为字典"""
        config = WeightConfig()
        d = config.to_dict()
        assert d == config.weights

    def test_to_json(self):
        """测试导出为 JSON"""
        config = WeightConfig()
        json_str = config.to_json()
        parsed = json.loads(json_str)
        assert parsed["weights"] == config.weights

    def test_reload_if_modified(self, tmp_path):
        """测试配置文件修改后重新加载"""
        filepath = str(tmp_path / "weights.json")

        # 创建初始配置
        config = WeightConfig()
        config.save_to_file(filepath)

        # 加载配置
        config.load_from_file(filepath)
        original_weights = config.weights.copy()

        # 修改文件（使用 sleep 确保 mtime 不同）
        import time
        time.sleep(0.1)
        new_config = WeightConfig({
            "level_weight": 0.6,
            "duration_weight": 0.2,
            "vital_weight": 0.2
        })
        new_config.save_to_file(filepath)

        # 重新加载
        config.reload_if_modified()
        assert config.weights == new_config.weights

    def test_create_default_config(self, tmp_path):
        """测试创建默认配置文件"""
        filepath = str(tmp_path / "default_weights.json")
        assert create_default_config(filepath)
        assert os.path.exists(filepath)

        # 验证内容
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        assert data["weights"] == {
            "level_weight": 0.4,
            "duration_weight": 0.3,
            "vital_weight": 0.3
        }


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
