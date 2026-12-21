"""
配置加载器 - 读取和管理配置文件
"""
import os
import json
import logging
from typing import Any, Dict, Optional
from pathlib import Path

from .logger import get_logger

logger = get_logger(__name__)


class ConfigLoader:
    """配置加载器"""

    _instance = None
    _config = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._config is None:
            self.config_file = None
            self._config = {}
            self._load_default_config()

    def _load_default_config(self):
        """加载默认配置"""
        self._config = {
            # 数据库配置
            'database': {
                'path': 'db/medical_nutrition.db',
                'init_script': 'db/init_db.sql',
                'backup_enabled': True,
                'backup_dir': 'db/backups',
                'backup_interval_days': 7
            },

            # 大模型配置
            'deepseek': {
                'api_key': '',  # 需要用户填写
                'api_url': 'https://api.deepseek.com/v1/chat/completions',
                'model': 'deepseek-chat',
                'temperature': 0.7,
                'max_tokens': 1000,
                'timeout': 30,
                'retry_times': 3
            },

            # 应用程序配置
            'application': {
                'name': '医疗营养评估系统',
                'version': '1.0.0',
                'language': 'zh-CN',
                'theme': 'light',
                'font_size': 12,
                'auto_save': True,
                'auto_save_interval': 300  # 5分钟
            },

            # 评估配置
            'assessment': {
                'default_assessor': '营养科医生',
                'weight_unit': 'kg',
                'height_unit': 'cm',
                'bmi_thresholds': {
                    'underweight': 18.5,
                    'normal_min': 18.5,
                    'normal_max': 24.9,
                    'overweight': 25,
                    'obese': 30
                },
                'age_thresholds': {
                    'child': 18,
                    'elderly_pg_sga': 65,
                    'elderly_nrs': 70
                },
                'weight_loss_thresholds': {
                    'significant_1m': 5,
                    'significant_3m': 5,
                    'significant_6m': 5,
                    'severe_6m': 10
                }
            },

            # 界面配置
            'ui': {
                'window_size': [1200, 800],
                'patient_ui_size': [800, 600],
                'doctor_ui_size': [1000, 700],
                'llm_ui_size': [900, 650],
                'animation_enabled': True,
                'tooltips_enabled': True
            },

            # 日志配置
            'logging': {
                'level': 'INFO',
                'max_file_size_mb': 10,
                'backup_count': 7,
                'log_dir': 'logs'
            },

            # 系统配置
            'system': {
                'check_for_updates': True,
                'auto_update': False,
                'send_usage_stats': False,
                'debug_mode': False
            }
        }

    def load_config(self, config_file: str = None) -> bool:
        """
        加载配置文件

        Args:
            config_file: 配置文件路径

        Returns:
            是否成功加载
        """
        try:
            if config_file is None:
                # 默认配置文件路径
                base_dir = Path(__file__).parent.parent.parent
                config_file = str(base_dir / "config" / "config.json")

            self.config_file = config_file

            # 创建配置目录（如果不存在）
            config_dir = os.path.dirname(config_file)
            if config_dir:
                os.makedirs(config_dir, exist_ok=True)

            # 检查配置文件是否存在
            if not os.path.exists(config_file):
                logger.warning(f"配置文件不存在，创建默认配置: {config_file}")
                self.save_config()
                return True

            # 读取配置文件
            with open(config_file, 'r', encoding='utf-8') as f:
                user_config = json.load(f)

            # 深度合并配置
            self._merge_config(user_config)

            logger.info(f"配置文件加载成功: {config_file}")
            return True

        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}")
            return False
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            return False

    def save_config(self, config_file: str = None) -> bool:
        """
        保存配置文件

        Args:
            config_file: 配置文件路径

        Returns:
            是否成功保存
        """
        try:
            if config_file is None:
                config_file = self.config_file

            if config_file is None:
                logger.error("未指定配置文件路径")
                return False

            # 创建配置目录（如果不存在）
            config_dir = os.path.dirname(config_file)
            if config_dir:
                os.makedirs(config_dir, exist_ok=True)

            # 写入配置文件
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, ensure_ascii=False, indent=2)

            logger.info(f"配置文件保存成功: {config_file}")
            return True

        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
            return False

    def _merge_config(self, user_config: Dict[str, Any], target_config: Dict[str, Any] = None):
        """
        深度合并配置

        Args:
            user_config: 用户配置
            target_config: 目标配置
        """
        if target_config is None:
            target_config = self._config

        for key, value in user_config.items():
            if key in target_config and isinstance(target_config[key], dict) and isinstance(value, dict):
                self._merge_config(value, target_config[key])
            else:
                target_config[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键，支持点号分隔，如'database.path'
            default: 默认值

        Returns:
            配置值
        """
        try:
            keys = key.split('.')
            value = self._config

            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return default

            return value
        except Exception:
            return default

    def set(self, key: str, value: Any) -> bool:
        """
        设置配置值

        Args:
            key: 配置键，支持点号分隔
            value: 配置值

        Returns:
            是否成功设置
        """
        try:
            keys = key.split('.')
            config_dict = self._config

            # 遍历到最后一个键的父节点
            for k in keys[:-1]:
                if k not in config_dict or not isinstance(config_dict[k], dict):
                    config_dict[k] = {}
                config_dict = config_dict[k]

            # 设置值
            config_dict[keys[-1]] = value

            return True
        except Exception as e:
            logger.error(f"设置配置失败: {e}")
            return False

    def get_all(self) -> Dict[str, Any]:
        """获取所有配置"""
        return self._config.copy()

    def reset_to_defaults(self) -> bool:
        """重置为默认配置"""
        try:
            self._load_default_config()
            logger.info("配置已重置为默认值")
            return True
        except Exception as e:
            logger.error(f"重置配置失败: {e}")
            return False

    def validate_config(self) -> Dict[str, Any]:
        """
        验证配置

        Returns:
            验证结果字典
        """
        validation_results = {
            'valid': True,
            'errors': [],
            'warnings': []
        }

        try:
            # 验证数据库配置
            db_path = self.get('database.path')
            if not db_path:
                validation_results['errors'].append("数据库路径未配置")
                validation_results['valid'] = False

            # 验证DeepSeek API密钥（警告，非必需）
            api_key = self.get('deepseek.api_key')
            if not api_key:
                validation_results['warnings'].append("DeepSeek API密钥未配置，LLM功能将不可用")

            # 验证日志配置
            log_level = self.get('logging.level')
            valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
            if log_level not in valid_levels:
                validation_results['errors'].append(f"日志级别无效: {log_level}")
                validation_results['valid'] = False

            # 验证评估阈值
            bmi_thresholds = self.get('assessment.bmi_thresholds')
            if bmi_thresholds:
                if bmi_thresholds.get('underweight') >= bmi_thresholds.get('normal_min'):
                    validation_results['errors'].append("BMI阈值配置错误")
                    validation_results['valid'] = False

            logger.info(f"配置验证完成: {validation_results}")
            return validation_results

        except Exception as e:
            logger.error(f"验证配置失败: {e}")
            validation_results['valid'] = False
            validation_results['errors'].append(f"验证过程异常: {str(e)}")
            return validation_results

    def export_to_env(self):
        """将配置导出到环境变量"""
        try:
            # 导出数据库路径
            db_path = self.get('database.path')
            if db_path:
                os.environ['NUTRITION_DB_PATH'] = db_path

            # 导出DeepSeek API密钥
            api_key = self.get('deepseek.api_key')
            if api_key:
                os.environ['DEEPSEEK_API_KEY'] = api_key

            # 导出应用程序名称
            app_name = self.get('application.name')
            if app_name:
                os.environ['APP_NAME'] = app_name

            logger.debug("配置已导出到环境变量")

        except Exception as e:
            logger.error(f"导出配置到环境变量失败: {e}")


# 全局配置实例
_config_instance = None


def get_config(config_file: str = None) -> ConfigLoader:
    """
    获取配置加载器实例（单例模式）

    Args:
        config_file: 配置文件路径

    Returns:
        ConfigLoader实例
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigLoader()
        _config_instance.load_config(config_file)
    return _config_instance


def reload_config(config_file: str = None) -> bool:
    """
    重新加载配置

    Args:
        config_file: 配置文件路径

    Returns:
        是否成功重载
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigLoader()

    return _config_instance.load_config(config_file)