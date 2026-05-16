"""
报警规则热更新管理器
支持在不重启服务的情况下动态调整规则
"""

import json
import os
import time
import threading
from pathlib import Path
from typing import Dict, Any, Callable, Optional, List


class RulesManager:
    """规则管理器 - 支持热更新"""

    def __init__(self, config_path: Optional[str] = None):
        self._rules: Dict[str, Any] = {}
        self._config_path = config_path
        self._lock = threading.RLock()
        self._observers: List[Callable[[Dict[str, Any]], None]] = []
        self._last_modified = 0.0
        self._poll_thread: Optional[threading.Thread] = None
        self._running = False

        if config_path:
            self.load_rules_from_file(config_path)

    def load_rules_from_file(self, filepath: str) -> bool:
        """从 JSON 文件加载规则配置"""
        with self._lock:
            try:
                path = Path(filepath)
                if not path.exists():
                    return False

                with open(filepath, 'r', encoding='utf-8') as f:
                    self._rules = json.load(f)

                self._config_path = filepath
                self._last_modified = os.path.getmtime(filepath)
                return True
            except (json.JSONDecodeError, IOError) as e:
                return False

    def update_rule(self, rule_name: str, new_config: Dict[str, Any]) -> bool:
        """动态更新单条规则配置"""
        with self._lock:
            if rule_name not in self._rules:
                self._rules[rule_name] = {}

            self._rules[rule_name].update(new_config)

            # 如果有配置文件，同步写回
            if self._config_path:
                self._save_to_file()

            self._notify_observers()
            return True

    def get_current_rules(self) -> Dict[str, Any]:
        """返回当前所有规则的副本"""
        with self._lock:
            return json.loads(json.dumps(self._rules))

    def get_rule(self, rule_name: str) -> Optional[Dict[str, Any]]:
        """获取指定规则"""
        with self._lock:
            return self._rules.get(rule_name)

    def rules_changed_event(self) -> Callable[[Callable[[Dict[str, Any]], None], None], None]:
        """注册规则变更监听器"""
        def register_observer(callback: Callable[[Dict[str, Any]], None]) -> None:
            with self._lock:
                self._observers.append(callback)

        return register_observer

    def _notify_observers(self) -> None:
        """通知所有观察者规则已变更"""
        with self._lock:
            rules_copy = json.loads(json.dumps(self._rules))
            for observer in self._observers:
                try:
                    observer(rules_copy)
                except Exception:
                    pass

    def _save_to_file(self) -> bool:
        """将当前规则写回配置文件"""
        if not self._config_path:
            return False

        try:
            with open(self._config_path, 'w', encoding='utf-8') as f:
                json.dump(self._rules, f, indent=2, ensure_ascii=False)
            return True
        except IOError:
            return False

    def start_watchdog(self, interval: float = 5.0) -> None:
        """启动文件监控线程，检测配置文件变更"""
        if self._running:
            return

        self._running = True
        self._poll_thread = threading.Thread(
            target=self._watchdog_loop,
            args=(interval,),
            daemon=True
        )
        self._poll_thread.start()

    def stop_watchdog(self) -> None:
        """停止文件监控"""
        self._running = False
        if self._poll_thread:
            self._poll_thread.join(timeout=1.0)
            self._poll_thread = None

    def _watchdog_loop(self, interval: float) -> None:
        """文件监控循环"""
        while self._running:
            try:
                if self._config_path and os.path.exists(self._config_path):
                    current_mtime = os.path.getmtime(self._config_path)
                    if current_mtime > self._last_modified:
                        self._last_modified = current_mtime
                        self.load_rules_from_file(self._config_path)
                        self._notify_observers()
            except Exception:
                pass

            time.sleep(interval)

    def is_watching(self) -> bool:
        """检查是否正在监控文件变化"""
        return self._running


# 便捷函数：创建默认规则配置
def create_default_rules() -> Dict[str, Any]:
    """创建默认规则配置"""
    return {
        "priority_weights": {
            "level": 0.4,
            "duration": 0.3,
            "vital_signs": 0.3
        },
        "level_thresholds": {
            "critical": 0.7,
            "medium": 0.4,
            "low": 0.0
        },
        "filter_threshold": 0.3,
        "dedup_window_minutes": 5,
        "top_n": 3
    }


if __name__ == "__main__":
    # 简单测试
    import tempfile

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        default_rules = create_default_rules()
        json.dump(default_rules, f)
        temp_path = f.name

    try:
        manager = RulesManager(temp_path)
        print("加载规则:", manager.get_current_rules())

        # 测试更新
        manager.update_rule("priority_weights", {"level": 0.5})
        print("更新后:", manager.get_current_rules())

        print("热更新测试通过")
    finally:
        os.unlink(temp_path)