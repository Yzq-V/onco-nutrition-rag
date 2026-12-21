#日志

import logging
import os
import sys
import json
from logging.handlers import RotatingFileHandler

# ==========================================
# 1. 配置常量
# ==========================================
LOG_DIR = "logs"
LOG_FILE = "patient_system.log"  # 全量日志
ERROR_LOG_FILE = "system_error.log"  # 仅错误日志
MAX_LOG_SIZE = 5 * 1024 * 1024  # 5MB
BACKUP_COUNT = 5

# 标准化阶段定义 (对应 Controller 和 LLM 中的 audit key)
PHASES = {
    "UI": "UI_INTERACT",  # 前端交互
    "DB": "DB_PERSIST",  # 数据库操作
    "SYS": "SYS_FLOW",  # 系统流程
    "CTRL": "CONTROLLER",  # 控制器决策
    "LLM_L1": "LLM_EXTRACT",  # 模型层1：数据提取
    "LLM_L2": "LLM_DIALOG",  # 模型层2：对话生成
    "DATA": "DATA_MAP"  # 数据映射 (TabManager)
}


# ==========================================
# 2. 核心日志组件实现
# ==========================================

class GlobalLogger:
    """
    全局日志单例：负责初始化 Handler 和 Formatter
    """
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(GlobalLogger, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized: return

        # 确保日志目录存在
        if not os.path.exists(LOG_DIR):
            os.makedirs(LOG_DIR)

        # 统一日志格式
        self.formatter = logging.Formatter(
            "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        self._initialized = True

    def _create_logger(self, module_name):
        """为每个模块创建带 Handler 的 Logger"""
        logger = logging.getLogger(module_name)

        # 防止重复添加 Handler
        if logger.handlers:
            return logger

        logger.setLevel(logging.DEBUG)

        # 1. 控制台 Handler (INFO 级别，实时查看)
        console_h = logging.StreamHandler(sys.stdout)
        console_h.setLevel(logging.INFO)
        console_h.setFormatter(self.formatter)
        logger.addHandler(console_h)

        # 2. 全量文件 Handler (DEBUG 级别，事后追溯)
        all_file_h = RotatingFileHandler(
            os.path.join(LOG_DIR, LOG_FILE),
            maxBytes=MAX_LOG_SIZE,
            backupCount=BACKUP_COUNT,
            encoding="utf-8"
        )
        all_file_h.setLevel(logging.DEBUG)
        all_file_h.setFormatter(self.formatter)
        logger.addHandler(all_file_h)

        # 3. 错误文件 Handler (ERROR 级别，报警用)
        err_file_h = RotatingFileHandler(
            os.path.join(LOG_DIR, ERROR_LOG_FILE),
            maxBytes=MAX_LOG_SIZE,
            backupCount=BACKUP_COUNT,
            encoding="utf-8"
        )
        err_file_h.setLevel(logging.ERROR)
        err_file_h.setFormatter(self.formatter)
        logger.addHandler(err_file_h)

        return logger


class AuditLogger:
    """
    审计日志封装类：提供语义化的 audit 接口
    """

    def __init__(self, name):
        # 懒加载：获取全局单例管理的 Logger
        self._logger = _manager._create_logger(name)

    def audit(self, phase_key, message, data=None):
        """
        标准化审计记录
        :param phase_key: 阶段标识 (如 'CTRL', 'LLM_L1')
        :param message: 简短描述
        :param data: 详细数据 (字典/列表/对象)
        """
        phase = PHASES.get(phase_key, "GENERAL")

        detail = ""
        if data is not None:
            try:
                if isinstance(data, (dict, list)):
                    # JSON 格式化，单行显示避免日志过于冗长，或根据需要换行
                    json_str = json.dumps(data, ensure_ascii=False)
                    detail = f" >> DATA: {json_str}"
                else:
                    detail = f" >> DATA: {str(data)}"
            except:
                detail = f" >> DATA: {str(data)}"

        # 格式对齐：| Phase | Message >> Data
        self._logger.info(f"| {phase:<12} | {message}{detail}")

    def error(self, phase_key, message, error_obj=None):
        """错误记录"""
        phase = PHASES.get(phase_key, "GENERAL")
        err_msg = f"| {phase:<12} | ❌ ERROR: {message}"
        if error_obj:
            err_msg += f" | TRACE: {str(error_obj)}"
        self._logger.error(err_msg)

    # 兼容标准 logging 接口
    def info(self, msg):
        self._logger.info(msg)

    def debug(self, msg):
        self._logger.debug(msg)

    def warning(self, msg):
        self._logger.warning(msg)


# ==========================================
# 3. 外部调用接口
# ==========================================

# 初始化全局管理器
_manager = GlobalLogger()


def get_logger(name):
    """
    工厂方法：获取一个绑定了模块名的 AuditLogger
    :param name: 模块名称 (如 'PatientController')
    """
    return AuditLogger(name)