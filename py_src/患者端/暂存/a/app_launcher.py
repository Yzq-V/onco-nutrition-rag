import sys
import os
import PySide6
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtCore import QUrl, QObject

# 强制设置环境路径，防止因找不到 Qt 模块导致的加载失败
dirname = os.path.dirname(PySide6.__file__)
os.environ["QT_PLUGIN_PATH"] = os.path.join(dirname, "plugins")
os.environ["QML2_IMPORT_PATH"] = os.path.join(dirname, "qml")

# 导入核心逻辑模块
from controller import PatientFlowController


class PatientModuleLauncher:
    """
    患者端模块启动器：负责组装各组件、捕获 QML 错误并维护信号链路
    """

    def __init__(self, db_session, api_key):
        self.db_session = db_session
        self.api_key = api_key
        self.view = QQuickView()
        self.controller = None

    def initialize_controller(self):
        """初始化控制器并注入 QML 上下文"""
        self.controller = PatientFlowController(self.db_session, self.api_key)
        # 允许 QML 通过 "backend" 对象访问 Python 方法 [cite: 1]
        self.view.rootContext().setContextProperty("backend", self.controller)

    def launch(self, patient_id: int, visit_id: int, qml_path: str = "a.qml"):
        """
        启动界面并加载会话
        """
        if not self.controller:
            self.initialize_controller()

        # 获取 QML 文件的绝对路径
        current_dir = os.path.dirname(os.path.abspath(__file__))
        full_qml_path = os.path.join(current_dir, qml_path)

        # 1. 设置 QML 源码
        self.view.setSource(QUrl.fromLocalFile(full_qml_path))

        # 2. [方案 B] 捕获并打印具体的 QML 错误日志
        if self.view.status() == 3:  # QQuickView.Error
            print(f"❌ QML 加载严重错误！文件路径: {full_qml_path}")
            for error in self.view.errors():
                print(f"   ➤ 错误详情: {error.toString()}")
            return

        root_obj = self.view.rootObject()
        if not root_obj:
            print("❌ 错误: QML 根对象为空，请检查文件内容是否有效。")
            return

        # 3. 信号绑定逻辑
        # 绑定指令下发信号 [cite: 1]
        self.controller.instructionSignal.connect(root_obj.executeInstruction)

        # 绑定用户输入提交信号 [cite: 16]
        root_obj.submitToPython.connect(self.controller.handle_user_input)

        # 绑定选项卡提交信号 [cite: 26]
        if hasattr(root_obj, "tabDataSubmitted"):
            root_obj.tabDataSubmitted.connect(self.controller.handle_tab_submit)

        # 4. 切换患者上下文并启动问诊逻辑 [cite: 1]
        self.controller.switch_patient_session(patient_id, visit_id)

        # 5. 显示窗口配置
        self.view.setResizeMode(QQuickView.SizeRootObjectToView)
        self.view.setTitle(f"营养评估 - 患者端 (ID: {patient_id})")
        self.view.show()


def main():
    """主启动函数"""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from models import Base

    # 模拟环境配置
    DB_FILE = "medical_nutrition.db"
    engine = create_engine(f"sqlite:///{DB_FILE}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    app = QApplication(sys.argv)

    # 替换为您的真实 DeepSeek API Key
    API_KEY = "YOUR_DEEPSEEK_API_KEY"

    launcher = PatientModuleLauncher(db, API_KEY)
    # 假设加载患者 1，就诊 1
    launcher.launch(1, 1)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()