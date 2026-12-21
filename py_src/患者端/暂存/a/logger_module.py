import logging
import os
import sys
import json
from logging.handlers import RotatingFileHandler
from datetime import datetime

# ==========================================
# 1. 配置常量
# ==========================================
LOG_DIR = "logs"
LOG_FILE = "patient_system.log"  # 全量日志
ERROR_LOG_FILE = "system_error.log"  # 仅错误日志
MAX_LOG_SIZE = 5 * 1024 * 1024  # 5MB
BACKUP_COUNT = 5

# 标准化阶段定义
PHASES = {
    "UI": "UI_INTERACT",
    "LLM_REQ": "LLM_REQUEST",
    "LLM_RES": "LLM_RESPONSE",
    "DB": "DB_PERSIST",
    "SYS": "SYS_FLOW"
}


# ==========================================
# 2. 核心日志组件实现
# ==========================================

class GlobalLogger:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(GlobalLogger, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized: return
        if not os.path.exists(LOG_DIR): os.makedirs(LOG_DIR)

        self.formatter = logging.Formatter(
            "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        self._initialized = True

    def _create_logger(self, module_name):
        logger = logging.getLogger(module_name)
        if logger.handlers: return logger
        logger.setLevel(logging.DEBUG)

        # 控制台
        console_h = logging.StreamHandler(sys.stdout)
        console_h.setLevel(logging.INFO)
        console_h.setFormatter(self.formatter)
        logger.addHandler(console_h)

        # 全量文件
        all_file_h = RotatingFileHandler(
            os.path.join(LOG_DIR, LOG_FILE),
            maxBytes=MAX_LOG_SIZE, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
        all_file_h.setFormatter(self.formatter)
        logger.addHandler(all_file_h)

        # 错误文件
        err_file_h = RotatingFileHandler(
            os.path.join(LOG_DIR, ERROR_LOG_FILE),
            maxBytes=MAX_LOG_SIZE, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
        err_file_h.setLevel(logging.ERROR)
        err_file_h.setFormatter(self.formatter)
        logger.addHandler(err_file_h)

        return logger


class AuditLogger:
    """
    封装类，用于提供 audit 接口，避免与 logging.log 冲突
    """

    def __init__(self, name):
        self._logger = _manager._create_logger(name)

    def audit(self, phase_key, message, data=None):
        """标准化审计方法"""
        phase = PHASES.get(phase_key, "GENERAL")
        detail = ""
        if data:
            if isinstance(data, (dict, list)):
                detail = f" >> DATA: {json.dumps(data, ensure_ascii=False, indent=2)}"
            else:
                detail = f" >> DATA: {str(data)}"
        self._logger.info(f"| {phase:^12} | {message}{detail}")

    def error(self, phase_key, message, error_obj=None):
        """报错记录"""
        phase = PHASES.get(phase_key, "GENERAL")
        err_msg = f"| {phase:^12} | ❌ ERROR: {message}"
        if error_obj:
            err_msg += f" | TRACE: {str(error_obj)}"
        self._logger.error(err_msg)

    def info(self, msg):
        self._logger.info(msg)

    def debug(self, msg):
        self._logger.debug(msg)


# ==========================================
# 3. 外部调用接口
# ==========================================

_manager = GlobalLogger()


def get_logger(name):
    """获取带 audit 接口的标准化日志器"""
    return AuditLogger(name)


def log_json(logger, level, message, data):
    # 此处逻辑已整合入 audit 方法中
    pass