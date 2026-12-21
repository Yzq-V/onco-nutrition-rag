import QtQuick 2.15
import QtQuick.Controls 2.15

Dialog {
    id: root
    title: "帮助与支持"
    x: (parent.width - width) / 2
    y: (parent.height - height) / 2
    width: 400
    height: 300
    modal: true
    standardButtons: Dialog.Close

    signal helpRequested()

    Column {
        anchors.centerIn: parent
        spacing: 20

        Label { 
            text: "医疗营养评估系统 v1.0" 
            font.bold: true
            font.pixelSize: 18
            anchors.horizontalCenter: parent.horizontalCenter
        }

        Label {
            text: "操作指南：\n1. 点击'新建评估'开始\n2. 切换标签页进行输入\n3. 使用AI对话辅助采集信息"
            width: parent.width * 0.8
            wrapMode: Text.WordWrap
        }

        Button {
            text: "查看在线文档"
            anchors.horizontalCenter: parent.horizontalCenter
            onClicked: root.helpRequested()
        }
    }
}
