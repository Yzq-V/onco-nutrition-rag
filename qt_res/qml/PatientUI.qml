import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Controls.Material 2.15

Item {
    id: patientUI
    property int assessmentId: 0
    property bool dataLoaded: false

    // 信号
    signal dataChanged()
    signal saveRequested()
    signal showMessageRequested(string msg, string type)

    // 数据属性
    property real heightValue: 0
    property real weightValue: 0
    property real bmiValue: 0
    property string weightTrend: "stable"

    // 症状属性
    property bool hasNausea: false
    property bool hasVomiting: false
    property bool hasDiarrhea: false
    property bool hasConstipation: false
    property bool hasMouthDry: false
    property bool hasPain: false

    // 活动能力
    property string activityLevel: "normal"
    property bool hasFever: false

    // 样式属性
    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color borderColor: "#bdc3c7"
    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})

    function showMessage(text, type) {
        if (typeof mainWindow !== "undefined") mainWindow.showMessage(text, type)
        else showMessageRequested(text, type)
    }

    // [核心修复] ScrollView 布局逻辑
    ScrollView {
        id: scrollView
        anchors.fill: parent
        clip: true

        // [关键点1] 强制内容宽度等于视口宽度，禁止横向滚动，防止布局跑偏
        contentWidth: availableWidth 

        ColumnLayout {
            // [关键点2] 使用左右锚点+边距，替代 horizontalCenter
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 20

            spacing: 15

            // 顶部留白
            Item { height: 10; width: 1 }

            Label {
                text: "患者基本信息输入"
                font: titleFont
                color: primaryColor
                Layout.alignment: Qt.AlignHCenter
            }

            // 人体测量卡片
            Card {
                title: "人体测量"
                iconSource: "../icons/measure.svg"

                GridLayout {
                    columns: 2
                    columnSpacing: 20
                    rowSpacing: 15
                    width: parent.width

                    LabeledInput {
                        id: heightInput
                        label: "身高 (cm)"
                        placeholder: "请输入身高"
                        validator: DoubleValidator { bottom: 30; top: 300; decimals: 1 }
                        value: heightValue
                        onValueChanged: { heightValue = value; calculateBMI(); dataChanged() }
                    }

                    LabeledInput {
                        id: weightInput
                        label: "当前体重 (kg)"
                        placeholder: "请输入体重"
                        validator: DoubleValidator { bottom: 1; top: 300; decimals: 1 }
                        value: weightValue
                        onValueChanged: { weightValue = value; calculateBMI(); dataChanged() }
                    }

                    Rectangle {
                        Layout.columnSpan: 2
                        Layout.fillWidth: true
                        height: 60
                        color: getBMIColor(bmiValue)
                        radius: 5
                        border.color: borderColor
                        border.width: 1

                        ColumnLayout {
                            anchors.centerIn: parent
                            spacing: 2
                            Label { text: "BMI: " + bmiValue.toFixed(1); font: titleFont; color: "white" }
                            Label { text: getBMICategory(bmiValue); font: normalFont; color: "white" }
                        }
                    }

                    LabeledComboBox {
                        id: weightTrendCombo
                        label: "近2周体重变化"
                        model: ["下降", "基本没变", "增加"]
                        currentIndex: {
                            if(weightTrend === "decrease") return 0
                            if(weightTrend === "increase") return 2
                            return 1
                        }
                        onCurrentIndexChanged: {
                            if(currentIndex === 0) weightTrend = "decrease"
                            else if(currentIndex === 1) weightTrend = "stable"
                            else if(currentIndex === 2) weightTrend = "increase"
                            dataChanged()
                        }
                    }
                }
            }

            // 症状卡片
            Card {
                title: "症状评估"
                iconSource: "../icons/symptoms.svg"

                GridLayout {
                    columns: 3
                    columnSpacing: 15
                    rowSpacing: 15

                    SymptomCheckBox { text: "恶心"; iconSource: "../icons/nausea.svg"; checked: hasNausea; onCheckedChanged: { hasNausea = checked; dataChanged() } }
                    SymptomCheckBox { text: "呕吐"; iconSource: "../icons/vomiting.svg"; checked: hasVomiting; onCheckedChanged: { hasVomiting = checked; dataChanged() } }
                    SymptomCheckBox { text: "腹泻"; iconSource: "../icons/diarrhea.svg"; checked: hasDiarrhea; onCheckedChanged: { hasDiarrhea = checked; dataChanged() } }
                    SymptomCheckBox { text: "便秘"; iconSource: "../icons/constipation.svg"; checked: hasConstipation; onCheckedChanged: { hasConstipation = checked; dataChanged() } }
                    SymptomCheckBox { text: "口干"; iconSource: "../icons/mouth_dry.svg"; checked: hasMouthDry; onCheckedChanged: { hasMouthDry = checked; dataChanged() } }
                    SymptomCheckBox { text: "疼痛"; iconSource: "../icons/pain.svg"; checked: hasPain; onCheckedChanged: { hasPain = checked; dataChanged() } }
                }
            }

            // 功能状态卡片
            Card {
                title: "功能状态"
                iconSource: "../icons/activity.svg"

                ColumnLayout {
                    spacing: 15
                    width: parent.width

                    LabeledComboBox {
                        id: activityCombo
                        label: "活动能力"
                        model: ["正常无限制", "活动受限但能走动", "大部分时间卧床/坐椅", "完全卧床"]
                        currentIndex: {
                            if(activityLevel === "normal") return 0
                            if(activityLevel === "restricted") return 1
                            if(activityLevel === "bed_chair_50pct") return 2
                            if(activityLevel === "bedridden") return 3
                            return 0
                        }
                        onCurrentIndexChanged: {
                            if(currentIndex === 0) activityLevel = "normal"
                            else if(currentIndex === 1) activityLevel = "restricted"
                            else if(currentIndex === 2) activityLevel = "bed_chair_50pct"
                            else if(currentIndex === 3) activityLevel = "bedridden"
                            dataChanged()
                        }
                    }

                    RowLayout {
                        spacing: 20
                        Label { text: "是否发热："; font: normalFont }
                        RadioButton { text: "是"; checked: hasFever; onClicked: { hasFever = true; dataChanged() } }
                        RadioButton { text: "否"; checked: !hasFever; onClicked: { hasFever = false; dataChanged() } }
                    }
                }
            }

            // 操作按钮
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 20

                Button {
                    text: "保存"
                    icon.source: "../icons/save.svg"
                    // Material.background 需要导入 Material 模块
                    Material.background: secondaryColor
                    Material.foreground: "white"
                    font: normalFont
                    onClicked: saveData()
                }

                Button {
                    text: "重置"
                    icon.source: "../icons/reset.svg"
                    Material.background: "#95a5a6"
                    Material.foreground: "white"
                    font: normalFont
                    onClicked: resetForm()
                }
            }

            Item { height: 30; width: 1 }
        }
    }

    // 业务逻辑保持不变
    function loadData() {
        if (assessmentId === 0) return
        if (patientConnector) console.log("PatientUI: 请求加载数据...")
    }

    function saveData() {
        if (assessmentId === 0) { showMessage("请先创建或选择评估", "warning"); return }
        if (!validateData()) return
        showMessage("数据保存成功 (模拟)", "success")
        saveRequested()
    }

    function calculateBMI() {
        if (heightValue > 0 && weightValue > 0) {
            var heightM = heightValue / 100
            bmiValue = weightValue / (heightM * heightM)
        } else {
            bmiValue = 0
        }
    }

    function getBMIColor(bmi) {
        if (bmi === 0) return "#95a5a6"
        if (bmi < 18.5) return "#3498db"
        if (bmi < 24) return "#27ae60"
        if (bmi < 28) return "#f39c12"
        return "#e74c3c"
    }

    function getBMICategory(bmi) {
        if (bmi === 0) return "未计算"
        if (bmi < 18.5) return "偏瘦"
        if (bmi < 24) return "正常"
        if (bmi < 28) return "超重"
        return "肥胖"
    }

    function validateData() {
        if (heightValue > 0 && (heightValue < 30 || heightValue > 300)) {
            showMessage("身高数值异常", "warning")
            return false
        }
        return true
    }

    function resetForm() {
        heightValue = 0; weightValue = 0; weightTrend = "stable"
        hasNausea = false; hasVomiting = false; hasDiarrhea = false
        hasConstipation = false; hasMouthDry = false; hasPain = false
        activityLevel = "normal"; hasFever = false
        calculateBMI(); dataChanged()
    }

    Component.onCompleted: { if (assessmentId > 0) loadData() }
    onAssessmentIdChanged: if (assessmentId > 0) loadData()
}
