import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt.labs.platform 1.1 as Platform

ApplicationWindow {
    id: root
    visible: true
    width: 1440
    height: 900
    title: "医生工作台 - 智能医疗协同系统 (Final)"
    color: "#f5f6fa"

    // =========================================================
    // 0. 数据属性 (保留原有 + 新增 RAG 属性)
    // =========================================================
    property var basicInfo: {"id": 0, "name": "--", "mrn": "--", "info": "--", "ward": "--", "dob": "", "gender": ""}
    property var doctorInputs: {}
    property var aiData: {}
    property var monitorList: []
    property var chatLogList: []
    property bool isPatientSelected: false
    property int currentFunctionIndex: 0 // 0:评估, 1:结果, 2:RAG
    property var glimResult: {"is_valid": false, "msg": "等待数据...", "diagnosis": "--", "grade": "--", "bmi": "--", "detail": {}}

    // [新增] RAG 专用属性
    property string ragStatusMsg: "就绪"
    property bool isRagProcessing: false
    property string ragReferenceCases: "等待检索..."

    // =========================================================
    // 1. 信号连接 (与后端 Python 交互)
    // =========================================================
    Connections {
        target: backend

        // --- 原有信号处理 ---
        function onPatientListChanged(dataList) {
            patientModel.clear()
            for(var i=0; i<dataList.length; i++) patientModel.append(dataList[i])
        }
        function onBasicInfoChanged(jsonStr) {
            basicInfo = JSON.parse(jsonStr)
            isPatientSelected = true
        }
        function onDoctorInputChanged(jsonStr) {
            doctorInputs = JSON.parse(jsonStr)
            // 尝试刷新弹窗数据（如果已打开）
            if(typeof fd_edema !== "undefined" && doctorInputs.edema_level !== null) fd_edema.text = doctorInputs.edema_level
        }
        function onAiDataChanged(jsonStr) { aiData = JSON.parse(jsonStr) }
        function onMonitorDataChanged(mStr, cStr) {
            var monitorData = JSON.parse(mStr)
            dbMonitorModel.clear()
            for(var i=0; i<monitorData.length; i++) dbMonitorModel.append(monitorData[i])

            var logs = JSON.parse(cStr)
            chatLogModel.clear()
            for(var j=0; j<logs.length; j++) chatLogModel.append(logs[j])
            chatListView.positionViewAtEnd()
        }
        function onGlimResultChanged(jsonStr) {
            var res = JSON.parse(jsonStr)
            if(!res.detail) res.detail = {"wl_val":"--","wl_flag":false,"bmi_val":"--","bmi_flag":false,"muscle_val":"--","muscle_flag":false,"intake_val":"--","intake_flag":false,"disease_val":"--","disease_flag":false}
            glimResult = res
        }
        function onExportFinished(success, msg) {
            msgDialog.title = success ? "导出成功" : "提示"
            msgDialog.text = msg
            msgDialog.open()
        }

        // --- [新增] RAG 模块信号处理 ---
        function onProcessingStatusChanged(msg) {
            ragStatusMsg = msg
            if (msg.indexOf("完成") !== -1 || msg.indexOf("错误") !== -1 || msg.indexOf("就绪") !== -1) {
                isRagProcessing = false
            } else {
                isRagProcessing = true
            }
        }

        function onAiAdviceChanged(advice, casesJson) {
            if(typeof txt_ai_advice !== "undefined") txt_ai_advice.text = advice
            var cases = JSON.parse(casesJson)
            var refText = ""
            if (cases.length === 0) refText = "未找到相似的历史病例。"
            else {
                for(var i=0; i<cases.length; i++) {
                    var score = cases[i].score.toFixed(2)
                    var content = cases[i].content.raw_data.history[0]
                    refText += "【参考病例 " + (i+1) + "】 (相似度: " + score + ")\n"
                    refText += "📅 时间: " + content.date + "\n"
                    refText += "🩺 诊断: " + content.profile + "\n"
                    refText += "💊 方案: " + content.strategy + "\n"
                    refText += "----------------------------------------\n"
                }
            }
            ragReferenceCases = refText
        }

        function onRagOperationFinished(success, msg) {
            msgDialog.title = success ? "归档成功" : "操作失败"
            msgDialog.text = msg
            msgDialog.open()
            if(success) ragStatusMsg = "已归档至知识库"
        }
    }

    Component.onCompleted: backend.refresh_patient_list()

    // =========================================================
    // 2. 通用对话框 (保留原有功能)
    // =========================================================
    Platform.MessageDialog { id: msgDialog }

    // [新增] RAG 图片文件夹选择
    Platform.FolderDialog {
        id: ragFolderDialog
        title: "选择病历图片文件夹"
        onAccepted: backend.upload_patient_images(ragFolderDialog.folder)
    }

    Platform.FileDialog {
        id: saveFileDialog
        title: "保存报告"
        fileMode: Platform.FileDialog.SaveFile
        nameFilters: ["Word Documents (*.docx)"]
        onAccepted: backend.export_glim_word(currentFile)
    }

    // 简易的新建/编辑/删除确认框 (恢复你之前的功能)
    Dialog {
        id: newPatientDialog
        title: "新建患者档案"
        anchors.centerIn: parent
        modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel
        ColumnLayout {
            spacing: 10
            TextField { id: np_name; placeholderText: "姓名"; Layout.fillWidth: true }
            TextField { id: np_mrn; placeholderText: "住院号"; Layout.fillWidth: true }
            ComboBox { id: np_gender; model: ["男", "女"]; Layout.fillWidth: true }
            TextField { id: np_dob; placeholderText: "出生日期 (YYYY-MM-DD)"; Layout.fillWidth: true }
            TextField { id: np_ward; placeholderText: "病区"; Layout.fillWidth: true }
            TextField { id: np_bed; placeholderText: "床号"; Layout.fillWidth: true }
        }
        onAccepted: {
            backend.create_new_patient(np_name.text, np_mrn.text, np_gender.currentText, np_dob.text, np_ward.text, np_bed.text)
            np_name.clear(); np_mrn.clear(); np_dob.clear(); np_ward.clear(); np_bed.clear()
        }
    }

    Dialog {
        id: deleteConfirmDialog
        title: "确认删除"
        property int targetId: -1
        function openWithId(id) { targetId = id; open() }
        standardButtons: Dialog.Yes | Dialog.No
        Label { text: "确定要永久删除该患者档案吗？此操作不可逆。" }
        onAccepted: backend.delete_patient(deleteConfirmDialog.targetId)
    }

    Dialog {
        id: editPatientDialog
        title: "编辑患者信息"
        anchors.centerIn: parent; modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel
        function openWithCurrent() {
            ep_name.text = basicInfo.name; ep_mrn.text = basicInfo.mrn;
            ep_dob.text = basicInfo.dob; ep_ward.text = basicInfo.ward.split(" ")[0] || ""
            open()
        }
        ColumnLayout {
            TextField { id: ep_name; placeholderText: "姓名"; Layout.fillWidth: true }
            TextField { id: ep_mrn; placeholderText: "住院号"; Layout.fillWidth: true }
            TextField { id: ep_dob; placeholderText: "出生日期"; Layout.fillWidth: true }
            TextField { id: ep_ward; placeholderText: "病区"; Layout.fillWidth: true }
        }
        onAccepted: backend.update_patient_basic_info(basicInfo.id, ep_name.text, ep_mrn.text, basicInfo.gender, ep_dob.text, ep_ward.text, "0")
    }

    // =========================================================
    // 3. 全数据修正弹窗 (根据Snippet还原)
    // =========================================================
    Dialog {
        id: fullDataDialog
        title: "全数据字段修正 (GLIM/PG-SGA/NRS)"
        width: 600; height: 500
        anchors.centerIn: parent
        modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel

        onOpened: {
             // 回填数据逻辑
             if(doctorInputs) {
                 fd_edema.text = doctorInputs.edema_level
                 fd_muscle.text = doctorInputs.muscle_wasting_level
                 fd_fat.text = doctorInputs.fat_loss_level
                 fd_inflam.text = doctorInputs.has_chronic_inflammation
                 fd_alb.text = doctorInputs.lab_albumin_g_l
                 // ... 其他字段
             }
             if(aiData && aiData.raw) {
                 fd_wt_curr.text = aiData.raw.weight_current_kg
                 fd_intake_pct.text = aiData.raw.intake_reduction_pct
             }
        }

        ScrollView {
            anchors.fill: parent
            contentWidth: parent.width - 20
            ColumnLayout {
                width: parent.width
                spacing: 15
                Label { text: "人体测量 & 体重历史"; font.bold: true; color: "#3498db" }
                GridLayout {
                    columns: 4; columnSpacing: 10
                    Label { text: "当前体重(kg)" } TextField { id: fd_wt_curr; placeholderText: "0.0" }
                    Label { text: "身高(cm)" } TextField { id: fd_ht; placeholderText: "0.0" }
                    Label { text: "1月前体重" } TextField { id: fd_wt_1m; placeholderText: "0.0" }
                    Label { text: "3月前体重" } TextField { id: fd_wt_3m; placeholderText: "0.0" }
                    Label { text: "6月前体重" } TextField { id: fd_wt_6m; placeholderText: "0.0" }
                }

                Label { text: "摄入与症状"; font.bold: true; color: "#3498db" }
                GridLayout {
                    columns: 4; columnSpacing: 10
                    Label { text: "进食减少%" } TextField { id: fd_intake_pct; placeholderText: "0-100" }
                    Label { text: "持续天数" } TextField { id: fd_intake_days; placeholderText: "天" }
                    Label { text: "饮食形态" } TextField { id: fd_diet_type; placeholderText: "0正常 1软 2流..." }
                    Label { text: "活动能力" } TextField { id: fd_act_lvl; placeholderText: "0正常...3卧床" }
                }

                Label { text: "查体与生化"; font.bold: true; color: "#3498db" }
                GridLayout {
                    columns: 4; columnSpacing: 10
                    Label { text: "水肿等级" } TextField { id: fd_edema; placeholderText: "0-3" }
                    Label { text: "肌肉消耗" } TextField { id: fd_muscle; placeholderText: "0-3" }
                    Label { text: "脂肪流失" } TextField { id: fd_fat; placeholderText: "0-3" }
                    Label { text: "白蛋白" } TextField { id: fd_alb; placeholderText: "g/L" }
                    Label { text: "慢性炎症" } TextField { id: fd_inflam; placeholderText: "0/1" }
                }
            }
        }

        onAccepted: {
             // 批量更新
             backend.update_assessment_field("weight_current_kg", fd_wt_curr.text)
             backend.update_assessment_field("intake_reduction_pct", fd_intake_pct.text)
             backend.update_assessment_field("edema_level", fd_edema.text)
             backend.update_assessment_field("muscle_wasting_level", fd_muscle.text)
             backend.update_assessment_field("fat_loss_level", fd_fat.text)
             backend.update_assessment_field("has_chronic_inflammation", fd_inflam.text)
             backend.update_assessment_field("lab_albumin_g_l", fd_alb.text)
             // ... 其他字段的同步调用
             backend.calculate_glim() // 强制重算
        }
    }

    // =========================================================
    // 4. 主界面结构
    // =========================================================
    header: ToolBar {
        background: Rectangle { color: "#2c3e50" }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20; anchors.rightMargin: 20
            Label { text: "🏥 智能医疗协同系统"; color: "white"; font.bold: true; font.pixelSize: 18 }
            Item { Layout.fillWidth: true }
            Rectangle { color: isPatientSelected ? "#27ae60" : "#95a5a6"; width: 12; height: 12; radius: 6 }
            Label { text: isPatientSelected ? "当前就诊: " + basicInfo.name : "请在左侧选择患者"; color: "white"; font.bold: true; font.pixelSize: 16 }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // [区域 A] 左侧边栏 (保留功能)
        Rectangle {
            Layout.preferredWidth: 280; Layout.fillHeight: true
            color: "white"; border.color: "#e0e0e0"; border.width: 1; z: 2
            ColumnLayout {
                anchors.fill: parent; spacing: 0

                // 搜索与新建区
                Rectangle {
                    Layout.fillWidth: true; height: 100; color: "transparent"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 10; spacing: 8
                        Label { text: "📂 患者列表"; font.bold: true; color: "#7f8c8d" }
                        TextField {
                            Layout.fillWidth: true; placeholderText: "🔍 搜索..."
                            background: Rectangle { color: "#f5f6fa"; radius: 4; border.color: "#dcdcdc" }
                            onTextEdited: backend.search_patient(text)
                        }
                        Button {
                            text: "+ 新建档案"; Layout.fillWidth: true; highlighted: true
                            background: Rectangle { color: "#3498db"; radius: 4 }
                            contentItem: Text { text: parent.text; color: "white"; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                            onClicked: newPatientDialog.open()
                        }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: "#eee" }

                // 患者列表
                ListView {
                    id: patientListView
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                    model: ListModel { id: patientModel }
                    delegate: Rectangle {
                        width: parent.width; height: 60
                        color: ListView.isCurrentItem ? "#e8f6f3" : "transparent"
                        Menu {
                            id: contextMenu
                            MenuItem { text: model.isPinned ? "🚫 取消置顶" : "📌 置顶患者"; onTriggered: backend.toggle_pin_patient(model.id) }
                            MenuItem { text: "🗑️ 删除档案"; onTriggered: deleteConfirmDialog.openWithId(model.id) }
                        }
                        MouseArea {
                            anchors.fill: parent
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            onClicked: (mouse) => {
                                if (mouse.button === Qt.RightButton) contextMenu.popup()
                                else { patientListView.currentIndex = index; backend.select_patient(model.id) }
                            }
                        }
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 10
                            Rectangle { width: 36; height: 36; radius: 18; color: "#ecf0f1"; Text { text: model.name.charAt(0); anchors.centerIn: parent; color: "#7f8c8d" } }
                            Column {
                                Layout.fillWidth: true
                                Row { spacing: 5; Text { text: model.name; font.bold: true; color: "#2c3e50" } Text { text: "📌"; visible: model.isPinned; font.pixelSize: 12 } }
                                Text { text: (model.mrn || "") + " | " + (model.risk || ""); font.pixelSize: 11; color: "#95a5a6" }
                            }
                        }
                    }
                }

                // 底部导航栏 (已加入 RAG)
                Rectangle { Layout.fillWidth: true; height: 1; color: "#dcdcdc" }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 180; color: "#f9f9f9"
                    ColumnLayout {
                        anchors.fill: parent; spacing: 0
                        Label { text: "功能导航"; font.bold: true; color: "#95a5a6"; font.pixelSize: 12; topPadding: 10; leftPadding: 15 }

                        // Menu Item 0: 综合评估
                        Rectangle {
                            Layout.fillWidth: true; height: 50; color: currentFunctionIndex === 0 ? "#3498db" : "transparent"
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 15; spacing: 10; Text { text: "📝"; font.pixelSize: 16 } Label { text: "综合评估与监控"; font.bold: true; color: currentFunctionIndex === 0 ? "white" : "#555" } }
                            MouseArea { anchors.fill: parent; onClicked: currentFunctionIndex = 0 }
                        }
                        // Menu Item 1: 审查结果
                        Rectangle {
                            Layout.fillWidth: true; height: 50; color: currentFunctionIndex === 1 ? "#3498db" : "transparent"
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 15; spacing: 10; Text { text: "🖨️"; font.pixelSize: 16 } Label { text: "审查结果与导出"; font.bold: true; color: currentFunctionIndex === 1 ? "white" : "#555" } }
                            MouseArea { anchors.fill: parent; onClicked: currentFunctionIndex = 1 }
                        }
                        // Menu Item 2: RAG [新增]
                        Rectangle {
                            Layout.fillWidth: true; height: 50; color: currentFunctionIndex === 2 ? "#3498db" : "transparent"
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 15; spacing: 10; Text { text: "🧠"; font.pixelSize: 16 } Label { text: "智能诊疗 (RAG)"; font.bold: true; color: currentFunctionIndex === 2 ? "white" : "#555" } }
                            MouseArea { anchors.fill: parent; onClicked: currentFunctionIndex = 2 }
                        }
                        Item { Layout.fillHeight: true }
                    }
                }
            }
        }

        // [区域 B] 中间主显示区
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; color: "#f5f6fa"

            // 未选中遮罩
            Rectangle { anchors.fill: parent; z: 100; color: "#f5f6fa"; visible: !isPatientSelected
                Column { anchors.centerIn: parent; spacing: 20; Text { text: "👈"; font.pixelSize: 60; anchors.horizontalCenter: parent.horizontalCenter } Text { text: "请在左侧选择或新建患者信息"; font.pixelSize: 24; color: "#bdc3c7" } }
            }

            ColumnLayout {
                anchors.fill: parent; anchors.margins: 20; spacing: 15

                // 顶部信息条
                Rectangle {
                    Layout.fillWidth: true; height: 80; color: "white"; radius: 8; border.color: "#e0e0e0"
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 20; spacing: 40
                        Row { spacing: 8; Column { Label { text: "姓名"; color: "#95a5a6"; font.pixelSize: 12 } Label { text: basicInfo.name; font.bold: true; font.pixelSize: 18 } } Button { text: "✏️"; flat: true; width: 30; height: 30; onClicked: editPatientDialog.openWithCurrent() } }
                        Column { Label { text: "住院号"; color: "#95a5a6"; font.pixelSize: 12 } Label { text: basicInfo.mrn; font.bold: true; font.pixelSize: 16 } }
                        Column { Label { text: "位置"; color: "#95a5a6"; font.pixelSize: 12 } Label { text: basicInfo.ward; font.bold: true; color: "#3498db" } }
                    }
                }

                // 主功能切换区
                StackLayout {
                    id: mainStack
                    Layout.fillWidth: true; Layout.fillHeight: true; currentIndex: currentFunctionIndex

                    // =================================================
                    // Page 0: 综合评估 (保留你原有的完整表单)
                    // =================================================
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 15
                        RowLayout {
                            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 20
                            // 医生录入区
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true; color: "white"; radius: 8; border.color: "#3498db"; border.width: 1
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 20; spacing: 10
                                    Label { text: "👨‍⚕️ 医生查体与数据填充"; font.bold: true; color: "#3498db"; font.pixelSize: 16 }
                                    Rectangle { Layout.fillWidth: true; height: 1; color: "#eee" }
                                    GridLayout {
                                        columns: 2; columnSpacing: 20; rowSpacing: 20; Layout.fillWidth: true
                                        Label { text: "水肿程度:"; font.bold: true; color: "#555" }
                                        ComboBox { Layout.fillWidth: true; model: ["无", "轻度 (+)", "重度 (++)"]; currentIndex: (doctorInputs.edema_level || -1); onActivated: backend.update_assessment_field("edema_level", currentIndex) }
                                        Label { text: "肌肉消耗:"; font.bold: true; color: "#555" }
                                        ComboBox { Layout.fillWidth: true; model: ["无", "轻度", "重度"]; currentIndex: (doctorInputs.muscle_wasting_level || -1); onActivated: backend.update_assessment_field("muscle_wasting_level", currentIndex) }
                                        Label { text: "脂肪丢失:"; font.bold: true; color: "#555" }
                                        ComboBox { Layout.fillWidth: true; model: ["无", "轻度", "重度"]; currentIndex: (doctorInputs.fat_loss_level || -1); onActivated: backend.update_assessment_field("fat_loss_level", currentIndex) }
                                        Label { text: "白蛋白 (g/L):"; font.bold: true; color: "#555" }
                                        TextField { Layout.fillWidth: true; text: doctorInputs.lab_albumin || ""; onEditingFinished: backend.update_assessment_field("lab_albumin_g_l", parseFloat(text) || null) }
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                            // AI 展示区
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true; color: "white"; radius: 8; border.color: "#27ae60"; border.width: 1
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 20; spacing: 10
                                    RowLayout { Label { text: "🤖 AI 问诊实时采集"; font.bold: true; color: "#27ae60"; font.pixelSize: 16 } Item { Layout.fillWidth: true } Label { text: "● 实时同步中"; color: "#27ae60"; font.pixelSize: 10 } }
                                    Rectangle { Layout.fillWidth: true; height: 1; color: "#eee" }
                                    GridLayout {
                                        columns: 4; columnSpacing: 10; rowSpacing: 15; Layout.fillWidth: true
                                        Label { text: "当前体重:"; color: "#95a5a6"; Layout.preferredWidth: 80; horizontalAlignment: Text.AlignRight }
                                        Label { text: aiData.weight_current || "--"; font.bold: true; color: "#2c3e50"; Layout.fillWidth: true }
                                        Label { text: "非自主减重:"; color: "#95a5a6"; Layout.preferredWidth: 80; horizontalAlignment: Text.AlignRight }
                                        Label { text: aiData.weight_loss_unintentional || "--"; font.bold: true; color: "#e74c3c"; Layout.fillWidth: true }
                                        Label { text: "消化道症状:"; color: "#95a5a6"; Layout.preferredWidth: 80; horizontalAlignment: Text.AlignRight }
                                        Label { text: aiData.symptoms_list || "--"; Layout.columnSpan: 3; wrapMode: Text.Wrap; font.bold: true; Layout.fillWidth: true }
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                        }
                        Button {
                            Layout.fillWidth: true; Layout.preferredHeight: 40; text: "🛠️ 启动全数据修正与补录 (支持 GLIM/PG-SGA/NRS 所有字段)"
                            highlighted: true; background: Rectangle { color: "#34495e"; radius: 6 }
                            contentItem: Text { text: parent.text; color: "white"; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                            onClicked: fullDataDialog.open()
                        }
                    }

                    // =================================================
                    // Page 1: 审查结果 (保留原有)
                    // =================================================
                    RowLayout {
                        spacing: 20; Layout.fillWidth: true; Layout.fillHeight: true
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; color: "white"; radius: 8; border.color: "#3498db"; border.width: 1
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: 20; spacing: 15
                                Label { text: "📊 辅助诊断结论"; font.bold: true; color: "#3498db"; font.pixelSize: 16 }
                                Rectangle { Layout.fillWidth: true; height: 1; color: "#eee" }
                                Label { text: "选择评估量表:"; color: "#7f8c8d" }
                                ComboBox { id: scaleSelector; Layout.fillWidth: true; model: ["GLIM (全球营养不良评定)", "SGA", "PG-SGA", "NRS-2002"]; onActivated: backend.set_assessment_type(currentIndex) }
                                Rectangle {
                                    Layout.fillWidth: true; height: 160; radius: 8
                                    color: glimResult.is_valid ? (glimResult.diagnosis === "无营养不良" ? "#e8f5e9" : "#fff3e0") : "#f5f5f5"
                                    border.color: glimResult.is_valid ? "#c8e6c9" : "#e0e0e0"
                                    ColumnLayout {
                                        anchors.fill: parent; anchors.margins: 20
                                        RowLayout { Text { text: glimResult.is_valid ? (glimResult.diagnosis === "无营养不良" ? "🟢" : "🟠") : "⚪"; font.pixelSize: 28 } Label { text: glimResult.is_valid ? glimResult.diagnosis : "等待评估..."; font.bold: true; font.pixelSize: 22; color: "#2c3e50" } }
                                        Label { text: "判定结果说明: " + glimResult.msg; font.pixelSize: 12; color: "#7f8c8d"; wrapMode: Text.Wrap; Layout.fillWidth: true }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                                Button {
                                    text: "💾 导出为 Word 报告"; Layout.fillWidth: true; Layout.preferredHeight: 50; highlighted: true; enabled: glimResult.is_valid
                                    onClicked: { saveFileDialog.currentFile = (scaleSelector.currentText.split(" ")[0]) + "报告_" + (basicInfo.name || "未命名") + ".docx"; saveFileDialog.open() }
                                }
                            }
                        }
                        // 判定详情
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; color: "white"; radius: 8; border.color: "#27ae60"; border.width: 1
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: 20; spacing: 15
                                Label { text: "📝 详细判定依据"; font.bold: true; color: "#27ae60"; font.pixelSize: 16 }
                                ScrollView {
                                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                                    ColumnLayout {
                                        width: parent.width - 20; spacing: 15
                                        RowLayout { Layout.fillWidth: true; Label { text: "体重丢失"; Layout.preferredWidth: 120 } Label { text: glimResult.detail.wl_val; Layout.fillWidth: true; font.bold: true } Text { text: glimResult.detail.wl_flag ? "⚠️" : "✅" } }
                                        RowLayout { Layout.fillWidth: true; Label { text: "BMI/年龄"; Layout.preferredWidth: 120 } Label { text: glimResult.detail.bmi_val; Layout.fillWidth: true; font.bold: true } Text { text: glimResult.detail.bmi_flag ? "⚠️" : "✅" } }
                                        RowLayout { Layout.fillWidth: true; Label { text: "肌肉/症状"; Layout.preferredWidth: 120 } Label { text: glimResult.detail.muscle_val; Layout.fillWidth: true; font.bold: true } Text { text: glimResult.detail.muscle_flag ? "⚠️" : "✅" } }
                                        RowLayout { Layout.fillWidth: true; Label { text: "摄入变化"; Layout.preferredWidth: 120 } Label { text: glimResult.detail.intake_val; Layout.fillWidth: true; font.bold: true } Text { text: glimResult.detail.intake_flag ? "⚠️" : "✅" } }
                                    }
                                }
                            }
                        }
                    }

                    // =================================================
                    // Page 2: 智能诊疗 (RAG) [新增页面]
                    // =================================================
                    Item {
                        RowLayout {
                            anchors.fill: parent; spacing: 20
                            // 左栏：操作与状态
                            ColumnLayout {
                                Layout.fillHeight: true; Layout.preferredWidth: 400; spacing: 20
                                Rectangle {
                                    Layout.fillWidth: true; Layout.preferredHeight: 150; color: "white"; radius: 10; border.color: "#e0e0e0"
                                    ColumnLayout {
                                        anchors.centerIn: parent; spacing: 10
                                        Text { text: "📂 步骤 1: 导入病历"; font.bold: true }
                                        Button {
                                            text: "选择文件夹 (OCR + RAG检索)"; highlighted: true
                                            onClicked: {
                                                if(!isPatientSelected) { msgDialog.text = "请先选择患者"; msgDialog.open(); return }
                                                ragFolderDialog.open()
                                            }
                                        }
                                        Text { text: "支持 JPG/PDF，自动脱敏"; color: "#888"; font.pixelSize: 12 }
                                    }
                                }
                                Rectangle {
                                    Layout.fillWidth: true; Layout.fillHeight: true; color: "white"; radius: 10; border.color: "#e0e0e0"
                                    ColumnLayout {
                                        anchors.fill: parent; anchors.margins: 15; spacing: 10
                                        RowLayout { Text { text: "系统状态"; font.bold: true } BusyIndicator { running: isRagProcessing; visible: isRagProcessing; Layout.preferredHeight: 20; Layout.preferredWidth: 20 } }
                                        Text { text: ragStatusMsg; color: "#0984e3"; wrapMode: Text.Wrap; Layout.fillWidth: true }
                                        Rectangle { Layout.fillWidth: true; height: 1; color: "#eee" }
                                        Text { text: "📚 历史相似病例参考"; font.bold: true }
                                        ScrollView {
                                            Layout.fillWidth: true; Layout.fillHeight: true
                                            TextArea { text: ragReferenceCases; readOnly: true; font.pixelSize: 12; color: "#666"; background: null; wrapMode: Text.Wrap }
                                        }
                                    }
                                }
                            }
                            // 右栏：建议与闭环
                            Rectangle {
                                Layout.fillHeight: true; Layout.fillWidth: true; color: "white"; radius: 10; border.color: "#e0e0e0"
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 20; spacing: 10
                                    Text { text: "🤖 步骤 2: AI 诊疗建议 (可编辑)"; font.bold: true; font.pixelSize: 16 }
                                    ScrollView {
                                        Layout.fillWidth: true; Layout.fillHeight: true
                                        TextArea {
                                            id: txt_ai_advice; placeholderText: "等待生成建议..."
                                            font.pixelSize: 14; wrapMode: Text.Wrap
                                            background: Rectangle { border.color: "#ccc"; radius: 5 }
                                        }
                                    }
                                    Button {
                                        text: "✅ 确认方案并归档 (闭环学习)"; enabled: !isRagProcessing && txt_ai_advice.text.length > 5
                                        Layout.preferredHeight: 45; Layout.fillWidth: true
                                        highlighted: true; background: Rectangle { color: enabled ? "#00b894" : "#ccc"; radius: 5 }
                                        onClicked: backend.confirm_consultation(txt_ai_advice.text)
                                    }
                                }
                            }
                        }
                    } // End Page 2
                }
            }
        }

        // [区域 C] 右侧监控 (保留原有)
        Rectangle {
            Layout.preferredWidth: 320; Layout.fillHeight: true
            color: "white"; border.color: "#e0e0e0"; border.width: 1; z: 2
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 15; spacing: 15
                Label { text: "🗄️ 数据库实时映射"; font.bold: true; color: "#7f8c8d" }
                ListView {
                    Layout.fillWidth: true; Layout.preferredHeight: 300; clip: true; model: ListModel { id: dbMonitorModel }
                    delegate: Column {
                        width: parent.width; spacing: 5
                        Label { text: model.group; font.bold: true; font.pixelSize: 11; color: "#bdc3c7" }
                        Repeater {
                            model: model.items
                            delegate: RowLayout { width: parent.width; Label { text: modelData.label; Layout.fillWidth: true; color: "#555" } Label { text: modelData.val; color: modelData.ok ? "#27ae60" : "#e74c3c"; font.bold: true } }
                        }
                        Rectangle { width: parent.width; height: 1; color: "#f5f5f5"; visible: index < dbMonitorModel.count-1 }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: "#eee" }
                Label { text: "💬 实时问诊对话流"; font.bold: true; color: "#7f8c8d" }
                ListView {
                    id: chatListView; Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 8
                    model: ListModel { id: chatLogModel }
                    delegate: Rectangle {
                        width: parent.width; height: msgCol.implicitHeight + 16; color: model.role === "AI" ? "#f8f9fa" : "#e3f2fd"; radius: 6
                        ColumnLayout { id: msgCol; anchors.fill: parent; anchors.margins: 8; RowLayout { Label { text: model.role === "AI" ? "🤖 AI" : "👤 患者"; font.bold: true; font.pixelSize: 10; color: "#7f8c8d" } Item { Layout.fillWidth: true } Label { text: model.time; font.pixelSize: 10; color: "#bdc3c7" } } Label { text: model.content; Layout.fillWidth: true; wrapMode: Text.Wrap; color: "#2c3e50" } }
                    }
                }
            }
        }
    }
}