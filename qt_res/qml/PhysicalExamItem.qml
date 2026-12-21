import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

RowLayout {
    id: root
    Layout.fillWidth: true
    spacing: 20

    property string label: ""
    property string value: "none" // none, mild, severe
    // [修复] 删除 signal valueChanged(string value)

    
    // 样式属性副本
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color accentColor: "#e74c3c"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color borderColor: "#bdc3c7"

    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font boldFont: Qt.font({family: "Microsoft YaHei", pointSize: 10, weight: Font.Bold})


    Label {
        text: root.label
        font: normalFont
        color: primaryColor
        Layout.preferredWidth: 200
        elide: Text.ElideRight
    }

    RadioButton {
        text: "无/正常"
        checked: root.value === "none"
        onClicked: root.value = "none"
    }

    RadioButton {
        text: "轻中度"
        checked: root.value === "mild"
        onClicked: root.value = "mild"
    }

    RadioButton {
        text: "重度"
        checked: root.value === "severe"
        onClicked: root.value = "severe"
    }

    Item { Layout.fillWidth: true }
}
