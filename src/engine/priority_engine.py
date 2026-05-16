"""
ICU Alarm Priority Engine
多参数加权优先级算法引擎
权重公式：级别×0.4 + 持续时长×0.3 + 生命体征偏离度×0.3
"""

import json
import os
from typing import Dict, List, Optional, Tuple


class PriorityEngine:
    """报警优先级规则引擎"""

    # 默认权重配置
    DEFAULT_WEIGHTS = {
        "level_weight": 0.4,
        "duration_weight": 0.3,
        "vital_weight": 0.3
    }

    # 报警级别标准化映射 (1=低, 2=中, 3=高 → 0-1)
    LEVEL_MAP = {
        1: 0.33,   # 低危
        2: 0.67,   # 中危
        3: 1.0     # 高危
    }

    # 生命体征正常范围 (用于计算偏离度)
    NORMAL_RANGES = {
        "heart_rate": (60, 100),           # bpm
        "blood_pressure_systolic": (90, 140),  # mmHg
        "blood_pressure_diastolic": (60, 90),  # mmHg
        "oxygen_saturation": (94, 100)     # %
    }

    # 生命体征偏离的严重程度权重
    VITAL_DEVIATION_WEIGHTS = {
        "heart_rate": 0.3,
        "blood_pressure_systolic": 0.25,
        "blood_pressure_diastolic": 0.2,
        "oxygen_saturation": 0.25
    }

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        初始化优先级引擎

        Args:
            weights: 权重配置，默认为 DEFAULT_WEIGHTS
        """
        self.weights = weights or self.DEFAULT_WEIGHTS.copy()
        self._validate_weights()

    def _validate_weights(self) -> None:
        """验证权重配置是否合法"""
        total = sum(self.weights.values())
        if abs(total - 1.0) > 0.001:
            raise ValueError(f"权重之和必须为1.0，当前为 {total}")

    def calculate_priority(self, alarm: Dict) -> float:
        """
        计算单条报警的优先级评分

        Args:
            alarm: 报警对象，需包含 alarm_level, duration_minutes, vitals

        Returns:
            优先级评分 (0-1 浮点数)
        """
        # 1. 计算级别得分 (已标准化到 0-1)
        level_score = self._normalize_level(alarm.get("alarm_level", 1))

        # 2. 计算持续时长得分 (标准化到 0-1，假设最大60分钟)
        duration_score = self._normalize_duration(alarm.get("duration_minutes", 0))

        # 3. 计算生命体征偏离度得分
        vital_score = self.get_vital_score(alarm.get("vitals", {}))

        # 4. 加权求和
        priority = (
            level_score * self.weights["level_weight"] +
            duration_score * self.weights["duration_weight"] +
            vital_score * self.weights["vital_weight"]
        )

        # 确保返回值在 0-1 范围内
        return max(0.0, min(1.0, priority))

    def _normalize_level(self, level: int) -> float:
        """
        将报警级别标准化到 0-1

        Args:
            level: 报警级别 (1=低, 2=中, 3=高)

        Returns:
            标准化后的分数
        """
        return self.LEVEL_MAP.get(level, 0.0)

    def _normalize_duration(self, minutes: int) -> float:
        """
        将持续时长标准化到 0-1

        Args:
            minutes: 持续时长（分钟）

        Returns:
            标准化后的分数 (最多60分钟为1.0)
        """
        # 假设最大持续时长为60分钟
        max_duration = 60
        return min(1.0, minutes / max_duration)

    def get_vital_score(self, vitals: Dict) -> float:
        """
        计算生命体征偏离度得分

        基于各项生命体征偏离正常范围的程度计算综合得分

        Args:
            vitals: 生命体征字典

        Returns:
            偏离度得分 (0-1)，0表示完全正常，1表示严重偏离
        """
        if not vitals:
            return 0.0

        total_score = 0.0
        total_weight = 0.0

        for vital_name, deviation_func in [
            ("heart_rate", self._heart_rate_deviation),
            ("blood_pressure_systolic", self._bp_systolic_deviation),
            ("blood_pressure_diastolic", self._bp_diastolic_deviation),
            ("oxygen_saturation", self._oxygen_deviation)
        ]:
            if vital_name in vitals:
                weight = self.VITAL_DEVIATION_WEIGHTS.get(vital_name, 0.25)
                deviation = deviation_func(vitals[vital_name])
                total_score += deviation * weight
                total_weight += weight

        if total_weight == 0:
            return 0.0

        return total_score / total_weight

    def _heart_rate_deviation(self, value: float) -> float:
        """计算心率偏离度"""
        min_hr, max_hr = self.NORMAL_RANGES["heart_rate"]
        if min_hr <= value <= max_hr:
            return 0.0

        # 低于正常范围：偏离度 = (min_hr - value) / min_hr
        if value < min_hr:
            return min(1.0, (min_hr - value) / min_hr)

        # 高于正常范围：偏离度 = (value - max_hr) / max_hr
        return min(1.0, (value - max_hr) / max_hr)

    def _bp_systolic_deviation(self, value: float) -> float:
        """计算收缩压偏离度"""
        min_bp, max_bp = self.NORMAL_RANGES["blood_pressure_systolic"]
        if min_bp <= value <= max_bp:
            return 0.0

        if value < min_bp:
            return min(1.0, (min_bp - value) / min_bp)
        return min(1.0, (value - max_bp) / max_bp)

    def _bp_diastolic_deviation(self, value: float) -> float:
        """计算舒张压偏离度"""
        min_bp, max_bp = self.NORMAL_RANGES["blood_pressure_diastolic"]
        if min_bp <= value <= max_bp:
            return 0.0

        if value < min_bp:
            return min(1.0, (min_bp - value) / min_bp)
        return min(1.0, (value - max_bp) / max_bp)

    def _oxygen_deviation(self, value: float) -> float:
        """计算血氧饱和度偏离度（血氧低比高更危险）"""
        min_o2, max_o2 = self.NORMAL_RANGES["oxygen_saturation"]
        if min_o2 <= value <= max_o2:
            return 0.0

        # 血氧低于正常范围更危险
        if value < min_o2:
            # 低血氧：每低1%得0.25分
            return min(1.0, (min_o2 - value) / 6.0)  # 假设6%为最大偏离
        # 血氧高于正常范围（一般不可能，但也要处理）
        return min(1.0, (value - max_o2) / max_o2)

    def get_priority_level(self, score: float) -> str:
        """
        根据评分返回优先级等级描述

        Args:
            score: 优先级评分 (0-1)

        Returns:
            优先级等级: "高危" / "中危" / "低危"
        """
        if score >= 0.7:
            return "高危"
        elif score >= 0.4:
            return "中危"
        return "低危"

    def normalize_score(self, score: float) -> float:
        """
        将评分归一化到 0-100

        Args:
            score: 原始评分 (0-1)

        Returns:
            归一化后的评分 (0-100)
        """
        return score * 100

    def validate_alarm(self, alarm: Dict) -> Tuple[bool, List[str]]:
        """
        校验报警数据完整性

        Args:
            alarm: 报警对象

        Returns:
            (是否有效, 错误信息列表)
        """
        errors = []

        required_fields = ["id", "alarm_level", "duration_minutes"]
        for field in required_fields:
            if field not in alarm:
                errors.append(f"缺少必需字段: {field}")

        if "alarm_level" in alarm:
            level = alarm["alarm_level"]
            if not isinstance(level, int) or level < 1 or level > 3:
                errors.append(f"报警级别必须在1-3之间，当前值: {level}")

        if "duration_minutes" in alarm:
            duration = alarm["duration_minutes"]
            if not isinstance(duration, (int, float)) or duration < 0:
                errors.append(f"持续时长必须为非负数，当前值: {duration}")

        return (len(errors) == 0, errors)

    def calculate_batch(self, alarms: List[Dict]) -> List[Dict]:
        """
        批量计算报警优先级

        Args:
            alarms: 报警列表

        Returns:
            附带优先级评分的报警列表
        """
        results = []
        for alarm in alarms:
            priority_score = self.calculate_priority(alarm)
            alarm_copy = alarm.copy()
            alarm_copy["priority_score"] = priority_score
            alarm_copy["priority_level"] = self.get_priority_level(priority_score)
            alarm_copy["priority_score_normalized"] = self.normalize_score(priority_score)
            results.append(alarm_copy)
        return results


def load_weights_from_file(filepath: str) -> Dict[str, float]:
    """
    从JSON文件加载权重配置

    Args:
        filepath: 配置文件路径

    Returns:
        权重配置字典
    """
    if not os.path.exists(filepath):
        return PriorityEngine.DEFAULT_WEIGHTS.copy()

    with open(filepath, 'r', encoding='utf-8') as f:
        config = json.load(f)
        return config.get("weights", PriorityEngine.DEFAULT_WEIGHTS.copy())


if __name__ == "__main__":
    # 简单测试
    engine = PriorityEngine()

    test_alarm = {
        "id": "test_001",
        "alarm_level": 3,  # 高危
        "duration_minutes": 30,
        "vitals": {
            "heart_rate": 120,  # 偏高
            "blood_pressure_systolic": 160,  # 偏高
            "blood_pressure_diastolic": 95,  # 偏高
            "oxygen_saturation": 88  # 偏低
        }
    }

    score = engine.calculate_priority(test_alarm)
    level = engine.get_priority_level(score)

    print(f"测试报警: {test_alarm['id']}")
    print(f"优先级评分: {score:.4f}")
    print(f"优先级等级: {level}")
    print(f"生命体征偏离度: {engine.get_vital_score(test_alarm['vitals']):.4f}")
