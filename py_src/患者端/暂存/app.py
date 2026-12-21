import sys
import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QUrl, QObject, QTimer
import PySide6

# ==========================================
# 1. 环境配置
# ==========================================
dirname = os.path.dirname(PySide6.__file__)
os.environ["QT_PLUGIN_PATH"] = os.path.join(dirname, "plugins")
os.environ["QML2_IMPORT_PATH"] = os.path.join(dirname, "qml")

# 引入业务控制器
from controller1 import PatientFlowController
from controll2 import DoctorController
from models import Base, SystemState


# ==========================================
# 2. 患者端封装 (View Wrapper)
# ==========================================
class PatientWindowWrapper:
    """
    封装患者端视图逻辑，相当于原来的 app_launcher.py
    """

    def __init__(self, db_session, api_key):
        self.view = QQuickView()
        self.controller = PatientFlowController(db_session, api_key)

        # 注入上下文
        self.view.rootContext().setContextProperty("backend", self.controller)

        # 加载界面
        current_dir = os.path.dirname(os.path.abspath(__file__))
        qml_path = os.path.join(current_dir, "a.qml")
        self.view.setSource(QUrl.fromLocalFile(qml_path))

        # 错误检查
        if self.view.status() == QQuickView.Error:
            print("❌ [患者端] QML 加载失败:")
            for err in self.view.errors():
                print(f"   {err.toString()}")

        # 信号绑定
        root = self.view.rootObject()
        if root:
            self.controller.instructionSignal.connect(root.executeInstruction)
            root.submitToPython.connect(self.controller.handle_user_input)
            if hasattr(root, "tabDataSubmitted"):
                root.tabDataSubmitted.connect(self.controller.handle_tab_submit)

        # 初始化显示
        self.view.setResizeMode(QQuickView.SizeRootObjectToView)
        self.view.setTitle("患者终端 - 等待就诊...")
        self.view.show()

        # 启动监听模式 (不传 ID，让 Controller 的心跳去读数据库)
        # 延时一点点发送提示，确保界面 ready
        QTimer.singleShot(1000, lambda: self.controller.notify_ui("正在等待医生呼叫..."))


# ==========================================
# 3. 医生端封装 (Engine Wrapper)
# ==========================================
class DoctorWindowWrapper:
    """
    封装医生端引擎逻辑，相当于原来的 doctor_launcher.py
    """

    def __init__(self, db_session):
        self.engine = QQmlApplicationEngine()
        self.controller = DoctorController(db_session)

        # 注入上下文
        self.engine.rootContext().setContextProperty("backend", self.controller)

        # 加载界面
        current_dir = os.path.dirname(os.path.abspath(__file__))
        qml_path = os.path.join(current_dir, "b.qml")
        self.engine.load(QUrl.fromLocalFile(qml_path))

        if not self.engine.rootObjects():
            print("❌ [医生端] QML 加载失败 (Invalid Root)")


# ==========================================
# 4. 主程序入口
# ==========================================
def main():
    print("🚀 正在启动 智能医疗协同系统 (双端集成版)...")

    # --- A. 数据库初始化 ---
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    DB_FILE = "medical_nutrition.db"
    engine_db = create_engine(f"sqlite:///{DB_FILE}")  # check_same_thread=False 允许跨线程使用(小心)
    Base.metadata.create_all(engine_db)

    # 创建 Session 工厂
    Session = sessionmaker(bind=engine_db)

    # 确保 SystemState 存在 (指挥棒)
    try:
        tmp_db = Session()
        state = tmp_db.query(SystemState).filter_by(key="active_patient_id").first()
        if not state:
            print("⚙️ 初始化系统指挥棒...")
            tmp_db.add(SystemState(key="active_patient_id", value="1"))
            tmp_db.commit()
        tmp_db.close()
    except Exception as e:
        print(f"⚠️ 数据库初始化警告: {e}")

    # --- B. 启动 Qt 应用 ---
    app = QApplication(sys.argv)

    # API KEY
    API_KEY = "YOUR_DEEPSEEK_API_KEY"

    # --- C. 启动双端 (使用独立的 DB Session) ---

    # 1. 启动医生端 (Master)
    # 医生端通常比较重，给它一个独立的 Session
    doc_session = Session()
    doctor_app = DoctorWindowWrapper(doc_session)
    print("✅ 医生工作台已就绪")

    # 2. 启动患者端 (Slave)
    # 患者端在另一个窗口，给它另一个独立的 Session (防止 SQLAlchemy 线程冲突)
    pat_session = Session()
    patient_app = PatientWindowWrapper(pat_session, API_KEY)
    print("✅ 患者终端已就绪 (监听模式)")

    # --- D. 进入事件循环 ---
    sys.exit(app.exec())


if __name__ == "__main__":
    main()