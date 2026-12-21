import json
import re
import os
from datetime import datetime
from PySide6.QtCore import QObject, Slot, Signal, QTimer, QThreadPool
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session
from urllib.parse import unquote

# [原有依赖]
from logger_module import get_logger
from models import Patient, Assessment, ChatLog, SystemState
from session import SessionManager
from global1 import calculate_age
from handler import GlimHandler

# [新增依赖] - 整合你的 AI 模块
from picture import HybridMedicalProcessor
from rag_core import KnowledgeBaseManager
from rag_workers import ImageProcessWorker, RagSearchWorker

log = get_logger("DoctorController")


class DoctorController(QObject):
    """
    医生端主控制器 (The Brain)
    职责：
    1. 负责 UI 信号交互与数据分发
    2. 负责患者档案管理 (CRUD)
    3. 调度具体的业务 Handler 执行计算与导出
    4. [新增] 负责图像识别与 RAG 诊疗建议流程
    """

    # ========================================================
    # 定义信号 (与 QML 通信)
    # ========================================================
    patientListChanged = Signal(list)  # 患者列表刷新
    basicInfoChanged = Signal(str)  # 基础信息刷新
    doctorInputChanged = Signal(str)  # 医生输入区刷新
    aiDataChanged = Signal(str)  # AI 采集数据刷新
    monitorDataChanged = Signal(str, str)  # 右侧监控数据刷新
    glimResultChanged = Signal(str)  # 评估计算结果 (通用)
    exportFinished = Signal(bool, str)  # 导出完成通知

    # [新增] AI 与 RAG 相关信号
    processingStatusChanged = Signal(str)  # 通知 UI 当前处理进度 (如: "正在OCR...")
    aiAdviceChanged = Signal(str, str)  # 发送 (建议文本, 相似病例JSON)
    ragOperationFinished = Signal(bool, str)  # RAG 入库完成通知

    def __init__(self, db_session: Session):
        super().__init__()
        self.db = db_session
        self.session_manager = SessionManager(db_session)
        self._current_patient = None
        self._current_assessment = None
        self._last_search_keyword = ""
        self._current_assessment_type = 0  # 默认 0: GLIM, 2: PG-SGA

        # [新增] 1. 初始化线程池
        self.thread_pool = QThreadPool()
        log.info(f"[System] 线程池初始化完成，最大线程数: {self.thread_pool.maxThreadCount()}")

        # [新增] 2. 初始化 AI 引擎配置 (建议放入配置文件)
        self.api_key = "YOUR_DEEPSEEK_API_KEY"
        self.base_url = "https://api.deepseek.com"
        # 请确保此路径与你的项目结构一致
        self.m3e_path = os.path.join("models", "embedding", "m3e-base")

        log.info("[System] 正在初始化 AI 引擎 (OCR + LLM + RAG)...")
        try:
            self.img_processor = HybridMedicalProcessor(self.api_key, self.base_url)
            self.rag_manager = KnowledgeBaseManager(embedding_path=self.m3e_path)
            log.info("[System] AI 引擎初始化成功")
        except Exception as e:
            log.error("System", "AI 引擎初始化失败", e)

        # 启动定时器
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._auto_refresh)
        self.timer.start(2000)

    def _auto_refresh(self):
        """定时刷新任务：同步数据库、刷新 UI 并触发重算"""
        if self._current_assessment:
            self.db.commit()
            self._emit_ai_data()
            self._emit_monitor_data()
            # 自动触发当前选中的量表计算
            self.calculate_glim()

    # ========================================================
    # [新增] F. 图像识别与 RAG 业务流
    # ========================================================
    @Slot(str)
    def upload_patient_images(self, folder_path):
        """
        [入口] UI 调用此方法上传图片文件夹
        """
        # [DEBUG] 打印原始接收路径
        log.info(f"[UI_Interact] 收到上传请求，原始路径: {folder_path}")

        # 1. 路径清洗
        clean_path = folder_path
        # 去除协议前缀
        if clean_path.startswith("file:///"):
            clean_path = clean_path[8:]
        elif clean_path.startswith("file://"):
            clean_path = clean_path[7:]

        # [关键修复] URL 解码 (将 %5B 转回 [, %5D 转回 ] 等)
        clean_path = unquote(clean_path)

        # 规范化路径分隔符 (Windows兼容 / -> \)
        clean_path = os.path.normpath(clean_path)

        log.info(f"[UI_Interact] 解码并清洗后的绝对路径: {clean_path}")

        # 2. 检查患者选中状态
        if not self._current_patient:
            log.error("CTRL", "上传失败：未选择患者")
            self.processingStatusChanged.emit("错误：请先选择一位患者")
            return

        # 3. 检查路径是否存在
        if not os.path.exists(clean_path):
            # 这次应该能通过了
            log.error("SYS", f"路径不存在或不可读: {clean_path}")
            self.processingStatusChanged.emit(f"错误：路径无效 -> {clean_path}")
            return

        self.processingStatusChanged.emit("正在启动 OCR 识别引擎...")

        try:
            # 4. 创建图像处理 Worker
            worker = ImageProcessWorker(clean_path, self.img_processor)
            worker.signals.progress.connect(self.processingStatusChanged.emit)
            worker.signals.error.connect(self._on_worker_error)
            worker.signals.finished.connect(self._on_image_process_finished)

            # 5. 放入线程池
            self.thread_pool.start(worker)
            log.info(f"[SYS] OCR Worker 已提交至线程池")

        except Exception as e:
            log.error("SYS", "启动 Worker 失败", e)
            self.processingStatusChanged.emit(f"系统错误: 无法启动线程 {e}")
    # [新增] 专门处理 Worker 错误的槽函数
    @Slot(str)
    def _on_worker_error(self, err_msg):
        log.error("WORKER", f"后台线程报告错误: {err_msg}")
        self.processingStatusChanged.emit(f"处理出错: {err_msg}")
    def _on_image_process_finished(self, result_json):
        """[回调] 图片处理完成"""
        self.processingStatusChanged.emit("图像处理完成，正在分析数据...")

        # 1. 将提取的数据映射到数据库字段 (更新 Assessment 表)
        self._map_ai_result_to_db(result_json)

        # 2. 自动启动 RAG 建议生成
        self._start_rag_generation(result_json)

    def _map_ai_result_to_db(self, ai_data):
        """将 AI 提取的非结构化数据填入 Assessment 表"""
        if not self._current_assessment: return

        log.info(f"[AI] 收到结构化数据: {ai_data.get('patient_id_hash', 'Unknown')}")

        # 示例：尝试从 history 中提取最新的一次记录来填充
        # 注意：picture.py目前的prompt主要提取 profile 和 strategy，
        # 如果需要提取体重/白蛋白，需要修改 picture.py 中的 system_prompt。
        # 这里演示如何处理已有的 profile 信息。

        try:
            if 'history' in ai_data and len(ai_data['history']) > 0:
                # 取最近的一条记录
                latest_record = ai_data['history'][-1]

                # 假设我们将 'profile' (病情概括) 存入 Assessment 的备注或特定字段
                # 这里暂时演示存入一个假定的字段，或者仅仅是打印日志
                # 如果你的 Assessment 表有 'diagnosis_summary' 字段:
                # self._current_assessment.diagnosis_summary = latest_record.get('profile', '')

                # 如果 AI 提取到了年龄/性别，可以校验患者信息
                ai_age = ai_data['base_info'].get('age')
                if ai_age and ai_age != "未知":
                    log.info(f"[AI] 识别到患者年龄: {ai_age}")

            # 提交更改
            self.db.commit()
            self._emit_ai_data()  # 刷新 UI

        except Exception as e:
            log.error("AI", "数据映射数据库失败", e)

    def _start_rag_generation(self, ai_data):
        """
        启动 RAG 生成建议
        [修改]：直接读取数据库指标拼接成文本，传给 Worker
        """
        self.processingStatusChanged.emit("正在整合院内数据...")

        # 1. 【新增】直接从数据库对象读取关键指标，拼成一段“小抄”给AI看
        a = self._current_assessment
        p = self._current_patient

        # 简单的计算 BMI
        bmi = "--"
        if a.weight_current_kg and a.height_cm:
            bmi = f"{a.weight_current_kg / ((a.height_cm / 100) ** 2):.1f}"

        # 拼接“当前院内评估数据”文本
        db_context_str = f"""
        【当前患者院内实测数据 (高优先级)】
        - 基本信息: {p.gender}, {calculate_age(p.dob)}岁, BMI: {bmi}
        - 营养指标: 体重 {a.weight_current_kg or '--'}kg, 白蛋白 {a.lab_albumin_g_l or '--'}g/L
        - 筛查状态: 进食减少{a.intake_reduction_pct or 0}%, {'有' if a.has_chronic_inflammation else '无'}慢性炎症
        - 查体: 水肿等级 {a.edema_level or 0}, 肌肉消耗 {a.muscle_wasting_level or 0}
        """

        log.info(f"[SYS] 已提取数据库摘要: {db_context_str.strip().replace(chr(10), ' ')}")

        # 2. 启动 Worker (传入 db_context_str)
        try:
            worker = RagSearchWorker(
                ai_data,
                self.rag_manager,
                self.img_processor.client,
                self.img_processor.remote_model_name,
                extra_context=db_context_str  # <--- 把这个字符串传进去
            )
            worker.signals.progress.connect(self.processingStatusChanged.emit)
            worker.signals.finished.connect(self._on_rag_finished)
            worker.signals.error.connect(self._on_worker_error)

            self.thread_pool.start(worker)
        except Exception as e:
            log.error("SYS", "启动 RAG Worker 失败", e)

    def _on_rag_finished(self, result):
        """[回调] RAG 完成"""
        advice = result["advice"]
        # 将相似病例列表转为 JSON 字符串发给前端展示
        cases_json = json.dumps(result["similar_cases"], ensure_ascii=False)

        self.aiAdviceChanged.emit(advice, cases_json)
        self.processingStatusChanged.emit("AI 分析完成，请查看建议")

    @Slot(str)
    def confirm_consultation(self, doctor_notes):
        """
        [入口] 医生点击‘结束诊疗’
        功能：将当前患者数据 + 医生最终建议 -> 写入向量库 (闭环学习)
        """
        if not self._current_assessment or not self._current_patient:
            self.ragOperationFinished.emit(False, "未选择患者")
            return

        self.processingStatusChanged.emit("正在归档病例...")

        try:
            # 1. 构造要存入向量库的完整数据
            # 结合数据库中的客观指标 + 医生的主观建议
            record_to_save = {
                "base_info": {
                    "gender": self._current_patient.gender,
                    "age": calculate_age(self._current_patient.dob),
                    "mrn": self._current_patient.mrn  # 仅用于索引，实际应用可脱敏
                },
                "history": [{
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "profile": "GLIM/PG-SGA 营养评估数据",
                    "strategy": doctor_notes,  # 医生的最终建议 (这是最有价值的部分)
                    "assessment_data": {
                        "weight": self._current_assessment.weight_current_kg,
                        "albumin": self._current_assessment.lab_albumin_g_l,
                        "bmi": self._current_assessment.weight_current_kg / ((
                                                                                         self._current_assessment.height_cm / 100) ** 2) if self._current_assessment.height_cm else None,
                        "diagnosis": "营养不良风险" if (
                                                                   self._current_assessment.nrs_disease_severity_score or 0) >= 3 else "低风险"
                    }
                }]
            }

            # 2. 存入向量库 (由于是单条插入，且是在内存中操作 FAISS，速度很快，可以直接在主线程做)
            # 如果非常慢，建议也放入 Worker
            self.rag_manager.add_record(record_to_save)

            self.ragOperationFinished.emit(True, "病例已成功归档并加入知识库")
            log.audit("RAG", f"新病例已入库: {self._current_patient.name}")

        except Exception as e:
            log.error("RAG", "入库失败", e)
            self.ragOperationFinished.emit(False, f"归档失败: {str(e)}")
        finally:
            self.processingStatusChanged.emit("就绪")

    # ========================================================
    # A. 状态切换 (支持多量表切换)
    # ========================================================

    @Slot(int)
    def set_assessment_type(self, index):
        """切换当前使用的审查表类型"""
        self._current_assessment_type = index
        log.audit("Doctor", f"切换评估量表类型为: {index}")
        self.calculate_glim()

    # ========================================================
    # B. 患者管理 (CRUD)
    # ========================================================

    @Slot(str)
    def search_patient(self, keyword):
        """搜索患者"""
        self._last_search_keyword = keyword.strip()
        self.refresh_patient_list()

    @Slot()
    def refresh_patient_list(self):
        """获取患者列表 (包含置顶排序逻辑)"""
        query = self.db.query(Patient)
        if self._last_search_keyword:
            kw = f"%{self._last_search_keyword}%"
            query = query.filter(or_(Patient.name.like(kw), Patient.mrn.like(kw)))

        # 优先级：是否置顶 > 更新时间
        patients = query.order_by(desc(Patient.is_pinned), desc(Patient.updated_at)).all()

        data = []
        for p in patients:
            risk = "未评估"
            last_asm = self.db.query(Assessment).filter_by(patient_id=p.id).order_by(desc(Assessment.id)).first()
            if last_asm:
                if last_asm.status == 0:
                    risk = "评估中"
                elif (last_asm.nrs_disease_severity_score or 0) >= 3:
                    risk = "高风险"
                else:
                    risk = "低风险"

            data.append({
                "id": p.id, "name": p.name, "mrn": p.mrn, "risk": risk,
                "gender": p.gender, "age": str(calculate_age(p.dob)) + "岁",
                "isPinned": p.is_pinned == 1
            })
        self.patientListChanged.emit(data)

    @Slot(int)
    def delete_patient(self, patient_id):
        """物理删除患者档案"""
        try:
            p = self.db.query(Patient).filter_by(id=patient_id).first()
            if p:
                self.db.delete(p)
                self.db.commit()
                if self._current_patient and self._current_patient.id == patient_id:
                    self._current_patient = None
                    self._current_assessment = None
                self.refresh_patient_list()
        except Exception as e:
            log.error("DB", "删除失败", e)
            self.db.rollback()

    @Slot(int)
    def toggle_pin_patient(self, patient_id):
        """置顶/取消置顶"""
        p = self.db.query(Patient).filter_by(id=patient_id).first()
        if p:
            p.is_pinned = 1 if p.is_pinned == 0 else 0
            self.db.commit()
            self.refresh_patient_list()

    @Slot(str, str, str, str, str, str)
    def create_new_patient(self, name, mrn, gender, dob, ward, bed):
        """创建新患者"""
        if not re.match(r"^\d{4}(-\d{2}-\d{2})?$", dob):
            dob = datetime.now().strftime("%Y-%m-%d")
        try:
            new_p = Patient(name=name, mrn=mrn, gender=gender, dob=dob, ward_name=ward, bed_number=bed, status=0)
            self.db.add(new_p)
            self.db.commit()
            self.refresh_patient_list()
            self.select_patient(new_p.id)
        except Exception as e:
            log.error("DB", "创建失败", e)
            self.db.rollback()

    @Slot(int, str, str, str, str, str, str)
    def update_patient_basic_info(self, pid, name, mrn, gender, dob, ward, bed):
        """编辑患者基本信息"""
        try:
            p = self.db.query(Patient).filter_by(id=pid).first()
            if p:
                p.name, p.mrn, p.gender, p.dob = name, mrn, gender, dob
                p.ward_name, p.bed_number = ward, bed
                self.db.commit()
                self.refresh_patient_list()
                if self._current_patient and self._current_patient.id == pid:
                    self._emit_basic_info()
        except Exception as e:
            log.error("DB", "更新失败", e)

    # ========================================================
    # C. 数据选中与同步
    # ========================================================

    @Slot(int)
    def select_patient(self, patient_id):
        """选中患者并初始化评估环境"""
        assessment = self.session_manager.switch_patient(patient_id, auto_create=True)
        if not assessment: return

        self._current_patient = self.db.query(Patient).filter_by(id=patient_id).first()
        self._current_assessment = assessment

        self._emit_basic_info()
        self._emit_doctor_input()
        self._emit_ai_data()
        self._emit_monitor_data()
        self.calculate_glim()

        # 同步系统全局激活状态
        try:
            state = self.db.query(SystemState).filter_by(key="active_patient_id").first()
            if not state:
                self.db.add(SystemState(key="active_patient_id", value=str(patient_id)))
            else:
                state.value = str(patient_id)
            self.db.commit()
        except:
            pass

    def _emit_basic_info(self):
        p = self._current_patient
        info = {
            "id": p.id, "name": p.name, "mrn": p.mrn,
            "info": f"{p.gender} / {calculate_age(p.dob)}岁",
            "ward": f"{p.ward_name} {p.bed_number}",
            "dob": p.dob, "gender": p.gender
        }
        self.basicInfoChanged.emit(json.dumps(info))

    def _emit_doctor_input(self):
        a = self._current_assessment
        data = {
            "edema_level": a.edema_level,
            "muscle_wasting_level": a.muscle_wasting_level,
            "fat_loss_level": a.fat_loss_level,
            "lab_albumin": str(a.lab_albumin_g_l) if a.lab_albumin_g_l else "",
            "has_chronic_inflammation": a.has_chronic_inflammation
        }
        self.doctorInputChanged.emit(json.dumps(data))

    def _emit_ai_data(self):
        """发送数据至 UI"""
        a = self._current_assessment
        fmt_w = lambda x: f"{x} kg" if x else "--"
        fmt_yn = lambda x: "是" if x == 1 else ("否" if x == 0 else "--")

        syms = []
        if a.sym_nausea: syms.append("恶心")
        if a.sym_vomiting: syms.append("呕吐")
        if a.sym_diarrhea: syms.append("腹泻")
        if a.sym_constipation: syms.append("便秘")
        if getattr(a, 'sym_dry_mouth', 0): syms.append("口干")
        if getattr(a, 'sym_dysphagia', 0): syms.append("吞咽困难")

        sym_str = "、".join(syms) if syms else ("无明显症状" if a.sym_no_appetite is not None else "--")

        data = {
            "weight_current": fmt_w(a.weight_current_kg),
            "weight_loss_unintentional": fmt_yn(a.is_weight_loss_unintentional),
            "intake_change": f"减少 {a.intake_reduction_pct}%" if a.intake_reduction_pct is not None else "--",
            "diet_type": ["正常", "软食", "流质", "禁食", "管饲"][
                a.diet_consistency_type] if a.diet_consistency_type is not None else "--",
            "reduction_days": f"{a.reduction_duration_days} 天" if a.reduction_duration_days is not None else "--",
            "symptoms_list": sym_str,
            "activity_level": ["正常", "稍差", "卧床<12h", "卧床>50%", "卧床不起"][
                a.activity_level] if a.activity_level is not None else "--",
            "raw": {
                k: str(getattr(a, k) or "") for k in [
                    "weight_current_kg", "weight_1m_ago_kg", "weight_3m_ago_kg", "weight_6m_ago_kg", "height_cm",
                    "is_weight_loss_unintentional", "intake_reduction_pct", "diet_consistency_type",
                    "reduction_duration_days", "activity_level", "edema_level", "muscle_wasting_level",
                    "fat_loss_level", "has_chronic_inflammation", "lab_albumin_g_l", "weight_change_2w_trend",
                    "intake_change_type", "sym_no_appetite", "sym_nausea", "sym_vomiting", "sym_diarrhea",
                    "sym_constipation",
                    "sym_dry_mouth", "sym_dysphagia", "sym_early_satiety", "sym_pain_level", "sym_taste_abnormal",
                    "sym_smell_bothers"
                ]
            }
        }
        self.aiDataChanged.emit(json.dumps(data))

    def _emit_monitor_data(self):
        if not self._current_assessment: return
        a = self._current_assessment
        bmi = f"{a.weight_current_kg / ((a.height_cm / 100) ** 2):.1f}" if a.weight_current_kg and a.height_cm else "--"

        monitor_list = [
            {"group": "人体测量 (AI)", "items": [
                {"label": "身高", "val": f"{a.height_cm or '--'} cm", "ok": a.height_cm is not None},
                {"label": "体重", "val": f"{a.weight_current_kg or '--'} kg", "ok": a.weight_current_kg is not None},
                {"label": "BMI", "val": bmi, "ok": bmi != "--"},
            ]},
            {"group": "医嘱与查体 (Doctor)", "items": [
                {"label": "白蛋白", "val": f"{a.lab_albumin_g_l or '--'}", "ok": a.lab_albumin_g_l is not None},
                {"label": "查体录入", "val": "完成" if a.edema_level is not None else "待查",
                 "ok": a.edema_level is not None},
            ]}
        ]
        logs = self.db.query(ChatLog).filter_by(assessment_id=a.id).order_by(ChatLog.timestamp).all()
        chat_data = [
            {"role": "AI" if l.sender == "ai" else "患者", "content": l.content, "time": l.timestamp.strftime("%H:%M")}
            for l in logs]
        self.monitorDataChanged.emit(json.dumps(monitor_list), json.dumps(chat_data))

    # ========================================================
    # D. 业务逻辑调度
    # ========================================================

    @Slot()
    def calculate_glim(self):
        """调度评估计算"""
        if not self._current_patient or not self._current_assessment:
            self.glimResultChanged.emit(json.dumps({"is_valid": False, "msg": "未选择患者"}));
            return

        if self._current_assessment_type == 0:  # GLIM
            result = GlimHandler.process_assessment(self._current_patient, self._current_assessment)
        elif self._current_assessment_type == 2:  # PG-SGA
            result = GlimHandler.process_pgsga(self._current_patient, self._current_assessment)
        else:
            result = {"is_valid": False, "msg": "该量表计算逻辑正在开发中..."}
        self.glimResultChanged.emit(json.dumps(result))

    @Slot(str)
    def export_glim_word(self, save_path):
        """调度报告导出"""
        if not self._current_patient or not self._current_assessment:
            self.exportFinished.emit(False, "无记录");
            return

        if self._current_assessment_type == 2:
            success, msg = GlimHandler.export_pgsga_word(self._current_patient, self._current_assessment, save_path)
        else:
            success, msg = GlimHandler.export_word(self._current_patient, self._current_assessment, save_path)
        self.exportFinished.emit(success, msg)

    # ========================================================
    # E. 通用更新接口
    # ========================================================

    @Slot(str, str)
    def update_assessment_field(self, field, value_str):
        """通用更新接口：智能转换类型并重算"""
        if not self._current_assessment: return
        value_str = str(value_str).strip()
        final_val = None
        if value_str:
            try:
                int_fields = [
                    'intake_reduction_pct', 'edema_level', 'muscle_wasting_level',
                    'diet_consistency_type', 'activity_level', 'fat_loss_level',
                    'has_chronic_inflammation', 'sym_no_appetite', 'sym_nausea',
                    'sym_vomiting', 'sym_diarrhea', 'sym_constipation',
                    'is_weight_loss_unintentional', 'weight_change_2w_trend', 'reduction_duration_days',
                    'intake_change_type', 'sym_dry_mouth', 'sym_dysphagia',
                    'sym_early_satiety', 'sym_pain_level', 'sym_taste_abnormal', 'sym_smell_bothers'
                ]
                final_val = int(float(value_str)) if field in int_fields else float(value_str)
            except ValueError:
                return

        if hasattr(self._current_assessment, field):
            setattr(self._current_assessment, field, final_val)
            self.db.commit()
            log.audit("Doctor", f"修正数据: {field} -> {final_val}")
            self._emit_ai_data()
            self._emit_doctor_input()
            self.calculate_glim()