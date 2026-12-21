import json
from PySide6.QtCore import QObject, Slot, Signal, Property, QThread
from sqlalchemy.orm import Session
from sqlalchemy import and_
from logger_module import get_logger
import re

log = get_logger("PatientController")

from models import Assessment, AICollectedData, TabCollectedData, AIConversationLog
from llm_processor import IntegratedProcessor
from tab_manager import TabManager


class LLMWorker(QThread):
    finished = Signal(dict)

    def __init__(self, processor, history, missing_labels, current_target):
        super().__init__()
        self.processor = processor
        self.history = history
        self.missing = missing_labels
        self.target = current_target

    def run(self):
        try:
            result = self.processor.process_turn(self.history, self.missing, self.target)
            self.finished.emit(result)
        except Exception as e:
            self.finished.emit({"extraction_status": "none", "ai_response": "系统繁忙。"})


class PatientFlowController(QObject):
    instructionSignal = Signal(str)
    sessionChanged = Signal()

    def __init__(self, db_session: Session, api_key: str):
        super().__init__()
        self.db = db_session
        self.processor = IntegratedProcessor(api_key)
        self.tab_manager = TabManager()

        self._current_patient_id = None
        self._current_visit_id = None
        self._current_assessment_id = None
        self._target_field = "weight_current_kg"
        self.chat_history = []
        log.audit("SYS", "控制器初始化完成")

    @Property(int, notify=sessionChanged)
    def currentAssessmentId(self):
        """补回了被删掉的 Property 供 QML 使用"""
        return self._current_assessment_id or 0

    @Slot(int, int)
    def switch_patient_session(self, patient_id, visit_id):
        log.audit("UI", f"切换会话: Patient {patient_id}")
        self._current_patient_id = patient_id
        self._current_visit_id = visit_id

        assessment = self.db.query(Assessment).filter(
            and_(Assessment.visit_id == visit_id, Assessment.status != 'completed')
        ).first()

        if not assessment:
            assessment = Assessment(visit_id=visit_id, status='ai_interviewing')
            self.db.add(assessment)
            self.db.flush()
            self.db.add(AICollectedData(assessment_id=assessment.assessment_id))
            self.db.add(TabCollectedData(assessment_id=assessment.assessment_id))
            self.db.commit()

        self._current_assessment_id = assessment.assessment_id
        self.sessionChanged.emit()
        self.instructionSignal.emit(json.dumps({"text": "您好，我是您的智能营养助手。我们需要聊聊，可以吗？", "mode": 0}))

    @Slot(str)
    def handle_user_input(self, user_text):
        if not self._current_assessment_id: return
        log.audit("UI", "接收输入", user_text)
        self.save_chat_log("patient", user_text)
        self.chat_history.append({"role": "user", "content": user_text})

        ai_record = self.db.query(AICollectedData).filter_by(assessment_id=self._current_assessment_id).first()
        status_report = ai_record.get_field_status()

        if not status_report["missing"]:
            self.instructionSignal.emit(json.dumps({"text": "所有信息采集完成，谢谢！", "mode": 0}))
            return

        self.worker = LLMWorker(self.processor, self.chat_history, status_report["raw_missing"], self._target_field)
        self.worker.finished.connect(self.on_llm_finished)
        self.worker.start()
        self.instructionSignal.emit(json.dumps({"text": "...", "mode": -1}))

    def on_llm_finished(self, result):
        """
        处理大模型返回的结构化结果，包含数据清洗、动态入库和字段轮转逻辑
        """
        import re  # 确保在文件顶部或方法内导入正则
        log.audit("LLM_RES", "收到模型回复", result)

        # 1. 数据清洗与入库逻辑
        if result.get("extraction_status") == "complete":
            raw_val = result.get("extracted_data", {}).get(self._target_field)

            if raw_val is not None:
                try:
                    ai_record = self.db.query(AICollectedData).filter_by(
                        assessment_id=self._current_assessment_id
                    ).first()

                    # 自动清洗：如果数据库字段是 Float，但 AI 返回了带单位的字符串 (例: "75kg")
                    cleaned_val = raw_val
                    if isinstance(raw_val, str):
                        # 匹配数字（包含小数点）
                        match = re.search(r"[-+]?\d*\.\d+|\d+", raw_val)
                        if match:
                            cleaned_val = float(match.group())
                        else:
                            cleaned_val = None  # 无法解析为数字

                    # 执行动态赋值
                    if cleaned_val is not None:
                        setattr(ai_record, self._target_field, cleaned_val)
                        self.db.commit()
                        log.audit("DB", f"成功落库字段: {self._target_field}", cleaned_val)

                    # 2. 字段轮转：更新下一个采集目标
                    # 容错处理：如果模型返回 weight_one... 自动转为 weight_1...
                    next_key = result.get("next_target_key", self._target_field)
                    self._target_field = next_key.replace("_one_", "_1_")

                except Exception as e:
                    self.db.rollback()
                    log.error("DB", f"写入字段 {self._target_field} 失败", e)

        # 3. 推送 AI 回复到 UI
        ai_reply = result.get("ai_response", "好的，我明白了。")
        self.chat_history.append({"role": "assistant", "content": ai_reply})
        self.save_and_notify_ui(ai_reply)

        # 4. 触发选项卡逻辑 (检查是否有待勾选的症状)
        try:
            ai_record = self.db.query(AICollectedData).filter_by(
                assessment_id=self._current_assessment_id
            ).first()
            status = ai_record.get_field_status()

            # 如果包含 has_ 开头的缺失字段，自动弹出消化系统选项卡
            if any(f.startswith("has_") for f in status["raw_missing"]):
                # 延迟一秒或随回复弹出
                config = self.tab_manager.get_popup_config("digestive_symptoms")
                self.instructionSignal.emit(json.dumps(config))
        except Exception as e:
            log.error("SYS", "选项卡触发检查失败", e)

    @Slot(str, str)
    def handle_tab_submit(self, category, json_data):
        """修复了参数匹配问题，现在接收 category 和 json_data"""
        log.audit("UI", f"收到选项卡提交: {category}")
        try:
            raw_data = json.loads(json_data)
            db_data = self.tab_manager.map_ui_to_db(category, raw_data)
            tab_record = self.db.query(TabCollectedData).filter_by(assessment_id=self._current_assessment_id).first()
            if tab_record:
                for key, val in db_data.items():
                    setattr(tab_record, key, val)
                self.db.commit()
                log.audit("DB", f"选项卡 [{category}] 数据已落库")
        except Exception as e:
            log.error("DB", "选项卡写入失败", e)

    def save_and_notify_ui(self, text, mode=0):
        self.save_chat_log("ai", text)
        self.instructionSignal.emit(json.dumps({"text": text, "mode": mode}))

    def save_chat_log(self, speaker, content):
        log_entry = AIConversationLog(
            assessment_id=self._current_assessment_id,
            session_id=str(self._current_assessment_id),
            speaker=speaker,
            message_content=content
        )
        self.db.add(log_entry)
        self.db.commit()