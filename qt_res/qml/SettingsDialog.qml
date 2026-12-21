import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Dialog {
    id: root
    title: "系统设置"
    x: (parent.width - width) / 2
    y: (parent.height - height) / 2
    width: 600
    height: 400
    modal: true
    standardButtons: Dialog.Ok | Dialog.Cancel

    signal settingsSaved()

    TabBar {
        id: bar
        width: parent.width
        TabButton { text: "常规" }
        TabButton { text: "大模型配置" }
        TabButton { text: "评分标准" }
    }

    StackLayout {
        width: parent.width
        anchors.top: bar.bottom
        anchors.bottom: parent.bottom
        currentIndex: bar.currentIndex

        // 常规设置
        Item {
            ColumnLayout {
                anchors.centerIn: parent
                CheckBox { text: "启用自动保存" }
                CheckBox { text: "启用深色模式" }
            }
        }

        // LLM设置
        Item {
            ColumnLayout {
                anchors.centerIn: parent
                TextField { placeholderText: "API Key"; Layout.preferredWidth: 300 }
                TextField { placeholderText: "API URL"; Layout.preferredWidth: 300 }
            }
        }

        // 评分设置
        Item {
            Label { text: "评分阈值配置 (开发中)"; anchors.centerIn: parent }
        }
    }

    onAccepted: root.settingsSaved()
}
