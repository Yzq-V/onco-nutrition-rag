import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Dialog {
    id: root
    title: "系统消息"
    x: (parent.width - width) / 2
    y: (parent.height - height) / 2
    width: 320
    modal: true
    standardButtons: Dialog.Ok

    // Main.qml 中使用了这两个自定义属性
    property string text: ""
    property color color: "#3498db"

    RowLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 15

        // 左侧颜色条
        Rectangle {
            Layout.fillHeight: true
            width: 6
            color: root.color
            radius: 3
        }

        // 消息文本
        Label {
            text: root.text
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            font.pixelSize: 14
        }
    }
}
