import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Dialog {
    id: root
    title: "打开已有评估"
    x: (parent.width - width) / 2
    y: (parent.height - height) / 2
    width: 500
    height: 400
    modal: true
    standardButtons: Dialog.Cancel

    // 定义信号，供Main.qml调用
    signal assessmentSelected(int assessmentId, string patientName)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 10

        Label { 
            text: "最近评估记录" 
            font.bold: true
            font.pixelSize: 14
        }

        // 模拟列表数据
        ListView {
            id: listView
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: ListModel {
                ListElement { name: "张三"; date: "2024-01-12"; pid: 1; status: "completed" }
                ListElement { name: "李四"; date: "2024-01-13"; pid: 2; status: "draft" }
                ListElement { name: "王五"; date: "2024-01-13"; pid: 3; status: "ai_interview_done" }
            }

            delegate: ItemDelegate {
                width: parent.width
                height: 50

                contentItem: RowLayout {
                    spacing: 10
                    Text { text: model.name; font.bold: true; Layout.preferredWidth: 80 }
                    Text { text: model.date; color: "gray"; Layout.preferredWidth: 100 }
                    Text { 
                        text: model.status === "completed" ? "已完成" : "进行中"
                        color: model.status === "completed" ? "green" : "orange" 
                    }
                }

                onClicked: {
                    // 触发信号
                    root.assessmentSelected(model.pid, model.name)
                    root.close()
                }
            }
        }
    }
}
