import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Dialog {
    id: root
    title: "新建营养评估"
    x: (parent.width - width) / 2
    y: (parent.height - height) / 2
    width: 400
    modal: true
    standardButtons: Dialog.Ok | Dialog.Cancel

    // 定义信号
    signal assessmentCreated(int assessmentId, string patientName)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 15

        Label { text: "请输入患者基本信息以开始评估：" }

        TextField {
            id: nameField
            placeholderText: "患者姓名"
            Layout.fillWidth: true
            selectByMouse: true
        }

        TextField {
            id: mrnField
            placeholderText: "病历号/住院号 (MRN)"
            Layout.fillWidth: true
            selectByMouse: true
        }

        TextField {
            id: bedField
            placeholderText: "床号"
            Layout.fillWidth: true
            selectByMouse: true
        }
    }

    onAccepted: {
        // 简单模拟创建逻辑
        var tempId = Math.floor(Math.random() * 1000) + 1
        var pName = nameField.text || "未命名患者"

        console.log("创建新评估:", pName)
        root.assessmentCreated(tempId, pName)

        // 清空输入框以便下次使用
        nameField.text = ""
        mrnField.text = ""
        bedField.text = ""
    }
}
