import sys
import os
import PySide6
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtCore import QUrl

# 强制修复环境路径
dirname = os.path.dirname(PySide6.__file__)
os.environ["QT_PLUGIN_PATH"] = os.path.join(dirname, "plugins")
os.environ["QML2_IMPORT_PATH"] = os.path.join(dirname, "qml")


def debug_qml():
    app = QApplication(sys.argv)
    view = QQuickView()

    # 获取 a.qml 绝对路径
    qml_file = os.path.join(os.path.dirname(__file__), "a.qml")
    print(f"🔍 正在尝试加载: {qml_file}")

    view.setSource(QUrl.fromLocalFile(qml_file))

    # 状态检查
    if view.status() == QQuickView.Error:
        print("\n❌ QML 语法错误诊断报告：")
        for error in view.errors():
            print(f"📍 [第 {error.line()} 行]: {error.toString()}")
    elif view.status() == QQuickView.Ready:
        print("\n✅ QML 加载成功！说明语法没问题，是之前的信号绑定或路径逻辑有误。")
        view.show()
        sys.exit(app.exec())
    else:
        print(f"\n⚠️ 未知状态: {view.status()}")


if __name__ == "__main__":
    debug_qml()