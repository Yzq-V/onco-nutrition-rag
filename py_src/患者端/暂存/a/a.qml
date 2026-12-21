import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    width: 400
    height: 600
    color: "#F5F7FA"

    // ==========================================
    // 信号定义
    // ==========================================
    signal submitToPython(string message)
    signal tabDataSubmitted(string jsonData)

    // ==========================================
    // 后端指令解析逻辑
    // ==========================================
    function executeInstruction(jsonString) {
        var cmd = JSON.parse(jsonString);

        if (cmd.text) {
            chatModel.append({
                "sender": "AI",
                "content": cmd.text,
                "isUser": false
            });
            chatList.positionViewAtEnd();
        }

        if (cmd.mode === 1) {
            popupLoader.sourceComponent = multiSelectComponent;
            popupLoader.item.setup(cmd.title, cmd.options, cmd.category);
            popupLoader.item.open();
        }
    }

    // ==========================================
    // UI 布局
    // ==========================================

    Rectangle {
        id: header
        width: parent.width
        height: 50
        color: "#4A90E2"
        z: 10
        Text {
            anchors.centerIn: parent
            text: "智能营养评估助理"
            color: "white"
            font.pixelSize: 18
            font.bold: true
        }
    }

    ListView {
        id: chatList
        anchors.top: header.bottom
        anchors.bottom: inputArea.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 10   // 修正：将 margins 挂载到 anchors 上
        spacing: 10
        clip: true
        model: ListModel { id: chatModel }

        delegate: RowLayout {
            width: chatList.width - 20
            layoutDirection: model.isUser ? Qt.RightToLeft : Qt.LeftToRight

            Rectangle {
                Layout.maximumWidth: parent.width * 0.7
                implicitWidth: msgText.implicitWidth + 20
                implicitHeight: msgText.implicitHeight + 20
                radius: 10
                color: model.isUser ? "#4A90E2" : "white"
                border.color: "#E0E0E0"

                Text {
                    id: msgText
                    text: model.content
                    width: Math.min(implicitWidth, chatList.width * 0.6)
                    wrapMode: Text.WordWrap
                    color: model.isUser ? "white" : "#333333"
                    padding: 10
                }
            }
        }
    }

    Rectangle {
        id: inputArea
        width: parent.width
        height: 60
        anchors.bottom: parent.bottom
        color: "white"
        border.color: "#E0E0E0"

        RowLayout {
            anchors.fill: parent
            anchors.margins: 10
            TextField {
                id: inputField
                Layout.fillWidth: true
                placeholderText: "输入您的情况..."
                onAccepted: sendBtn.clicked()
            }
            Button {
                id: sendBtn
                text: "发送"
                onClicked: {
                    if (inputField.text.trim() !== "") {
                        chatModel.append({
                            "sender": "User",
                            "content": inputField.text,
                            "isUser": true
                        });
                        root.submitToPython(inputField.text);
                        inputField.text = "";
                        chatList.positionViewAtEnd();
                    }
                }
            }
        }
    }

    Loader { id: popupLoader; anchors.fill: parent }

    Component {
        id: multiSelectComponent
        Popup {
            id: diagPopup
            x: (root.width - width) / 2
            y: (root.height - height) / 2
            width: 320
            height: 400
            modal: true
            focus: true
            closePolicy: Popup.NoAutoClose

            property string category: ""
            property var selectedData: ({})

            function setup(title, options, cat) {
                popupTitle.text = title;
                category = cat;
                optionModel.clear();
                for (var i = 0; i < options.length; i++) {
                    optionModel.append(options[i]);
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 15

                Text {
                    id: popupTitle
                    font.bold: true
                    font.pixelSize: 16
                    Layout.alignment: Qt.AlignHCenter
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: ListModel { id: optionModel }
                    delegate: CheckBox {
                        text: model.label
                        onCheckedChanged: {
                            diagPopup.selectedData[model.field] = checked;
                        }
                    }
                }

                Button {
                    text: "提交勾选"
                    Layout.fillWidth: true
                    onClicked: {
                        root.tabDataSubmitted(JSON.stringify(diagPopup.selectedData));
                        diagPopup.close();
                    }
                }
            }
        }
    }
}