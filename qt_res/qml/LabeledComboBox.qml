import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ColumnLayout {
    id: root
    Layout.fillWidth: true
    spacing: 5

    property string label: ""
    property var model: []
    property int currentIndex: 0

    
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

    ComboBox {
        id: comboBox
        Layout.fillWidth: true
        model: root.model
        currentIndex: root.currentIndex

        onCurrentIndexChanged: {
            root.currentIndex = currentIndex
        }
    }
}
