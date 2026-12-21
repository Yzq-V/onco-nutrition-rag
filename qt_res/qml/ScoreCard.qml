import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    Layout.fillWidth: true
    height: 100
    color: "white" // 背景色 (Rectangle自带属性)
    radius: 8
    border.color: borderColor
    border.width: 1

    property string title: ""
    property string score: "0"
    property string desc: ""

    // [修复] 将原名 color 改为 scoreColor，避免与 Rectangle.color 冲突
    property color scoreColor: "#2c3e50" 

    property bool isText: false

    
    // 样式属性副本
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color accentColor: "#e74c3c"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color borderColor: "#bdc3c7"

    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font boldFont: Qt.font({family: "Microsoft YaHei", pointSize: 10, weight: Font.Bold})


    ColumnLayout {
        anchors.centerIn: parent
        spacing: 5

        Label {
            text: root.title
            font: normalFont
            color: "#7f8c8d"
            Layout.alignment: Qt.AlignHCenter
        }

        Label {
            text: root.score
            font: Qt.font({family: "Microsoft YaHei", pointSize: 24, weight: Font.Bold})

            // [修复] 使用新的属性名 scoreColor
            color: root.scoreColor 

            Layout.alignment: Qt.AlignHCenter
        }

        Label {
            text: root.desc
            font: Qt.font({family: "Microsoft YaHei", pointSize: 9})
            color: root.scoreColor
            Layout.alignment: Qt.AlignHCenter
            visible: root.desc !== ""
        }
    }
}
