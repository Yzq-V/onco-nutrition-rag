import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    Layout.fillWidth: true
    implicitHeight: layout.implicitHeight

    property bool isAI: false
    property string message: ""
    property string timestamp: ""

    
    // 样式属性副本
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color aiColor: "#27ae60"
    readonly property color userColor: "#3498db"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color cardColor: "white"

    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font messageFont: Qt.font({family: "Microsoft YaHei", pointSize: 11})


    ColumnLayout {
        id: layout
        width: parent.width
        spacing: 5

        // 消息气泡
        Rectangle {
            Layout.alignment: root.isAI ? Qt.AlignLeft : Qt.AlignRight
            Layout.preferredWidth: Math.min(implicitWidth, root.width - 50)
            Layout.maximumWidth: root.width - 50

            implicitWidth: messageText.implicitWidth + 24
            implicitHeight: messageText.implicitHeight + 24

            radius: 15
            // 区分左右气泡颜色
            color: root.isAI ? aiColor : userColor

            // 气泡小尖角 (可选，这里暂时省略)

            Text {
                id: messageText
                text: root.message
                font: messageFont
                color: "white"
                wrapMode: Text.Wrap
                anchors.centerIn: parent
                width: parent.width - 24
            }
        }

        // 时间戳
        RowLayout {
            Layout.alignment: root.isAI ? Qt.AlignLeft : Qt.AlignRight
            spacing: 5
            opacity: 0.7

            Label {
                text: (root.isAI ? "AI助手" : "我") + " · " + root.timestamp
                font: Qt.font({family: "Microsoft YaHei", pointSize: 9})
                color: "#7f8c8d"
            }
        }
    }
}
