
"""
医疗营养评估系统 - 业务启动主入口
"""
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
# [关键修复] 导入 Style
from PySide6.QtQuickControls2 import QQuickStyle

from py_src.utils.logger import get_logger
from py_src.utils.config_loader import get_config
from db.db_utils import get_db
from py_src.qt_connectors.patient_connector import PatientConnector
from py_src.qt_connectors.doctor_connector import DoctorConnector
from py_src.qt_connectors.llm_connector import LLMConnector

logger = get_logger(__name__)

def run():
    try:
        logger.info("医疗营养评估系统启动")
        init_database()
        app = create_qt_application()
        engine = create_qml_engine()
        register_qml_types(engine)
        load_main_interface(engine)

        if not engine.rootObjects():
            sys.exit(1)
        sys.exit(app.exec())
    except Exception as e:
        logger.error(f"启动失败: {e}", exc_info=True)
        sys.exit(1)

def init_database():
    try:
        get_db()
    except Exception as e:
        logger.error(f"数据库初始化失败: {e}")

def create_qt_application():
    # [关键修复] 使用 Basic 风格，完美支持自定义背景和边框
    # 解决 "The current style does not support customization" 报错
    QQuickStyle.setStyle("Basic")

    app = QGuiApplication(sys.argv)
    app.setApplicationName("医疗营养评估系统")

    # 尝试加载图标
    icon_path = Path("qt_res") / "icons" / "app_icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    return app

def create_qml_engine():
    engine = QQmlApplicationEngine()
    qml_import_path = Path(__file__).parent / "qt_res" / "qml"
    engine.addImportPath(str(qml_import_path))
    engine.addImportPath(str(qml_import_path.parent))
    return engine

def register_qml_types(engine):
    config = get_config()
    context = engine.rootContext()
    context.setContextProperty("patientConnector", PatientConnector())
    context.setContextProperty("doctorConnector", DoctorConnector())
    context.setContextProperty("llmConnector", LLMConnector())
    context.setContextProperty("appConfig", config.get_all())
    context.setContextProperty("dbUtils", get_db())

def load_main_interface(engine):
    main_qml_path = Path("qt_res") / "qml" / "Main.qml"
    if not main_qml_path.exists():
        main_qml_path = Path(__file__).parent / "qt_res" / "qml" / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(main_qml_path)))

if __name__ == "__main__":
    run()
