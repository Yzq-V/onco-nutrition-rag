import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

RowLayout {
    id: root
    Layout.fillWidth: true

    property string text: ""
    property bool checked: false
    // [修复] 删除 signal checkedChanged(bool checked)

    
    // 样式属性副本
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color accentColor: "#e74c3c"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color borderColor: "#bdc3c7"

    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font boldFont: Qt.font({family: "Microsoft YaHei", pointSize: 10, weight: Font.Bold})


    CheckBox {
        id: cb
        text: root.text
        checked: root.checked
        font: normalFont
        onCheckedChanged: {
            // 更新父组件属性，自动触发信号
            if (root.checked !== checked) {
                root.checked = checked
            }
        }
    }
}
