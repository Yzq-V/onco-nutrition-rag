import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    width: 400
    height: 600
    color: "#F5F7FA"

    // ==========================================
    // 1. 信号定义
    // ==========================================
    signal submitToPython(string message)
    signal tabDataSubmitted(string category, string jsonData)

    // ==========================================
    // 2. 指令解析逻辑
    // ==========================================
    function executeInstruction(jsonString) {
        console.log("QML收到指令:", jsonString);
        var cmd = JSON.parse(jsonString);

        if (cmd.text) {
            chatModel.append({
                "sender": "AI",
                "content": cmd.text,
                "isUser": false
            });
            chatList.positionViewAtEnd();
        }

        if (cmd.popup) {
            var config = cmd.popup;
            if (config.mode === "multi_select") {
                popupLoader.sourceComponent = multiSelectComponent;
            } else if (config.mode === "grouped_radio") {
                popupLoader.sourceComponent = groupedRadioComponent;
            } else {
                console.warn("未知弹窗模式:", config.mode);
                return;
            }
            if (popupLoader.item) {
                popupLoader.item.setup(config);
                popupLoader.item.open();
            }
        }
    }

    // ==========================================
    // 3. 界面布局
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
        // 底部阴影条
        Rectangle {
            width: parent.width; height: 1; anchors.bottom: parent.bottom
            color: "#30000000"
        }
    }

    ListView {
        id: chatList
        anchors.top: header.bottom
        anchors.bottom: inputArea.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 10
        spacing: 15
        clip: true
        model: ListModel { id: chatModel }

        delegate: RowLayout {
            width: chatList.width
            layoutDirection: model.isUser ? Qt.RightToLeft : Qt.LeftToRight

            Rectangle {
                Layout.maximumWidth: parent.width * 0.75
                implicitWidth: msgText.implicitWidth + 24
                implicitHeight: msgText.implicitHeight + 20
                radius: 12
                color: model.isUser ? "#4A90E2" : "#FFFFFF"

                Text {
                    id: msgText
                    text: model.content
                    width: Math.min(implicitWidth, chatList.width * 0.7)
                    wrapMode: Text.WordWrap
                    color: model.isUser ? "white" : "#333333"
                    padding: 10
                    font.pixelSize: 14
                }
            }
        }
    }

    Rectangle {
        id: inputArea
        width: parent.width
        height: 70
        anchors.bottom: parent.bottom
        color: "white"
        border.color: "#E0E0E0"

        RowLayout {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 10

            TextField {
                id: inputField
                Layout.fillWidth: true
                Layout.preferredHeight: 40
                placeholderText: "请输入..."
                font.pixelSize: 14
                background: Rectangle {
                    color: "#F0F2F5"
                    radius: 20
                }
                onAccepted: sendBtn.clicked()
            }

            Button {
                id: sendBtn
                text: "发送"
                highlighted: true
                background: Rectangle {
                    color: sendBtn.down ? "#357ABD" : "#4A90E2"
                    radius: 20
                }
                contentItem: Text {
                    text: sendBtn.text
                    color: "white"
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    font.bold: true
                }
                onClicked: {
                    if (inputField.text.trim() !== "") {
                        var txt = inputField.text;
                        chatModel.append({ "sender": "User", "content": txt, "isUser": true });
                        root.submitToPython(txt);
                        inputField.text = "";
                        chatList.positionViewAtEnd();
                    }
                }
            }
        }
    }

    // ==========================================
    // 4. 弹窗组件加载器
    // ==========================================
    Loader {
        id: popupLoader
        // 【关键修复】Loader 填满全屏，而不是居中，防止坐标叠加错误
        anchors.fill: parent
    }

    // --- 组件 A: 多选 (Checkbox) ---
    Component {
        id: multiSelectComponent
        Popup {
            id: msPopup
            // 【关键修复】使用 Overlay.overlay 确保绝对居中，不再手动计算 x/y
            anchors.centerIn: Overlay.overlay
            width: Math.min(root.width * 0.9, 340)
            height: Math.min(root.height * 0.8, 500)

            modal: true
            focus: true
            closePolicy: Popup.NoAutoClose

            background: Rectangle {
                color: "white"
                radius: 12
                border.color: "#E0E0E0"
                // 增加阴影，提升层次感
                layer.enabled: true
            }

            property string category: ""
            property var selectedData: ({})

            function setup(config) {
                category = config.category;
                msTitle.text = config.title;
                msModel.clear();
                for (var i = 0; i < config.items.length; i++) {
                    msModel.append(config.items[i]);
                }
                selectedData = {};
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 10

                Text {
                    id: msTitle
                    font.bold: true
                    font.pixelSize: 18
                    color: "#333"
                    Layout.alignment: Qt.AlignHCenter
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: "#F0F0F0" }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: ListModel { id: msModel }
                    spacing: 5

                    // 增加滚动条
                    ScrollBar.vertical: ScrollBar {}

                    delegate: CheckBox {
                        text: model.label
                        font.pixelSize: 15
                        onCheckedChanged: {
                            msPopup.selectedData[model.field] = checked ? 1 : 0;
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: "#F0F0F0" }

                Button {
                    text: "确认提交"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 45
                    background: Rectangle {
                        color: parent.down ? "#357ABD" : "#4A90E2"
                        radius: 8
                    }
                    contentItem: Text {
                        text: parent.text
                        color: "white"
                        font.bold: true
                        font.pixelSize: 16
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        root.tabDataSubmitted(msPopup.category, JSON.stringify(msPopup.selectedData));
                        msPopup.close();
                    }
                }
            }
        }
    }

    // --- 组件 B: 组合单选 (Grouped Radio) ---
    Component {
        id: groupedRadioComponent
        Popup {
            id: grPopup
            // 【关键修复】绝对居中，修复遮挡问题
            anchors.centerIn: Overlay.overlay
            width: Math.min(root.width * 0.9, 360)
            height: Math.min(root.height * 0.8, 550)

            modal: true
            focus: true
            closePolicy: Popup.NoAutoClose

            background: Rectangle {
                color: "white"
                radius: 12
                border.color: "#E0E0E0"
                layer.enabled: true
            }

            property string category: ""
            property var selectedData: ({})
            property var groups: []

            function setup(config) {
                category = config.category;
                grTitle.text = config.title;
                groups = config.items;
                selectedData = {};
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 15

                Text {
                    id: grTitle
                    font.bold: true
                    font.pixelSize: 18
                    color: "#333"
                    Layout.alignment: Qt.AlignHCenter
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: "#F0F0F0" }

                // 滚动区域
                Flickable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: width
                    contentHeight: contentCol.implicitHeight
                    clip: true // 防止内容溢出覆盖按钮

                    // 增加滚动条
                    ScrollBar.vertical: ScrollBar {}

                    Column {
                        id: contentCol
                        width: parent.width
                        spacing: 25

                        Repeater {
                            model: grPopup.groups
                            delegate: Column {
                                width: parent.width
                                spacing: 10
                                property var groupField: modelData.field

                                Text {
                                    text: modelData.title
                                    font.bold: true
                                    font.pixelSize: 16
                                    color: "#4A90E2"
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                }

                                Column {
                                    width: parent.width
                                    spacing: 5
                                    Repeater {
                                        model: modelData.options
                                        delegate: RadioButton {
                                            text: modelData.label
                                            font.pixelSize: 15
                                            padding: 5
                                            onCheckedChanged: {
                                                if (checked) {
                                                    grPopup.selectedData[parent.parent.groupField] = modelData.value;
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: "#F0F0F0" }

                Button {
                    text: "确认提交"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 45
                    background: Rectangle {
                        color: parent.down ? "#357ABD" : "#4A90E2"
                        radius: 8
                    }
                    contentItem: Text {
                        text: parent.text
                        color: "white"
                        font.bold: true
                        font.pixelSize: 16
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        root.tabDataSubmitted(grPopup.category, JSON.stringify(grPopup.selectedData));
                        grPopup.close();
                    }
                }
            }
        }
    }
}