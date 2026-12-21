"""
日志工具 - 复刻Umi-OCR的日志系统核心逻辑
"""
import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional
from pathlib import Path


class ColoredFormatter(logging.Formatter):
    """彩色日志格式化器"""

    # 颜色代码
    COLORS = {
        'DEBUG': '\033[0;36m',  # 青色
        'INFO': '\033[0;32m',  # 绿色
        'WARNING': '\033[1;33m',  # 黄色
        'ERROR': '\033[1;31m',  # 红色
        'CRITICAL': '\033[1;41m',  # 红底白字
        'RESET': '\033[0m'  # 重置
    }

    def format(self, record):
        """格式化日志记录"""
        # 保存原始级别名
        original_levelname = record.levelname

        # 添加颜色
        if record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{self.COLORS['RESET']}"

        # 调用父类格式化
        result = super().format(record)

        # 恢复原始级别名
        record.levelname = original_levelname

        return result


class LoggerManager:
    """日志管理器"""

    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self.log_dir = None
            self.log_file = None
            self.setup_logging()
            self._initialized = True

    def setup_logging(self, log_dir: str = None):
        """
        设置日志系统

        Args:
            log_dir: 日志目录，如果为None则使用默认路径
        """
        try:
            # 确定日志目录
            if log_dir is None:
                # 默认日志目录：项目根目录下的logs目录
                base_dir = Path(__file__).parent.parent.parent
                log_dir = str(base_dir / "logs")

            self.log_dir = log_dir

            # 创建日志目录
            os.makedirs(log_dir, exist_ok=True)

            # 生成日志文件名（按日期）
            date_str = datetime.now().strftime('%Y-%m-%d')
            log_file = f"medical_nutrition_{date_str}.log"
            self.log_file = os.path.join(log_dir, log_file)

            # 配置根日志记录器
            root_logger = logging.getLogger()
            root_logger.setLevel(logging.DEBUG)

            # 移除现有的处理器
            for handler in root_logger.handlers[:]:
                root_logger.removeHandler(handler)

            # 控制台处理器
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)

            console_formatter = ColoredFormatter(
                fmt='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
                datefmt='%H:%M:%S'
            )
            console_handler.setFormatter(console_formatter)
            root_logger.addHandler(console_handler)

            # 文件处理器（按大小轮转）
            file_handler = RotatingFileHandler(
                filename=self.log_file,
                maxBytes=10 * 1024 * 1024,  # 10MB
                backupCount=7,  # 保留7个备份
                encoding='utf-8'
            )
            file_handler.setLevel(logging.DEBUG)

            file_formatter = logging.Formatter(
                fmt='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)

            # 捕获未处理的异常
            sys.excepthook = self._handle_exception

            logging.info(f"日志系统初始化完成，日志文件: {self.log_file}")

        except Exception as e:
            print(f"设置日志系统失败: {e}")
            sys.exit(1)

    def _handle_exception(self, exc_type, exc_value, exc_traceback):
        """处理未捕获的异常"""
        if issubclass(exc_type, KeyboardInterrupt):
            # 不记录键盘中断
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        logging.critical("未捕获的异常:", exc_info=(exc_type, exc_value, exc_traceback))

    def get_log_file_path(self) -> Optional[str]:
        """获取日志文件路径"""
        return self.log_file

    def clear_old_logs(self, days: int = 30):
        """
        清理旧的日志文件

        Args:
            days: 保留多少天内的日志
        """
        try:
            import time
            current_time = time.time()
            cutoff_time = current_time - (days * 24 * 60 * 60)

            if not os.path.exists(self.log_dir):
                return

            for filename in os.listdir(self.log_dir):
                if filename.endswith('.log'):
                    filepath = os.path.join(self.log_dir, filename)

                    # 检查文件修改时间
                    file_mtime = os.path.getmtime(filepath)

                    if file_mtime < cutoff_time:
                        os.remove(filepath)
                        logging.info(f"删除旧日志文件: {filename}")

        except Exception as e:
            logging.error(f"清理旧日志失败: {e}")


def get_logger(name: str = None) -> logging.Logger:
    """
    获取日志记录器

    Args:
        name: 日志记录器名称

    Returns:
        logging.Logger实例
    """
    # 确保日志管理器已初始化
    LoggerManager()

    if name:
        return logging.getLogger(name)
    else:
        # 获取调用者的模块名
        import inspect
        frame = inspect.currentframe().f_back
        module = inspect.getmodule(frame)
        if module:
            return logging.getLogger(module.__name__)
        else:
            return logging.getLogger()


def log_function_call(func):
    """记录函数调用的装饰器"""

    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)

        # 记录函数调用
        logger.debug(f"调用函数: {func.__name__}")

        try:
            result = func(*args, **kwargs)
            logger.debug(f"函数 {func.__name__} 执行成功")
            return result
        except Exception as e:
            logger.error(f"函数 {func.__name__} 执行失败: {e}", exc_info=True)
            raise

    return wrapper


def log_exception(message: str = ""):
    """
    记录异常的装饰器

    Args:
        message: 自定义错误消息
    """

    def decorator(func):
        def wrapper(*args, **kwargs):
            logger = get_logger(func.__module__)

            try:
                return func(*args, **kwargs)
            except Exception as e:
                error_msg = f"{message}: {str(e)}" if message else str(e)
                logger.error(f"函数 {func.__name__} 异常: {error_msg}", exc_info=True)
                raise

        return wrapper

    return decorator


# 导出常用函数
info = logging.info
debug = logging.debug
warning = logging.warning
error = logging.error
critical = logging.critical