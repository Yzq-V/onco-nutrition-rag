"""
医疗营养评估系统 - 主入口文件
环境初始化和启动入口
"""
import os
import sys
import traceback
from pathlib import Path


def main():
    """
    主函数：环境初始化入口
    参考Umi-OCR main.py的设计思路，精简为3个核心功能
    """
    try:
        print("医疗营养评估系统 - 启动初始化")

        # 1. 切换工作目录到项目根目录（避免路径混乱）
        change_working_directory()

        # 2. 初始化日志系统（确保启动阶段报错可记录）
        init_logging_system()

        # 3. 加载配置 + 调用run.py启动业务
        start_application()

    except Exception as e:
        print(f"启动失败: {e}")
        traceback.print_exc()
        sys.exit(1)


def change_working_directory():
    """切换工作目录到项目根目录"""
    try:
        # 获取当前脚本所在目录
        if getattr(sys, 'frozen', False):
            # 如果是打包后的可执行文件
            script_dir = os.path.dirname(sys.executable)
        else:
            # 如果是源代码运行
            script_dir = os.path.dirname(os.path.abspath(__file__))

        # 切换到项目根目录（假设main.py在项目根目录）
        os.chdir(script_dir)
        print(f"工作目录: {os.getcwd()}")

    except Exception as e:
        print(f"切换工作目录失败: {e}")
        raise


def init_logging_system():
    """初始化日志系统"""
    try:
        # 创建logs目录
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)

        # 导入日志工具并初始化
        sys.path.insert(0, str(Path(__file__).parent))
        from py_src.utils.logger import LoggerManager

        logger_manager = LoggerManager()
        logger_manager.setup_logging()

        print("日志系统初始化完成")

    except Exception as e:
        print(f"初始化日志系统失败: {e}")
        # 即使日志系统初始化失败，也继续启动（使用控制台输出）
        pass


def start_application():
    """启动应用程序"""
    try:
        # 将项目根目录添加到Python路径
        project_root = Path(__file__).parent
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))

        # 加载配置文件
        load_configuration()

        # 启动应用程序
        from run import run
        print("正在启动应用程序...")
        run()

    except ImportError as e:
        print(f"导入模块失败: {e}")
        print("请确保所有依赖包已安装")
        print("运行: pip install -r requirements.txt")
        raise
    except Exception as e:
        print(f"启动应用程序失败: {e}")
        raise


def load_configuration():
    """加载配置文件"""
    try:
        from py_src.utils.config_loader import get_config

        # 配置文件路径
        config_file = Path("config") / "config.json"

        # 如果配置文件不存在，创建默认配置
        if not config_file.exists():
            print(f"配置文件不存在，创建默认配置: {config_file}")
            config_dir = config_file.parent
            config_dir.mkdir(exist_ok=True)

            # 创建默认配置文件
            create_default_config(config_file)

        # 加载配置
        config = get_config(str(config_file))

        # 验证配置
        validation = config.validate_config()
        if not validation['valid']:
            print("配置验证失败:")
            for error in validation['errors']:
                print(f"  - {error}")
            for warning in validation['warnings']:
                print(f"  - 警告: {warning}")

        print("配置文件加载完成")

        # 导出配置到环境变量
        config.export_to_env()

    except Exception as e:
        print(f"加载配置文件失败: {e}")
        # 即使配置加载失败，也继续启动（使用默认配置）
        pass


def create_default_config(config_file):
    """创建默认配置文件"""
    import json

    default_config = {
        "database": {
            "path": "db/medical_nutrition.db",
            "init_script": "db/init_db.sql",
            "backup_enabled": True,
            "backup_dir": "db/backups",
            "backup_interval_days": 7
        },
        "deepseek": {
            "api_key": "",
            "api_url": "https://api.deepseek.com/v1/chat/completions",
            "model": "deepseek-chat",
            "temperature": 0.7,
            "max_tokens": 1000,
            "timeout": 30,
            "retry_times": 3
        },
        "application": {
            "name": "医疗营养评估系统",
            "version": "1.0.0",
            "language": "zh-CN",
            "theme": "light",
            "font_size": 12,
            "auto_save": True,
            "auto_save_interval": 300
        },
        "logging": {
            "level": "INFO",
            "max_file_size_mb": 10,
            "backup_count": 7,
            "log_dir": "logs"
        }
    }

    with open(config_file, 'w', encoding='utf-8') as f:
        json.dump(default_config, f, ensure_ascii=False, indent=2)


def check_dependencies():
    """检查依赖包"""
    try:
        import PySide6
        import sqlite3
        import requests
        print("核心依赖包检查通过")
        return True
    except ImportError as e:
        print(f"缺少依赖包: {e}")
        print("请安装以下包:")
        print("  pip install PySide6 requests")
        return False


if __name__ == "__main__":
    # 检查依赖
    if check_dependencies():
        # 启动主函数
        main()
    else:
        sys.exit(1)