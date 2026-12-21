import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Window 2.15
import Qt.labs.settings 1.0

ApplicationWindow {
    id: mainWindow
    title: "医疗营养评估系统"
    width: 1200
    height: 800
    minimumWidth: 800
    minimumHeight: 600
    visible: true
    color: "#ecf0f1"

    property var patientConnector: null
    property var doctorConnector: null
    property var llmConnector: null

    property int currentAssessmentId: 0
    property string currentPatientName: ""
    property string currentAssessmentStatus: ""

    // 颜色定义
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color accentColor: "#e74c3c"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color lightTextColor: "#7f8c8d"

    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 16, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font smallFont: Qt.font({family: "Microsoft YaHei", pointSize: 9})

    // 顶部工具栏
    header: ToolBar {
        height: 50
        background: Rectangle { color: primaryColor }

        RowLayout {
            anchors.fill: parent
            spacing: 0

            Label {
                text: "医疗营养评估系统"
                color: "white"
                font: titleFont
                leftPadding: 20
                Layout.fillWidth: true
            }

            Row {
                spacing: 5
                rightPadding: 10

                // [修复] 图标路径改为相对路径 ../icons/
                ToolButton {
                    text: "新建"
                    icon.source: "../icons/new.svg"
                    icon.color: "white"
                    // [修复] 直接调用 open()，不再报错 TypeError
                    onClicked: newAssessmentDialog.open() 
                }

                ToolButton {
                    text: "打开"
                    icon.source: "../icons/open.svg"
                    icon.color: "white"
                    onClicked: openAssessmentDialog.open()
                }

                ToolButton {
                    text: "保存"
                    icon.source: "../icons/save.svg"
                    icon.color: "white"
                    onClicked: saveCurrentAssessment()
                }

                ToolButton {
                    text: "设置"
                    icon.source: "../icons/settings.svg"
                    icon.color: "white"
                    onClicked: settingsDialog.open()
                }
            }
        }
    }

    // 主内容区域
    StackLayout {
        id: mainStack
        anchors.fill: parent
        currentIndex: tabBar.currentIndex

        PatientUI {
            id: patientUI
            assessmentId: currentAssessmentId
            onDataChanged: updateStatus()
        }

        LLMConversation {
            id: llmUI
            assessmentId: currentAssessmentId
            onDataChanged: updateStatus()
        }

        DoctorUI {
            id: doctorUI
            assessmentId: currentAssessmentId
            onDataChanged: updateStatus()
        }
    }

    // 底部 Footer
    footer: Column {
        width: parent.width

        Rectangle {
            width: parent.width
            height: 30
            color: primaryColor
            Label {
                anchors.centerIn: parent
                color: "white"
                font: smallFont
                text: (currentAssessmentId > 0 ? "ID: " + currentAssessmentId : "未选择评估") + 
                      (currentPatientName ? " | 患者: " + currentPatientName : "")
            }
        }

        TabBar {
            id: tabBar
            width: parent.width
            background: Rectangle { color: backgroundColor }

            TabButton { text: "1. 患者输入" }
            TabButton { text: "2. AI 对话" }
            TabButton { text: "3. 医生评估" }
        }
    }

    // [修复] 移除 Component 包装器，直接实例化 Dialog，解决 open() 报错
    NewAssessmentDialog {
        id: newAssessmentDialog
        onAssessmentCreated: {
            currentAssessmentId = assessmentId
            currentPatientName = patientName
            loadAssessmentData()
        }
    }

    OpenAssessmentDialog {
        id: openAssessmentDialog
        onAssessmentSelected: {
            currentAssessmentId = assessmentId
            currentPatientName = patientName
            loadAssessmentData()
        }
    }

    SettingsDialog {
        id: settingsDialog
    }

    // 简单的消息提示框
    Dialog {
        id: messageDialog
        property string text: ""
        property color msgColor: "#3498db"

        x: (parent.width - width) / 2
        y: (parent.height - height) / 2
        modal: true
        standardButtons: Dialog.Ok

        ColumnLayout {
            spacing: 10
            Label { 
                text: messageDialog.text
                color: messageDialog.msgColor
                font.bold: true
            }
        }
    }

    function showMessage(text, type) {
        messageDialog.text = text
        messageDialog.msgColor = (type === "error" ? accentColor : secondaryColor)
        messageDialog.open()
    }

    function saveCurrentAssessment() {
        console.log("Saving tab: " + tabBar.currentIndex)
        if (tabBar.currentIndex === 0) patientUI.saveData()
        else if (tabBar.currentIndex === 1) llmUI.saveData()
        else if (tabBar.currentIndex === 2) doctorUI.saveData()
    }

    function loadAssessmentData() {
        console.log("Loading data for ID: " + currentAssessmentId)
        patientUI.loadData()
        doctorUI.loadData()
    }

    function updateStatus() {}

    Settings {
        id: settings
        category: "MedicalNutrition"
        property alias lastId: mainWindow.currentAssessmentId
    }
}
