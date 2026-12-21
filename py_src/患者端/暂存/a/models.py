from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Text, CheckConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime

# 导入全局状态机工具
from global_utils import ModelStateMixin

Base = declarative_base()


# ==========================================
# 1. 基础档案 (基本信息类别)
# ==========================================

class Patient(Base, ModelStateMixin):
    """患者基础档案表：存储患者个人相对静态的信息"""
    __tablename__ = 'patients'
    patient_id = Column(Integer, primary_key=True, autoincrement=True)
    mrn = Column(String, unique=True, nullable=False)  # 医院病历号 (Medical Record Number)
    name = Column(String, nullable=False)  # 患者姓名 [cite: 1, 232]
    gender = Column(String, CheckConstraint("gender IN ('M', 'F')"))  # 性别：M-男, F-女
    dob = Column(DateTime, nullable=False)  # 出生日期
    phone = Column(String)  # 联系电话
    emergency_contact = Column(String)  # 紧急联系人
    created_by = Column(String)  # 创建该档案的医生
    created_at = Column(DateTime, default=datetime.datetime.now)  # 档案创建时间

    visits = relationship("Visit", back_populates="patient")


class Visit(Base, ModelStateMixin):
    """就诊信息表：记录患者某一次具体的就诊状态"""
    __tablename__ = 'visits'
    visit_id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.patient_id'), nullable=False)
    admission_date = Column(DateTime, nullable=False, default=datetime.datetime.now)  # 入院/就诊日期
    department = Column(String, nullable=False)  # 就诊科室 [cite: 82, 232]
    ward_name = Column(String, nullable=False)  # 病区
    bed_number = Column(String, nullable=False)  # 床位号
    primary_diagnosis = Column(Text)  # 第一诊断 (主诉疾病)
    secondary_diagnosis = Column(Text)  # 次要诊断
    admitting_doctor = Column(String)  # 收治医生
    nutrition_specialist = Column(String)  # 负责营养师
    assessment_purpose = Column(Text)  # 本次营养评估的目的
    created_at = Column(DateTime, default=datetime.datetime.now)

    patient = relationship("Patient", back_populates="visits")
    assessments = relationship("Assessment", back_populates="visit")


# ==========================================
# 2. 评估主表 (工作流状态机)
# ==========================================

class Assessment(Base, ModelStateMixin):
    """评估任务主表：管理评估流程的状态与时间轴"""
    __tablename__ = 'assessments'
    assessment_id = Column(Integer, primary_key=True, autoincrement=True)
    visit_id = Column(Integer, ForeignKey('visits.visit_id'), nullable=False)

    # 流程状态：created-已创建, ai_interviewing-AI问诊中, tab_selection-选项卡勾选中, doctor_review-医生审核中, completed-已完成
    status = Column(String, CheckConstraint(
        "status IN ('created', 'ai_interviewing', 'tab_selection', 'doctor_review', 'completed')"), default='created')

    ai_questions_completed = Column(Integer, default=0)  # AI问诊已完成的轮次
    tabs_completed = Column(Integer, default=0)  # 选项卡已完成的个数
    doctor_review_completed = Column(Integer, default=0)  # 医生端操作完成标志

    created_at = Column(DateTime, default=datetime.datetime.now)
    ai_started_at = Column(DateTime)  # AI问诊开始时间
    ai_completed_at = Column(DateTime)  # AI问诊结束时间
    tabs_started_at = Column(DateTime)  # 选项卡操作开始时间
    tabs_completed_at = Column(DateTime)  # 选项卡操作结束时间
    doctor_review_started_at = Column(DateTime)  # 医生审核开始时间
    doctor_review_completed_at = Column(DateTime)  # 医生审核结束时间

    visit = relationship("Visit", back_populates="assessments")
    ai_data = relationship("AICollectedData", uselist=False, back_populates="assessment")
    tab_data = relationship("TabCollectedData", uselist=False, back_populates="assessment")
    doctor_data = relationship("DoctorCollectedData", uselist=False, back_populates="assessment")
    results = relationship("AssessmentResult", uselist=False, back_populates="assessment")
    chat_logs = relationship("AIConversationLog", back_populates="assessment")


# ==========================================
# 3. 多源数据采集层
# ==========================================

