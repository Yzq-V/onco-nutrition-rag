import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    visible: true
    width: 450
    height: 800
    title: "AI 智能导诊 - 患者端 (指令驱动版)"
    color: "#F5F7FA"

    // --- 信号定义：供 Python 后端调用 ---
    // 假设后端传来的指令格式：{ "text": "...", "mode": 1, "options": ["A", "B"] }
    signal submitToPython(string message)

    // --- 界面状态 ---
    property int currentMode: 0 // 0: 文本, 1: 选项卡弹窗, 2: 底部快捷键
    property var currentOptions: []

    ListModel { id: chatModel }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // 1. 聊天列表 (展示 AI 和用户的对话记录)
        ListView {
            id: chatView
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: chatModel
            clip: true
            spacing: 15
            topMargin: 20
            delegate: Rectangle {
                width: chatView.width - 40; x: 20
                height: msgText.implicitHeight + 24
                color: type === "user" ? "#E3F2FD" : "white"
                radius: 12
                Text {
                    id: msgText; text: content
                    width: parent.width - 24; anchors.centerIn: parent
                    wrapMode: Text.Wrap; font.pixelSize: 16; color: "#2C3E50"
                }
            }
        }

        // 2. 动态输入/交互区
        Rectangle {
            Layout.fillWidth: true
            height: 100
            color: "white"
            border.color: "#E0E0E0"

            StackLayout {
                anchors.fill: parent
                anchors.margins: 10
                currentIndex: root.currentMode === 2 ? 1 : 0 // 简单演示切换

                // 模式 0/1: 标准输入框
                RowLayout {
                    TextField {
                        id: mainInput
                        Layout.fillWidth: true
                        placeholderText: "请输入回复..."
                        onAccepted: sendBtn.clicked()
                    }
                    Button {
                        id: sendBtn; text: "发送"
                        onClicked: {
                            if (mainInput.text) {
                                addMessage("user", mainInput.text)
                                root.submitToPython(mainInput.text) // 传回后端
                                mainInput.text = ""
                            }
                        }
                    }
                }

                // 模式 2: 快捷按钮组
                Flow {
                    spacing: 10
                    Repeater {
                        model: root.currentOptions
                        Button {
                            text: modelData
                            onClicked: {
                                addMessage("user", text)
                                root.submitToPython(text)
                            }
                        }
                    }
                }
            }
        }
    }

    // --- 核心：供 Python 调用的函数 ---
    function executeInstruction(instruction) {
        var data = JSON.parse(instruction)

        [cite_start]// A. 更新 AI 对话 [cite: 51, 73]
        if (data.text) {
            addMessage("ai", data.text)
        }

        // B. 切换交互模式
        root.currentMode = data.mode
        root.currentOptions = data.options || []

        [cite_start]// C. 如果 mode 为 1，执行弹出选项卡 [cite: 35, 36]
        if (data.mode === 1) {
            optionPopup.open()
        }
    }

    function addMessage(role, txt) {
        chatModel.append({ "type": role, "content": txt })
        chatView.positionViewAtEnd()
    }

    // --- 选项卡弹窗组件 (仅在指令要求时弹出) ---
    Popup {
        id: optionPopup
        anchors.centerIn: parent
        width: 320; height: 400; modal: true
        background: Rectangle { radius: 16; border.color: "#3498DB" }

        ColumnLayout {
            anchors.fill: parent; anchors.margins: 20
            Label { text: "请选择符合的项"; font.bold: true; font.pixelSize: 18 }
            ListView {
                Layout.fillHeight: true; Layout.fillWidth: true
                model: root.currentOptions
                delegate: CheckBox { text: modelData; font.pixelSize: 16 }
            }
            Button {
                text: "提交选择"
                Layout.fillWidth: true
                onClicked: {
                    optionPopup.close()
                    root.submitToPython("用户完成了勾选")
                }
            }
        }
    }
}