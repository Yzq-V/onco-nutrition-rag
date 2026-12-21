import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    default property alias content: contentContainer.data
    property string title: ""
    property string iconSource: ""

    Layout.fillWidth: true
    implicitHeight: contentLayout.implicitHeight + 30
    color: "white"
    radius: 8
    border.color: borderColor
    border.width: 1

    
    // 样式属性副本 (确保组件独立可用)
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color cardColor: "white"
    readonly property color borderColor: "#bdc3c7"
    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})


    ColumnLayout {
        id: contentLayout
        anchors.fill: parent
        anchors.margins: 15
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Image {
                source: root.iconSource
                width: 20
                height: 20
                visible: root.iconSource !== ""
                fillMode: Image.PreserveAspectFit
            }

            Label {
                text: root.title
                font: titleFont
                color: primaryColor
                Layout.fillWidth: true
            }
        }

        Rectangle { 
            Layout.fillWidth: true; height: 1; color: "#f0f0f0" 
        }

        ColumnLayout {
            id: contentContainer
            Layout.fillWidth: true
            spacing: 10
        }
    }
}
