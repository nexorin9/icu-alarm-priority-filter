"""
ICU Alarm Priority Engine - 单元测试
"""

import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'engine'))

import pytest
from priority_engine import PriorityEngine


class TestPriorityEngine:
    """优先级引擎测试类"""

    @pytest.fixture
    def engine(self):
        """创建默认引擎实例"""
        return PriorityEngine()

    @pytest.fixture
    def custom_engine(self):
        """创建自定义权重引擎"""
        return PriorityEngine({
            "level_weight": 0.5,
            "duration_weight": 0.3,
            "vital_weight": 0.2
        })

    def test_calculate_priority_basic(self, engine):
        """测试基本优先级计算"""
        alarm = {
            "id": "test_001",
            "alarm_level": 3,
            "duration_minutes": 30,
            "vitals": {
                "heart_rate": 120,
                "blood_pressure_systolic": 160,
                "blood_pressure_diastolic": 95,
                "oxygen_saturation": 88
            }
        }
        score = engine.calculate_priority(alarm)
        assert 0 <= score <= 1
        assert score > 0.5  # 高危报警应该得高分

    def test_level_scoring(self, engine):
        """测试报警级别权重：高>中>低"""
        base_vitals = {
            "heart_rate": 80,
            "blood_pressure_systolic": 120,
            "blood_pressure_diastolic": 80,
            "oxygen_saturation": 97
        }
        duration = 10

        # 低危报警(level=1)
        low_alarm = {
            "alarm_level": 1,
            "duration_minutes": duration,
            "vitals": base_vitals
        }
        low_score = engine.calculate_priority(low_alarm)

        # 中危报警(level=2)
        medium_alarm = {
            "alarm_level": 2,
            "duration_minutes": duration,
            "vitals": base_vitals
        }
        medium_score = engine.calculate_priority(medium_alarm)

        # 高危报警(level=3)
        high_alarm = {
            "alarm_level": 3,
            "duration_minutes": duration,
            "vitals": base_vitals
        }
        high_score = engine.calculate_priority(high_alarm)

        # 同等条件下，高级别报警评分应更高
        assert high_score > medium_score, "高危评分应高于中危"
        assert medium_score > low_score, "中危评分应高于低危"
        assert high_score > low_score, "高危评分应高于低危"

    def test_duration_scoring(self, engine):
        """测试持续时长权重：越长分数越高"""
        base_vitals = {
            "heart_rate": 80,
            "blood_pressure_systolic": 120,
            "blood_pressure_diastolic": 80,
            "oxygen_saturation": 97
        }
        level = 2

        # 短时长
        short_alarm = {
            "alarm_level": level,
            "duration_minutes": 5,
            "vitals": base_vitals
        }
        short_score = engine.calculate_priority(short_alarm)

        # 长时长
        long_alarm = {
            "alarm_level": level,
            "duration_minutes": 50,
            "vitals": base_vitals
        }
        long_score = engine.calculate_priority(long_alarm)

        # 同等条件下，长时长报警评分应更高
        assert long_score > short_score, "长时长评分应高于短时长"

    def test_vital_score_normal_vitals(self, engine):
        """测试生命体征正常时偏离度为0"""
        normal_vitals = {
            "heart_rate": 80,
            "blood_pressure_systolic": 120,
            "blood_pressure_diastolic": 80,
            "oxygen_saturation": 97
        }
        score = engine.get_vital_score(normal_vitals)
        assert score == 0.0, "正常生命体征偏离度应为0"

    def test_vital_score_abnormal_vitals(self, engine):
        """测试生命体征异常时偏离度大于0"""
        abnormal_vitals = {
            "heart_rate": 130,  # 高于心率上限100
            "blood_pressure_systolic": 170,  # 高于收缩压上限140
            "blood_pressure_diastolic": 100,  # 高于舒张压上限90
            "oxygen_saturation": 85  # 低于血氧下限94
        }
        score = engine.get_vital_score(abnormal_vitals)
        assert score > 0, "异常生命体征偏离度应大于0"
        assert score <= 1, "偏离度最大为1"

    def test_vital_score_partial_vitals(self, engine):
        """测试部分生命体征缺失时仍能计算"""
        partial_vitals = {
            "heart_rate": 130
        }
        score = engine.get_vital_score(partial_vitals)
        assert 0 <= score <= 1, "部分生命体征应能计算偏离度"

    def test_normalize_score(self, engine):
        """测试评分归一化到0-100"""
        assert engine.normalize_score(0.5) == 50.0
        assert engine.normalize_score(1.0) == 100.0
        assert engine.normalize_score(0.0) == 0.0

    def test_get_priority_level(self, engine):
        """测试优先级等级划分"""
        assert engine.get_priority_level(0.8) == "高危"
        assert engine.get_priority_level(0.7) == "高危"
        assert engine.get_priority_level(0.69) == "中危"
        assert engine.get_priority_level(0.5) == "中危"
        assert engine.get_priority_level(0.39) == "低危"
        assert engine.get_priority_level(0.0) == "低危"

    def test_validate_alarm_valid(self, engine):
        """测试有效报警校验"""
        valid_alarm = {
            "id": "test_001",
            "alarm_level": 2,
            "duration_minutes": 10
        }
        is_valid, errors = engine.validate_alarm(valid_alarm)
        assert is_valid, f"有效报警不应有错误: {errors}"

    def test_validate_alarm_missing_field(self, engine):
        """测试缺少必需字段"""
        invalid_alarm = {
            "id": "test_001",
            "alarm_level": 2
            # 缺少 duration_minutes
        }
        is_valid, errors = engine.validate_alarm(invalid_alarm)
        assert not is_valid
        assert len(errors) > 0

    def test_validate_alarm_invalid_level(self, engine):
        """测试无效报警级别"""
        invalid_alarm = {
            "id": "test_001",
            "alarm_level": 5,  # 应该是1-3
            "duration_minutes": 10
        }
        is_valid, errors = engine.validate_alarm(invalid_alarm)
        assert not is_valid

    def test_weight_sum_validation(self):
        """测试权重和必须为1"""
        with pytest.raises(ValueError):
            PriorityEngine({
                "level_weight": 0.5,
                "duration_weight": 0.5,
                "vital_weight": 0.5  # 和为1.5，非法
            })

    def test_custom_weights(self, custom_engine):
        """测试自定义权重"""
        alarm = {
            "alarm_level": 3,
            "duration_minutes": 30,
            "vitals": {
                "heart_rate": 120,
                "blood_pressure_systolic": 160,
                "blood_pressure_diastolic": 95,
                "oxygen_saturation": 88
            }
        }
        score = custom_engine.calculate_priority(alarm)
        assert 0 <= score <= 1

    def test_batch_calculation(self, engine):
        """测试批量计算"""
        alarms = [
            {
                "id": "test_001",
                "alarm_level": 3,
                "duration_minutes": 30,
                "vitals": {"heart_rate": 120}
            },
            {
                "id": "test_002",
                "alarm_level": 1,
                "duration_minutes": 5,
                "vitals": {"heart_rate": 80}
            }
        ]
        results = engine.calculate_batch(alarms)
        assert len(results) == 2
        assert "priority_score" in results[0]
        assert "priority_level" in results[0]
        assert "priority_score_normalized" in results[0]

    def test_empty_vitals(self, engine):
        """测试空生命体征"""
        alarm = {
            "alarm_level": 2,
            "duration_minutes": 10,
            "vitals": {}
        }
        score = engine.calculate_priority(alarm)
        assert 0 <= score <= 1

    def test_missing_vitals(self, engine):
        """测试缺失生命体征字段"""
        alarm = {
            "alarm_level": 2,
            "duration_minutes": 10
            # 无 vitals 字段
        }
        score = engine.calculate_priority(alarm)
        assert 0 <= score <= 1

    def test_bp_systolic_low(self, engine):
        """测试低收缩压情况"""
        vitals = {
            "blood_pressure_systolic": 80,  # 低于下限90
            "blood_pressure_diastolic": 60,
            "heart_rate": 60,
            "oxygen_saturation": 97
        }
        score = engine.get_vital_score(vitals)
        assert score > 0

    def test_oxygen_low_higher_risk(self, engine):
        """测试低血氧比正常血氧风险更高"""
        low_oxygen = {"oxygen_saturation": 85}
        normal_oxygen = {"oxygen_saturation": 97}

        low_score = engine.get_vital_score(low_oxygen)
        normal_score = engine.get_vital_score(normal_oxygen)

        assert low_score > normal_score, "低血氧应比正常血氧得分更高"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
