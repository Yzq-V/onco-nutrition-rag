import json
from PySide6.QtCore import QObject, Slot, Signal, Property, QThread, QTimer
from sqlalchemy.orm import Session
from sqlalchemy import desc
from logger_module import get_logger

# 引入核心组件
from models import Assessment, ChatLog, SystemState
from llm import IntegratedProcessor
from tab import TabManager
from state import AssessmentStateMachine
from session import SessionManager

log = get_logger("PatientController")


class LLMWorker(QThread):
    """
    通用 LLM 工作线程
    用于异步执行耗时的网络请求（提取/生成回复），防止阻塞 UI 主线程
    """
    finished = Signal(dict)

    def __init__(self, func, **kwargs):
        super().__init__()
        self.func = func
        self.kwargs = kwargs

    def run(self):
        try:
            # 执行传入的函数
            result = self.func(**self.kwargs)
            # 统一包装结果
            if not isinstance(result, dict):
                result = {"raw_result": result}
            self.finished.emit(result)
        except Exception as e:
            log.error("THREAD", "LLM 执行异常", e)
            self.finished.emit({"error": str(e)})


class PatientFlowController(QObject):
    """
    患者端主控制器
    职责：
    1. 监听 SystemState 实现与医生端同步
    2. 协调 LLM 提取与回复 (含重试/跳过逻辑)
    3. 驱动状态机流转
    """

    # ========================================================
    # Signals (前端通信接口)
    # ========================================================
    instructionSignal = Signal(str)
    sessionChanged = Signal()

    def __init__(self, db_session: Session, api_key: str):
        super().__init__()
        self.db = db_session

        # 1. 初始化核心组件
        self.processor = IntegratedProcessor(api_key)
        self.tab_manager = TabManager()
        self.state_machine = AssessmentStateMachine()
        self.session_manager = SessionManager(db_session)

        # 缓存 Worker
        self._worker = None

        # 2. 启动心跳监听 (医患同步)
        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(self._check_remote_command)
        self.sync_timer.start(1000)

        # 3. [核心] 容错与兜底机制
        self.retry_counts = {}  # 记录每个字段的连续失败次数
        self.MAX_RETRIES = 2  # 最大重试次数 (触发熔断)
        self.skipped_fields = set()  # 记录本轮会话中被跳过的字段 (防止死循环)

        log.audit("SYS", "控制器初始化完成 (Session Manager + Heartbeat + Fallback Logic)")

    # ========================================================
    # Properties
    # ========================================================
    @Property(int, notify=sessionChanged)
    def currentAssessmentId(self):
        """提供给 QML 调用的属性"""
        return self.session_manager.current_assessment_id or 0

    # ========================================================
    # Synchronization Logic (心跳同步)
    # ========================================================
    def _check_remote_command(self):
        """心跳监听：医生端切换患者时，患者端自动同步"""
        try:
            state = self.db.query(SystemState).filter_by(key="active_patient_id").first()
            if state and state.value:
                remote_pid = int(state.value)
                current_pid = self.session_manager.current_patient_id

                if remote_pid != current_pid:
                    log.audit("SYS", f"收到同步指令: 患者ID {current_pid} -> {remote_pid}")
                    self.switch_patient_session(remote_pid, visit_id=1)
        except Exception:
            pass

    # ========================================================
    # Context Logic (新增：支持多轮上下文理解)
    # ========================================================
    def get_recent_context(self, limit=6):
        """
        获取最近几轮的对话背景，帮助 Layer 1 理解语义指代
        :param limit: 获取消息条数 (6条约3轮对话)
        """
        asm_id = self.session_manager.current_assessment_id
        if not asm_id: return ""
        try:
            # 倒序查询数据库中该评估号的聊天记录
            logs = self.db.query(ChatLog).filter_by(assessment_id=asm_id) \
                .order_by(desc(ChatLog.timestamp)).limit(limit).all()

            context_list = []
            # 按时间正序排列：AI提问 -> 患者回答
            for l in reversed(logs):
                role = "AI提问" if l.sender == "ai" else "患者回答"
                context_list.append(f"{role}: {l.content}")
            return "\n".join(context_list)
        except Exception as e:
            log.error("DB", "获取上下文失败", e)
            return ""

    # ========================================================
    # Slots (UI 交互入口)
    # ========================================================

    @Slot(int, int)
    def switch_patient_session(self, patient_id, visit_id=1):
        """切换患者会话并重置容错状态"""
        assessment = self.session_manager.switch_patient(patient_id, visit_id)

        # 核心：重置重试计数与跳过列表
        self.retry_counts = {}
        self.skipped_fields = set()

        if assessment:
            self.sessionChanged.emit()
            self.notify_ui("您好，我是您的智能营养助手。为了更好地评估您的健康状况，我需要了解一些信息。我们开始吧？")
        else:
            self.notify_ui("无法加载患者信息，请等待医生建立档案...")

    @Slot(str)
    def handle_user_input(self, user_text):
        """
        [交互入口 A] 处理用户文本输入 (注入上下文)
        """
        if not self.session_manager.current_assessment_id:
            log.error("UI", "无活跃会话，忽略输入")
            return

        log.audit("UI", "接收输入", user_text)

        # 1. 提取多轮历史背景 (在保存当前文本前执行，以包含之前的AI问题)
        history_context = self.get_recent_context(limit=6)

        # 2. 保存用户日志
        self.save_chat_log("user", user_text)

        asm = self.session_manager.get_current_assessment()
        if not asm: return

        # 3. 状态机计算目标字段 (穿透逻辑跳过字段)
        target_field, field_desc, field_req, _ = self.state_machine.get_next_step(asm, ignore_list=self.skipped_fields)

        if target_field and target_field != 'complete':
            # 4. 启动 Layer 1: 提取 (增加了 history_context 参数)
            self._worker = LLMWorker(
                self.processor.analyze_data,
                user_input=user_text,
                target_field=target_field,
                field_desc=field_desc,
                field_req=field_req,
                history_context=history_context
            )
            # 绑定回调
            self._worker.finished.connect(
                lambda res: self._on_extraction_finished(res, user_text, target_field, field_desc))
            self._worker.start()
        else:
            # 无需提取，直接进入回复生成逻辑
            self._on_extraction_finished({"extraction_status": "none"}, user_text, None, None)

    def _on_extraction_finished(self, result, user_text, current_field, current_desc):
        """
        [内部回调 1] 提取完成 -> 状态决策(存库/跳过/重试) -> 决策下一步
        """
        log.audit("LLM_RES", "提取层完成", result)
        asm = self.session_manager.get_current_assessment()

        status = result.get("extraction_status")
        extracted_data = result.get("extracted_data", {})
        system_instruction = ""

        # [分支 A] 提取成功 (Complete)
        if status == "complete" and current_field:
            self._update_db(asm, extracted_data)
            self._handle_logic_branches(asm)  # 自动填0/补全逻辑
            self.db.commit()
            self.retry_counts[current_field] = 0

        # [分支 B] 用户主动跳过 (Skip) - "不记得了/没测过"
        elif status == "skip" and current_field:
            log.audit("FLOW", f"用户主动跳过: {current_field}")
            self.skipped_fields.add(current_field)
            self.retry_counts[current_field] = 0
            system_instruction = f"用户表示不记得【{current_desc}】。请温柔地安慰用户说没关系，医生稍后会核实，然后自然过渡到下一个问题。"

        # [分支 C] 提取失败 / 无效信息 (None)
        elif current_field:
            curr_count = self.retry_counts.get(current_field, 0) + 1
            self.retry_counts[current_field] = curr_count

            # [C-1] 达到最大重试，触发被动跳过
            if curr_count >= self.MAX_RETRIES:
                log.warning(f"字段 {current_field} 触发最大重试({curr_count})，强制跳过")
                self.skipped_fields.add(current_field)
                self.retry_counts[current_field] = 0
                system_instruction = f"用户似乎无法提供有效回答。请礼貌地建议“这个问题我们先放一放，稍后由医生来评估”，然后直接问下一个问题。"

            # [C-2] 继续追问重试
            else:
                log.info(f"字段 {current_field} 提取失败，重试 {curr_count}/{self.MAX_RETRIES}")
                reason = result.get("reasoning", "信息不明确")
                retry_instr = f"用户回答无效，原因是：{reason}。请换一种方式温柔地追问【{current_desc}】，引导用户回答。"
                self._generate_reply(user_text, retry_instr)
                return  # 重要：中断流转，等待下一次输入

        # 计算后续流转
        next_field, next_desc, next_req, ui_action = self.state_machine.get_next_step(asm,
                                                                                      ignore_list=self.skipped_fields)

        popup_config = None
        if not system_instruction:
            if ui_action and ui_action != 'none':
                popup_config = self.tab_manager.get_popup_config(ui_action)
                system_instruction = f"数据已更新。下一步必须引导用户填写屏幕弹出的【{next_desc}】卡片。请生成一句温柔的引导语，明确提示用户看屏幕操作。"
            elif next_field == 'complete':
                system_instruction = "所有评估已完成。请生成一句专业的结束语，感谢患者配合。"
            else:
                system_instruction = f"数据已更新。下一步目标是询问【{next_desc}】。请根据上下文自然过渡。注意：{next_req}。"

        self._generate_reply(user_text, system_instruction, popup_config)

    def _generate_reply(self, user_context, instruction, popup_config=None):
        """异步调用 Layer 2 生成口语回复"""
        self._worker = LLMWorker(
            self.processor.generate_reply,
            user_context=user_context,
            system_instruction=instruction
        )
        self._worker.finished.connect(lambda res: self._on_reply_finished(res, popup_config))
        self._worker.start()

    def _on_reply_finished(self, result, popup_config):
        """[内部回调 2] 刷新 UI 并保存日志"""
        ai_text = result.get("raw_result", "抱歉，系统繁忙。")
        self.save_chat_log("ai", ai_text)
        self.notify_ui(ai_text, popup_config=popup_config)

    @Slot(str, str)
    def handle_tab_submit(self, category, json_data):
        """[交互入口 B] 处理 UI 选项卡提交数据的完整逻辑"""
        if not self.session_manager.current_assessment_id: return
        log.audit("UI", f"收到选项卡提交: {category}")
        try:
            # 1. 解析与数据库映射
            raw_data = json.loads(json_data)
            db_data = self.tab_manager.map_ui_to_db(category, raw_data)

            # 2. 更新数据库记录
            asm = self.session_manager.get_current_assessment()
            self._update_db(asm, db_data)
            self._save_log(asm.id, "user", f"[UI Operation: {category}]", metadata=db_data)
            self._handle_logic_branches(asm)  # 逻辑检查
            self.db.commit()

            # 3. 清理重试状态
            for k in db_data.keys():
                if k in self.retry_counts: del self.retry_counts[k]

            # 4. 计算下一步路径
            next_field, next_desc, next_req, ui_action = self.state_machine.get_next_step(asm,
                                                                                          ignore_list=self.skipped_fields)

            popup_config = None
            if ui_action and ui_action != 'none':
                popup_config = self.tab_manager.get_popup_config(ui_action)
                instr = f"下一步需引导用户填写【{next_desc}】卡片。"
            elif next_field == 'complete':
                instr = "评估结束，请礼貌道别。"
            else:
                instr = f"下一步询问【{next_desc}】。"

            # 5. 生成反馈回复
            self._generate_reply("（用户已完成卡片填写）", instr, popup_config)
        except Exception as e:
            log.error("DB", "选项卡处理失败", e)
            self.notify_ui("数据提交异常，请重试。")

    # ========================================================
    # Logic Helpers (防御性编程与业务辅助)
    # ========================================================

    def _handle_logic_branches(self, asm: Assessment):
        """数据完整性保障：根据已有数据自动推导/填0逻辑"""
        # 体重逻辑：如果体重没降，后续相关字段填0
        if asm.weight_current_kg is not None and asm.weight_6m_ago_kg is not None:
            if asm.weight_current_kg >= asm.weight_6m_ago_kg:
                if asm.is_weight_loss_unintentional is None: asm.is_weight_loss_unintentional = 0
                if asm.weight_change_2w_trend is None: asm.weight_change_2w_trend = 0

        # 进食逻辑：如果没减少，后续细节填0
        if asm.intake_reduction_pct is not None and asm.intake_reduction_pct == 0:
            if asm.diet_consistency_type is None: asm.diet_consistency_type = 0
            if asm.reduction_duration_days is None: asm.reduction_duration_days = 0

        # 症状逻辑：如果没有核心GI症状，持续时间填0
        if asm.sym_no_appetite is not None:
            has_gi = any([asm.sym_nausea, asm.sym_vomiting, asm.sym_diarrhea, asm.sym_no_appetite])
            if not has_gi:
                if asm.symptom_duration_weeks is None: asm.symptom_duration_weeks = 0

    def _update_db(self, asm, data):
        """通过属性反射安全更新数据库对象"""
        for k, v in data.items():
            if hasattr(asm, k):
                setattr(asm, k, v)

    def _save_log(self, asm_id, sender, content, metadata=None):
        """保存聊天记录并持久化 Metadata 快照"""
        if not asm_id: return
        log.audit("DB", f"保存日志: {sender}", content[:30])
        entry = ChatLog(
            assessment_id=asm_id,
            session_id=str(asm_id),
            sender=sender,
            content=content,
            extracted_metadata=json.dumps(metadata, ensure_ascii=False) if metadata else None
        )
        self.db.add(entry)
        self.db.commit()

    def save_chat_log(self, sender, content):
        """通用日志快捷接口"""
        self._save_log(self.session_manager.current_assessment_id, sender, content)

    def notify_ui(self, text, popup_config=None):
        """通过信号通知 QML 界面更新"""
        payload = {"text": text}
        if popup_config: payload["popup"] = popup_config
        self.instructionSignal.emit(json.dumps(payload))