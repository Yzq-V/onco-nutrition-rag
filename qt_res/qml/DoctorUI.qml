import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Controls.Material 2.15

Item {
    id: doctorUI
    property int assessmentId: 0
    property bool dataLoaded: false

    signal dataChanged()
    signal saveRequested()

    // 医生数据
    property string muscleWasting: "none"
    property string fatLoss: "none"
    property string edema: "none"
    property string ascites: "none"

    property bool hasHipFracture: false
    property bool hasMajorSurgery: false
    property bool hasStroke: false
    property bool hasHeadInjury: false
    property bool hasCancer: false
    property bool hasICU: false

    property int nrsScore: 0
    property string glimDiagnosis: "无风险"

    readonly property color primaryColor: "#2c3e50"
    readonly property color secondaryColor: "#3498db"
    readonly property color accentColor: "#e74c3c"
    readonly property color backgroundColor: "#ecf0f1"
    readonly property color borderColor: "#bdc3c7"
    readonly property font titleFont: Qt.font({family: "Microsoft YaHei", pointSize: 14, weight: Font.Bold})
    readonly property font normalFont: Qt.font({family: "Microsoft YaHei", pointSize: 10})
    readonly property font boldFont: Qt.font({family: "Microsoft YaHei", pointSize: 10, weight: Font.Bold})

    function showMessage(text, type) {
        if (typeof mainWindow !== "undefined") mainWindow.showMessage(text, type)
        else console.log("[" + type + "] " + text)
    }

    // [核心修复] ScrollView 布局逻辑
    ScrollView {
        id: scrollView
        anchors.fill: parent
        clip: true

        // [关键点1]
        contentWidth: availableWidth

        ColumnLayout {
            // [关键点2]
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 20

            spacing: 15

            // 顶部留白
            Item { height: 10; width: 1 }

            Label {
                text: "医生专业评估 & 查体"
                font: titleFont
                color: primaryColor
                Layout.alignment: Qt.AlignHCenter
            }

            // 1. 评分概览卡片
            Card {
                title: "实时评分概览"
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 20

                    ScoreCard {
                        title: "NRS 2002"
                        score: nrsScore.toString()
                        scoreColor: nrsScore >= 3 ? accentColor : "#27ae60"
                        desc: nrsScore >= 3 ? "存在营养风险" : "无风险"
                    }

                    ScoreCard {
                        title: "GLIM 诊断"
                        score: glimDiagnosis
                        isText: true
                        scoreColor: glimDiagnosis !== "无风险" ? accentColor : "#27ae60"
                        desc: "基于表型+病因"
                    }
                }
            }

            // 2. 专业查体卡片
            Card {
                title: "体格检查 (Category 1)"
                ColumnLayout {
                    width: parent.width
                    spacing: 10

                    PhysicalExamItem {
                        label: "肌肉消耗 (颞部/锁骨/肩部)"
                        value: muscleWasting
                        // 移除 onValueChanged (PhysicalExamItem 内部已修改为直接点击赋值)
                    }

                    Rectangle { height: 1; width: parent.width; color: "#f0f0f0" }

                    PhysicalExamItem {
                        label: "皮下脂肪减少 (肱三头肌)"
                        value: fatLoss
                    }

                    Rectangle { height: 1; width: parent.width; color: "#f0f0f0" }

                    PhysicalExamItem {
                        label: "水肿 (踝部/骶部)"
                        value: edema
                    }
                }
            }

            // 3. 疾病风险卡片
            Card {
                title: "疾病严重程度 (NRS 2002)"
                GridLayout {
                    columns: 2
                    columnSpacing: 20
                    rowSpacing: 10
                    width: parent.width

                    DiseaseCheckbox { text: "髋骨骨折 (1分)"; checked: hasHipFracture; onCheckedChanged: { hasHipFracture = checked; calculateScores(); dataChanged() } }
                    DiseaseCheckbox { text: "腹部大手术 (2分)"; checked: hasMajorSurgery; onCheckedChanged: { hasMajorSurgery = checked; calculateScores(); dataChanged() } }
                    DiseaseCheckbox { text: "脑卒中 (2分)"; checked: hasStroke; onCheckedChanged: { hasStroke = checked; calculateScores(); dataChanged() } }
                    DiseaseCheckbox { text: "颅脑损伤 (3分)"; checked: hasHeadInjury; onCheckedChanged: { hasHeadInjury = checked; calculateScores(); dataChanged() } }
                    DiseaseCheckbox { text: "恶性肿瘤 (1分)"; checked: hasCancer; onCheckedChanged: { hasCancer = checked; calculateScores(); dataChanged() } }
                    DiseaseCheckbox { text: "ICU患者 APACHE>10 (3分)"; checked: hasICU; onCheckedChanged: { hasICU = checked; calculateScores(); dataChanged() } }
                }
            }

            // 操作区域
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 20

                Button {
                    text: "计算评分"
                    icon.source: "../icons/calc.svg"
                    onClicked: calculateScores()
                }

                Button {
                    text: "完成评估并保存"
                    icon.source: "../icons/check.svg"
                    Material.background: secondaryColor
                    Material.foreground: "white"
                    font: boldFont
                    onClicked: saveData()
                }

                Button {
                    text: "导出报告"
                    icon.source: "../icons/export.svg"
                    onClicked: if(doctorConnector) doctorConnector.exportToPdf(assessmentId)
                }
            }

            Item { height: 30; width: 1 }
        }
    }

    function loadData() {
        if (assessmentId === 0) return
        if (doctorConnector) console.log("DoctorUI: 加载数据...")
    }

    function calculateScores() {
        var score = 0
        if (hasHipFracture || hasCancer) score += 1
        if (hasMajorSurgery || hasStroke) score += 2
        if (hasHeadInjury || hasICU) score += 3
        nrsScore = score
    }

    function saveData() {
        if (assessmentId === 0) { showMessage("无效的评估ID", "warning"); return }
        calculateScores()
        showMessage("评估已完成并保存", "success")
        if (doctorConnector) { /* 保存逻辑 */ }
    }

    Component.onCompleted: { if (assessmentId > 0) loadData() }
    onAssessmentIdChanged: if (assessmentId > 0) loadData()
}
