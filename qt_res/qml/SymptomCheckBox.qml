import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: 100
    height: 100
    Layout.alignment: Qt.AlignHCenter

    property string text: ""
    property string iconSource: ""

    // [修改点1] 只保留属性定义，删除手动定义的 signal checkedChanged(...)
    property bool checked: false

    // 样式属性副本
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color cardColor: "white"
    readonly property color borderColor: "#bdc3c7"
    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font smallFont: Qt.font({family: "Microsoft YaHei", pointSize: 9})

    color: root.checked ? "#e3f2fd" : "white"
    border.color: root.checked ? secondaryColor : borderColor
    border.width: root.checked ? 2 : 1
    radius: 8

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 5

        Image {
            source: root.iconSource
            width: 32
            height: 32
            Layout.alignment: Qt.AlignHCenter
            fillMode: Image.PreserveAspectFit
            opacity: 0.8
        }

        Label {
            text: root.text
            font: smallFont
            color: primaryColor
            horizontalAlignment: Text.AlignHCenter
            Layout.fillWidth: true
            elide: Text.ElideRight
        }

        CheckBox {
            checked: root.checked
            onCheckedChanged: {
                // [修改点2] 只需更新属性，QML会自动发出信号
                root.checked = checked
            }
            Layout.alignment: Qt.AlignHCenter
            scale: 0.8
        }
    }

    MouseArea {
        anchors.fill: parent
        onClicked: {
            // [修改点3] 点击取反即可，无需手动 emit signal
            root.checked = !root.checked
        }
    }
}