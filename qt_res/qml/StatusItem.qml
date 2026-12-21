import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    Layout.fillWidth: true
    implicitHeight: layout.implicitHeight

    property string label: ""
    property string value: ""
    property string icon: ""
    property color color: "#2c3e50"

    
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


    RowLayout {
        id: layout
        width: parent.width
        spacing: 10

        Rectangle {
            width: 30
            height: 30
            radius: 15
            color: root.color

            Image {
                source: root.icon
                width: 16
                height: 16
                anchors.centerIn: parent
                fillMode: Image.PreserveAspectFit
            }
        }

        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true

            Label {
                text: root.label
                font: normalFont
                color: "#7f8c8d"
                Layout.fillWidth: true
            }

            Label {
                text: root.value
                font: Qt.font({ family: "Microsoft YaHei", pointSize: 12, weight: Font.Bold })
                color: primaryColor
                Layout.fillWidth: true
            }
        }
    }
}
