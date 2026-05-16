"""
权重配置管理模块
支持从 JSON 文件加载权重配置、动态更新、配置校验
"""

import json
import os
from typing import Dict, Optional, List


class WeightConfig:
    """权重配置管理器"""

    # 默认权重配置
    DEFAULT_WEIGHTS = {
        "level_weight": 0.4,
        "duration_weight": 0.3,
        "vital_weight": 0.3
    }

    # 权重字段名列表（用于校验）
    REQUIRED_WEIGHT_FIELDS = ["level_weight", "duration_weight", "vital_weight"]

    # 最小/最大权重值
    MIN_WEIGHT = 0.0
    MAX_WEIGHT = 1.0

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        初始化权重配置

        Args:
            weights: 权重配置字典，若为 None 则使用默认配置
        """
        self._weights = weights if weights else self.DEFAULT_WEIGHTS.copy()
        self._config_path: Optional[str] = None
        self._last_modified: Optional[float] = None

    @property
    def weights(self) -> Dict[str, float]:
        """获取当前权重配置（只读副本）"""
        return self._weights.copy()

    def get(self, key: str, default: Optional[float] = None) -> Optional[float]:
        """
        获取指定权重值

        Args:
            key: 权重字段名 (level_weight / duration_weight / vital_weight)
            default: 默认值（字段不存在时返回）

        Returns:
            权重值或默认值
        """
        return self._weights.get(key, default)

    def get_config(self) -> Dict[str, float]:
        """
        获取完整配置（兼容旧 API）

        Returns:
            权重配置字典
        """
        return self.weights

    def load_from_file(self, filepath: str) -> bool:
        """
        从 JSON 文件加载权重配置

        Args:
            filepath: 配置文件路径

        Returns:
            加载是否成功
        """
        if not os.path.exists(filepath):
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                config = json.load(f)

            weights = config.get("weights", {})
            if weights and self._validate_weights(weights):
                self._weights = weights
                self._config_path = filepath
                self._last_modified = os.path.getmtime(filepath)
                return True
            return False
        except (json.JSONDecodeError, IOError):
            return False

    def save_to_file(self, filepath: str) -> bool:
        """
        保存当前权重配置到 JSON 文件

        Args:
            filepath: 配置文件路径

        Returns:
            保存是否成功
        """
        try:
            config = {
                "weights": self._weights,
                "description": "ICU报警优先级权重配置"
            }
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            self._config_path = filepath
            self._last_modified = os.path.getmtime(filepath)
            return True
        except IOError:
            return False

    def update(self, key: str, value: float) -> bool:
        """
        更新单个权重值

        Args:
            key: 权重字段名
            value: 新的权重值

        Returns:
            更新是否成功（值不合法时返回 False）
        """
        if key not in self.REQUIRED_WEIGHT_FIELDS:
            return False
        if not isinstance(value, (int, float)):
            return False
        if value < self.MIN_WEIGHT or value > self.MAX_WEIGHT:
            return False

        self._weights[key] = float(value)
        return True

    def set_weights(self, weights: Dict[str, float]) -> bool:
        """
        设置完整权重配置（替换现有配置）

        Args:
            weights: 新的权重配置字典

        Returns:
            设置是否成功（校验失败时返回 False）
        """
        if not self._validate_weights(weights):
            return False
        self._weights = weights.copy()
        return True

    def reset_to_default(self) -> None:
        """重置为默认权重配置"""
        self._weights = self.DEFAULT_WEIGHTS.copy()
        self._config_path = None
        self._last_modified = None

    def get_total(self) -> float:
        """
        获取权重之和（用于校验）

        Returns:
            权重之和
        """
        return sum(self._weights.values())

    def is_valid(self) -> bool:
        """
        检查当前权重配置是否合法

        Returns:
            是否合法（权重之和必须为1.0）
        """
        return self._validate_weights(self._weights)

    def reload_if_modified(self) -> bool:
        """
        如果配置文件被修改过，则重新加载

        Returns:
            是否重新加载了配置（文件不存在或未修改时返回 False）
        """
        if not self._config_path or not os.path.exists(self._config_path):
            return False

        current_mtime = os.path.getmtime(self._config_path)
        if current_mtime > (self._last_modified or 0):
            return self.load_from_file(self._config_path)
        return False

    def _validate_weights(self, weights: Dict[str, float]) -> bool:
        """
        校验权重配置是否合法

        Args:
            weights: 待校验的权重配置

        Returns:
            是否合法
        """
        # 检查必需字段是否存在
        for field in self.REQUIRED_WEIGHT_FIELDS:
            if field not in weights:
                return False
            if not isinstance(weights[field], (int, float)):
                return False
            if weights[field] < self.MIN_WEIGHT or weights[field] > self.MAX_WEIGHT:
                return False

        # 检查权重之和是否为 1.0
        total = sum(weights.values())
        if abs(total - 1.0) > 0.001:
            return False

        return True

    def validate_weights(self, weights: Dict[str, float]) -> tuple:
        """
        校验权重配置（返回详细信息）

        Args:
            weights: 待校验的权重配置

        Returns:
            (是否合法, 错误信息列表)
        """
        errors = []

        # 检查必需字段
        for field in self.REQUIRED_WEIGHT_FIELDS:
            if field not in weights:
                errors.append(f"缺少必需字段: {field}")

        # 检查字段类型和范围
        for field, value in weights.items():
            if not isinstance(value, (int, float)):
                errors.append(f"字段 {field} 的值必须是数字，当前类型: {type(value).__name__}")
            elif value < self.MIN_WEIGHT or value > self.MAX_WEIGHT:
                errors.append(f"字段 {field} 的值超出范围 [{self.MIN_WEIGHT}, {self.MAX_WEIGHT}]，当前值: {value}")

        # 检查权重之和
        if self.REQUIRED_WEIGHT_FIELDS[0] in weights:
            total = sum(weights.get(f, 0) for f in self.REQUIRED_WEIGHT_FIELDS)
            if abs(total - 1.0) > 0.001:
                errors.append(f"权重之和必须为 1.0，当前为 {total:.4f}")

        return (len(errors) == 0, errors)

    def to_dict(self) -> Dict[str, float]:
        """
        导出为字典格式

        Returns:
            权重配置字典
        """
        return self.weights.copy()

    def to_json(self) -> str:
        """
        导出为 JSON 字符串

        Returns:
            JSON 格式字符串
        """
        return json.dumps({
            "weights": self._weights
        }, indent=2, ensure_ascii=False)


def create_default_config(filepath: str) -> bool:
    """
    创建默认权重配置文件

    Args:
        filepath: 配置文件路径

    Returns:
        创建是否成功
    """
    config = WeightConfig()
    return config.save_to_file(filepath)


if __name__ == "__main__":
    # 测试代码
    config = WeightConfig()

    print("=== 默认权重配置 ===")
    print(f"配置: {config.weights}")
    print(f"总和: {config.get_total():.4f}")
    print(f"合法: {config.is_valid()}")

    print("\n=== 校验测试 ===")
    valid, errors = config.validate_weights({"level_weight": 0.4, "duration_weight": 0.3, "vital_weight": 0.3})
    print(f"有效配置校验: {valid}, 错误: {errors}")

    invalid_weights = {"level_weight": 0.5, "duration_weight": 0.5, "vital_weight": 0.5}
    valid, errors = config.validate_weights(invalid_weights)
    print(f"无效配置校验(和=1.5): {valid}, 错误: {errors}")

    print("\n=== 更新测试 ===")
    config.update("level_weight", 0.5)
    print(f"更新 level_weight=0.5 后: {config.weights}")
    config.reset_to_default()
    print(f"重置后: {config.weights}")

    print("\n=== 文件操作测试 ===")
    test_path = "test_weights.json"
    if config.save_to_file(test_path):
        print(f"保存到 {test_path} 成功")
        config2 = WeightConfig()
        config2.load_from_file(test_path)
        print(f"重新加载: {config2.weights}")
        os.remove(test_path)
        print("测试文件已清理")
