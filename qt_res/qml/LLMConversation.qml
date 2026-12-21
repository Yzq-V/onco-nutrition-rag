import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Controls.Material 2.15

Item {
    id: llmUI
    property int assessmentId: 0
    property bool conversationActive: false
    property bool dataExtractionComplete: false
    signal dataChanged()

    // 样式属性
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color aiColor: "#27ae60"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color cardColor: "white"
    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font messageFont: Qt.font({family: "Microsoft YaHei", pointSize: 11})

    // 数据
    property var conversationHistory: []
    property var extractedData: ({})
    property var targetFields: []
    property bool isTyping: false

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // 左侧面板
        Rectangle {
            Layout.preferredWidth: 300
            Layout.fillHeight: true
            color: backgroundColor

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 15
                spacing: 15

                Label {
                    text: "AI对话助手"
                    font: titleFont
                    color: primaryColor
                    Layout.alignment: Qt.AlignHCenter
                }

                Card {
                    title: "状态"
                    ColumnLayout {
                        width: parent.width
                        Label { text: conversationActive ? "对话中" : "就绪"; color: conversationActive ? aiColor : "gray" }
                    }
                }

                Card {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "需要收集的信息"

                    ListView {
                        id: targetFieldsList
                        // [修复] 移除 anchors.fill，使用 Layout 属性
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true

                        model: targetFields
                        delegate: Rectangle {
                            width: parent.width
                            height: 30
                            color: "transparent"
                            Row {
                                spacing: 10
                                Image { 
                                    source: extractedData[modelData] ? "../icons/check.svg" : "../icons/target.svg"
                                    width: 16; height: 16
                                }
                                Label { text: modelData; font: normalFont }
                            }
                        }
                    }
                }

                Button {
                    text: conversationActive ? "结束对话" : "开始对话"
                    Layout.fillWidth: true
                    onClicked: conversationActive ? endConversation() : startConversation()
                }
            }
        }

        // 右侧对话区
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "white"

            ColumnLayout {
                anchors.fill: parent

                // 消息列表
                ScrollView {
                    id: scrollView
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true

                    ListView {
                        id: msgList
                        width: parent.width
                        model: conversationHistory
                        delegate: MessageBubble {
                            isAI: modelData.role === "assistant"
                            message: modelData.content
                            timestamp: modelData.timestamp
                        }
                    }
                }

                // 输入框
                Rectangle {
                    Layout.fillWidth: true
                    height: 80
                    color: "#f9f9f9"
                    border.color: "#ddd"

                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 10
                        TextArea {
                            id: inputArea
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            placeholderText: "输入回复..."
                        }
                        Button {
                            text: "发送"
                            onClicked: sendMessage()
                        }
                    }
                }
            }
        }
    }

    // 简单逻辑桩
    function startConversation() { conversationActive = true; addSystemMsg("对话开始") }
    function endConversation() { conversationActive = false; addSystemMsg("对话结束") }
    function sendMessage() { 
        if(inputArea.text.trim() === "") return
        var msg = inputArea.text
        conversationHistory.push({role: "user", content: msg, timestamp: "现在"})
        msgList.model = conversationHistory 
        inputArea.text = ""
        conversationHistory.push({role: "assistant", content: "收到: " + msg, timestamp: "现在"})
        msgList.model = conversationHistory
    }
    function addSystemMsg(msg) {
        conversationHistory.push({role: "system", content: msg, timestamp: "系统"})
        msgList.model = conversationHistory
    }
    function saveData() { console.log("Saving LLM data...") }

    Component.onCompleted: {
        if(llmConnector) {
             targetFields = llmConnector.getTargetFields()
        }
    }
}