class AICollectedData(Base, ModelStateMixin):
    """AI 引导问诊提取数据：对应主观描述类字段 """
    __tablename__ = 'ai_collected_data'
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey('assessments.assessment_id'), nullable=False)

    # 体重史数据 (AI 从对话中提取) [cite: 134, 232, 316]
    weight_current_kg = Column(Float)  # 患者自述当前体重
    weight_1_month_ago_kg = Column(Float)  # 一个月前体重
    weight_3_months_ago_kg = Column(Float)  # 三个月前体重
    weight_6_months_ago_kg = Column(Float)  # 半年前体重
    weight_change_description = Column(Text)  # AI 对体重变化趋势的文本总结

    # 饮食数据 (AI 从对话中提取) [cite: 127, 211, 232, 316]
    usual_food_intake = Column(Text)  # 平时进食习惯
    recent_food_intake_change = Column(Text)  # 近期进食量的变化描述
    appetite_change_description = Column(Text)  # 胃口/食欲的变化描述
    difficulty_eating = Column(Text)  # 吞咽或咀嚼困难描述
    food_preferences = Column(Text)  # 饮食偏好或忌口描述

    # 症状与生活质量
    symptoms_description = Column(Text)  # 伴随症状的综合描述
    pain_description = Column(Text)  # 疼痛部位与性质描述
    digestive_issues_description = Column(Text)  # 消化系统问题的详细叙述
    daily_activity_description = Column(Text)  # 日常体力活动能力的描述
    exercise_habits = Column(Text)  # 运动习惯
    sleep_quality = Column(Text)  # 睡眠质量

    ai_confidence_score = Column(Float)  # AI 提取数据的平均置信度
    ai_extraction_timestamp = Column(DateTime, default=datetime.datetime.now)

    assessment = relationship("Assessment", back_populates="ai_data")


class TabCollectedData(Base, ModelStateMixin):
    """选项卡选择数据：对应患者端结构化勾选字段 """
    __tablename__ = 'tab_collected_data'
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey('assessments.assessment_id'), nullable=False)

    # 症状布尔勾选 (患者在选项卡中点击) [cite: 141, 142, 232, 316]
    has_nausea = Column(Boolean, default=False)  # 是否恶心
    has_vomiting = Column(Boolean, default=False)  # 是否呕吐
    has_diarrhea = Column(Boolean, default=False)  # 是否腹泻
    has_constipation = Column(Boolean, default=False)  # 是否便秘
    has_mouth_dry = Column(Boolean, default=False)  # 是否口干
    has_dysphagia = Column(Boolean, default=False)  # 是否吞咽困难
    has_early_satiety = Column(Boolean, default=False)  # 是否早饱
    has_anorexia = Column(Boolean, default=False)  # 是否厌食
    has_pain = Column(Boolean, default=False)  # 是否疼痛
    has_fever = Column(Boolean, default=False)  # 是否发热

    # 结构化选择项 (患者点击单选/多选) [cite: 127, 232, 316]
    intake_reduction_ratio = Column(String)  # 进食减少的比例 (如 <25%, 50%)
    diet_consistency = Column(String)  # 饮食性状 (如流质、软食)
    weight_change_2w_trend = Column(String)  # 近两周体重趋势
    activity_level = Column(String)  # 活动能力等级 (如卧床、受限)
    symptom_duration = Column(String)  # 症状持续时间

    tabs_completed_count = Column(Integer, default=0)  # 已完成的选项卡数量
    tabs_total_count = Column(Integer, default=0)  # 总需完成的选项卡数量

    assessment = relationship("Assessment", back_populates="tab_data")


