import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ColumnLayout {
    id: root
    Layout.fillWidth: true
    spacing: 5

    property string label: ""
    property string placeholder: ""
    property var validator: null
    property real value: 0

    
    // 样式属性副本 (确保组件独立可用)
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color cardColor: "white"
    readonly property color borderColor: "#bdc3c7"
    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})


    Label {
        text: root.label
        font: normalFont
        color: primaryColor
    }

    TextField {
        id: textField
        Layout.fillWidth: true
        placeholderText: root.placeholder
        validator: root.validator
        text: root.value > 0 ? root.value.toString() : ""
        selectByMouse: true
        background: Rectangle {
            implicitHeight: 40
            color: "white"
            border.color: parent.activeFocus ? secondaryColor : borderColor
            border.width: parent.activeFocus ? 2 : 1
            radius: 4
        }

        onTextChanged: {
            var val = parseFloat(text)
            if (!isNaN(val) && val !== root.value) {
                root.value = val
            } else if (text === "") {
                root.value = 0
            }
        }

        // 当外部 value 变化时更新显示
        Connections {
            target: root
            function onValueChanged() {
                if (root.value === 0 && textField.text === "") return
                if (Math.abs(parseFloat(textField.text) - root.value) > 0.01) {
                    textField.text = root.value > 0 ? root.value.toString() : ""
                }
            }
        }
    }
}