class DoctorCollectedData(Base, ModelStateMixin):
    """医生查体数据：对应医生端录入的客观指标 """
    __tablename__ = 'doctor_collected_data'
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey('assessments.assessment_id'), nullable=False)

    # 身体测量指标 (医生实测) [cite: 191, 194, 232, 316]
    height_cm = Column(Float)  # 实测身高
    weight_measured_kg = Column(Float)  # 实测体重
    bmi = Column(Float)  # 计算得出的 BMI

    # 临床查体 (医生肉眼观察) [cite: 95, 96, 97, 232, 316]
    edema_present = Column(Boolean, default=False)  # 是否有水肿
    edema_severity = Column(String)  # 水肿严重程度
    muscle_wasting_present = Column(Boolean, default=False)  # 是否有肌肉消耗
    muscle_wasting_site = Column(String)  # 肌肉消耗部位 (如颞部、皮下)
    subcutaneous_fat_loss = Column(Boolean, default=False)  # 皮下脂肪是否减少

    # 实验室指标 (化验单数据) [cite: 109, 201, 232, 316]
    albumin_g_L = Column(Float)  # 白蛋白浓度 (g/L)
    hemoglobin_g_dL = Column(Float)  # 血红蛋白
    lymphocyte_count = Column(Float)  # 淋巴细胞计数

    # 专业评定 (医生基于经验的判断) [cite: 36, 180, 232, 316]
    disease_severity_score = Column(Integer)  # 疾病严重程度评分
    infection_status = Column(String)  # 感染状态
    metabolic_stress_level = Column(String)  # 代谢应激水平
    nutritional_risk_level = Column(String)  # 营养风险等级 (高/中/低)
    assessment_notes = Column(Text)  # 评估备注
    recommended_intervention = Column(Text)  # 推荐的干预措施 (如肠内营养)

    assessing_doctor = Column(String)  # 执行查体的医生
    assessment_date = Column(DateTime)  # 查体日期
    review_timestamp = Column(DateTime, default=datetime.datetime.now)

    assessment = relationship("Assessment", back_populates="doctor_data")


# ==========================================
# 4. 汇总结果与日志
# ==========================================

class AssessmentResult(Base, ModelStateMixin):
    """评估结果汇总表：存储最终生成的专业评分与报告 """
    __tablename__ = 'assessment_results'
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey('assessments.assessment_id'), nullable=False)

    # 专业量表结果 [cite: 150, 161, 232, 316]
    nrs2002_total_score = Column(Integer)  # NRS2002 总评分
    nrs2002_risk_level = Column(String)  # NRS2002 风险等级
    glim_diagnosis = Column(Text)  # GLIM 营养不良诊断结论
    glim_severity = Column(String)  # GLIM 严重程度
    sga_assessment = Column(String)  # SGA 评估结论
    pg_sga_total_score = Column(Integer)  # PG-SGA 总分
    pg_sga_triage = Column(String)  # PG-SGA 分级处理建议
    overall_risk_level = Column(String)  # 全局营养风险等级

    nutritional_recommendations = Column(Text)  # 最终营养建议
    monitoring_plan = Column(Text)  # 监测计划
    follow_up_schedule = Column(Text)  # 随访安排

    finalized_by = Column(String)  # 最终审核人
    finalized_at = Column(DateTime)  # 审核时间
    is_finalized = Column(Boolean, default=False)  # 是否已归档归档标志

    assessment = relationship("Assessment", back_populates="results")


class AIConversationLog(Base, ModelStateMixin):
    """AI 对话日志表：用于查阅原始问答实录，防止 AI 幻觉 """
    __tablename__ = 'ai_conversation_logs'
    log_id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey('assessments.assessment_id'), nullable=False)

    session_id = Column(String, nullable=False)  # 会话唯一 ID
    turn_number = Column(Integer)  # 对话轮次
    speaker = Column(String)  # 发言者：ai / patient [cite: 210, 211, 232, 316]
    message_type = Column(String)  # 消息类型 (问题/回答/指令)
    message_content = Column(Text)  # 对话原文内容 [cite: 210, 232, 316]
    extracted_entities = Column(Text)  # 从本条对话提取出的实体 (JSON 格式)
    extraction_confidence = Column(Float)  # 提取置信度
    response_time_ms = Column(Integer)  # 响应耗时
    created_at = Column(DateTime, default=datetime.datetime.now)

    assessment = relationship("Assessment", back_populates="chat_logs")


class WorkflowLog(Base, ModelStateMixin):
    """工作流操作日志表：记录系统层面的操作轨迹"""
    __tablename__ = 'assessment_workflow_logs'
    log_id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey('assessments.assessment_id'), nullable=False)

    workflow_step = Column(String)  # 对应的评估阶段
    event_type = Column(String)  # 事件类型 (开始/完成/报错)
    event_description = Column(Text)  # 事件详细描述
    user_role = Column(String)  # 操作人角色
    user_id = Column(String)  # 操作人 ID
    data_changes = Column(Text)  # 数据变更摘要 (JSON)
    event_timestamp = Column(DateTime, default=datetime.datetime.now)
    duration_seconds = Column(Integer)  # 该阶段持续时长