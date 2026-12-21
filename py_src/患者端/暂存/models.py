import datetime
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Text, func
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

# =============================================================================
# 1. 用户体系
# =============================================================================
class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    real_name = Column(String(50), nullable=False)
    role = Column(String(20), default='doctor')
    created_at = Column(DateTime, default=func.now())

# =============================================================================
# 2. 患者档案 (含置顶功能)
# =============================================================================
class Patient(Base):
    __tablename__ = 'patients'
    id = Column(Integer, primary_key=True, autoincrement=True)
    mrn = Column(String(50), unique=True, nullable=False)
    name = Column(String(50), nullable=False)
    gender = Column(String(10))
    dob = Column(String(20), nullable=False)
    ward_name = Column(String(50))
    bed_number = Column(String(20))
    admission_date = Column(String(20))
    principal_diagnosis = Column(Text)
    status = Column(Integer, default=0)    # 0=在院, 1=出院
    is_pinned = Column(Integer, default=0) # 0=普通, 1=置顶

    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    assessments = relationship("Assessment", back_populates="patient", cascade="all, delete-orphan")

# =============================================================================
# 3. 营养评估宽表 (1:1 还原描述规范并补齐控制器缺失字段)
# =============================================================================
class Assessment(Base):
    __tablename__ = 'assessments'
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.id'), nullable=False)
    doctor_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    assessment_date = Column(DateTime, default=func.now())

    # --- Section A: 人体测量与体重 (GLIM/CPG-SGA) ---
    height_cm = Column(Float, nullable=True)
    HEIGHT_CM_DESC = "身高(cm)"
    HEIGHT_CM_REQ = "实测值"

    weight_current_kg = Column(Float, nullable=True)
    WEIGHT_CURRENT_KG_DESC = "当前体重(kg)"
    WEIGHT_CURRENT_KG_REQ = "实测值"

    weight_1m_ago_kg = Column(Float, nullable=True)
    WEIGHT_1M_AGO_KG_DESC = "1个月前体重(kg)"
    WEIGHT_1M_AGO_KG_REQ = "回忆值"

    weight_3m_ago_kg = Column(Float, nullable=True)
    WEIGHT_3M_AGO_KG_DESC = "3个月前体重(kg)"
    WEIGHT_3M_AGO_KG_REQ = "回忆值"

    weight_6m_ago_kg = Column(Float, nullable=True)
    WEIGHT_6M_AGO_KG_DESC = "6个月前体重(kg)"
    WEIGHT_6M_AGO_KG_REQ = "回忆值"

    is_weight_loss_unintentional = Column(Integer, nullable=True)
    IS_WEIGHT_LOSS_UNINTENTIONAL_DESC = "是否非自主性体重下降"
    IS_WEIGHT_LOSS_UNINTENTIONAL_REQ = "0=否, 1=是"

    weight_change_2w_trend = Column(Integer, nullable=True)
    WEIGHT_CHANGE_2W_TREND_DESC = "近2周体重变化趋势"
    WEIGHT_CHANGE_2W_TREND_REQ = "0=稳定/增加, 1=下降"

    # --- Section B: 饮食摄入 (补全 intake_change_type) ---
    intake_change_type = Column(Integer, nullable=True)
    INTAKE_CHANGE_TYPE_DESC = "近期进食改变"
    INTAKE_CHANGE_TYPE_REQ = "0=不变, 1=改变/减少"

    intake_reduction_pct = Column(Integer, nullable=True)
    INTAKE_REDUCTION_PCT_DESC = "进食减少程度"
    INTAKE_REDUCTION_PCT_REQ = "0, 25, 50, 75, 100"

    diet_consistency_type = Column(Integer, nullable=True)
    DIET_CONSISTENCY_TYPE_DESC = "当前饮食种类"
    DIET_CONSISTENCY_TYPE_REQ = "0=正常, 1=软食, 2=流质, 3=禁食/极少"

    reduction_duration_days = Column(Integer, nullable=True)
    REDUCTION_DURATION_DAYS_DESC = "进食改变持续天数"
    REDUCTION_DURATION_DAYS_REQ = "整数天"

    # --- Section C: 消化道症状 (CPG-SGA Box 3) ---
    sym_no_appetite = Column(Integer, nullable=True)
    SYM_NO_APPETITE_DESC = "厌食/没胃口"
    SYM_NO_APPETITE_REQ = "0=无, 1=有"

    sym_nausea = Column(Integer, nullable=True)
    SYM_NAUSEA_DESC = "恶心"
    SYM_NAUSEA_REQ = "0=无, 1=有"

    sym_vomiting = Column(Integer, nullable=True)
    SYM_VOMITING_DESC = "呕吐"
    SYM_VOMITING_REQ = "0=无, 1=有"

    sym_diarrhea = Column(Integer, nullable=True)
    SYM_DIARRHEA_DESC = "腹泻"
    SYM_DIARRHEA_REQ = "0=无, 1=有"

    sym_constipation = Column(Integer, nullable=True)
    SYM_CONSTIPATION_DESC = "便秘"
    SYM_CONSTIPATION_REQ = "0=无, 1=有"

    sym_dry_mouth = Column(Integer, nullable=True)
    SYM_DRY_MOUTH_DESC = "口干"
    SYM_DRY_MOUTH_REQ = "0=无, 1=有"

    sym_dysphagia = Column(Integer, nullable=True)
    SYM_DYSPHAGIA_DESC = "吞咽困难"
    SYM_DYSPHAGIA_REQ = "0=无, 1=有"

    sym_early_satiety = Column(Integer, nullable=True)
    SYM_EARLY_SATIETY_DESC = "早饱感"
    SYM_EARLY_SATIETY_REQ = "0=无, 1=有"

    sym_taste_abnormal = Column(Integer, nullable=True)
    SYM_TASTE_ABNORMAL_DESC = "味觉改变"
    SYM_TASTE_ABNORMAL_REQ = "0=无, 1=有"

    sym_smell_bothers = Column(Integer, nullable=True)
    SYM_SMELL_BOTHERS_DESC = "气味困扰"
    SYM_SMELL_BOTHERS_REQ = "0=无, 1=有"

    sym_mouth_pain = Column(Integer, nullable=True)
    SYM_MOUTH_PAIN_DESC = "口腔疼痛"
    SYM_MOUTH_PAIN_REQ = "0=无, 1=有"

    sym_pain_level = Column(Integer, nullable=True)
    SYM_PAIN_LEVEL_DESC = "疼痛等级"
    SYM_PAIN_LEVEL_REQ = "0=无, 1=轻度, 2=中重度"

    sym_pain_other = Column(Integer, nullable=True) # 备用字段
    SYM_PAIN_OTHER_DESC = "其他疼痛"
    SYM_PAIN_OTHER_REQ = "0=无, 1=有"

    symptom_duration_weeks = Column(Integer, nullable=True)
    SYMPTOM_DURATION_WEEKS_DESC = "上述症状持续时间"
    SYMPTOM_DURATION_WEEKS_REQ = "0=小于2周, 1=大于2周"

    # --- Section D: 活动与体格检查 ---
    activity_level = Column(Integer, nullable=True)
    ACTIVITY_LEVEL_DESC = "体能/活动表现"
    ACTIVITY_LEVEL_REQ = "0=正常, 1=轻微下降, 2=可步行但无法工作, 3=受限需卧床, 4=完全卧床"

    fat_loss_level = Column(Integer, nullable=True)
    FAT_LOSS_LEVEL_DESC = "皮下脂肪流失"
    FAT_LOSS_LEVEL_REQ = "0=无, 1=轻, 2=中, 3=重"

    muscle_wasting_level = Column(Integer, nullable=True)
    MUSCLE_WASTING_LEVEL_DESC = "肌肉消耗/萎缩"
    MUSCLE_WASTING_LEVEL_REQ = "0=无, 1=轻, 2=中, 3=重"

    edema_level = Column(Integer, nullable=True)
    EDEMA_LEVEL_DESC = "水肿等级"
    EDEMA_LEVEL_REQ = "0=无, 1=轻, 2=中, 3=重"

    ascites_level = Column(Integer, nullable=True)
    ASCITES_LEVEL_DESC = "腹水等级"
    ASCITES_LEVEL_REQ = "0=无, 1=轻, 2=中, 3=重"

    # --- Section E: 临床/实验室指标 ---
    lab_albumin_g_l = Column(Float, nullable=True)
    LAB_ALBUMIN_G_L_DESC = "血清白蛋白(g/L)"
    LAB_ALBUMIN_G_L_REQ = "实测值"

    has_chronic_inflammation = Column(Integer, nullable=True)
    HAS_CHRONIC_INFLAMMATION_DESC = "是否存在慢性炎症/相关疾病"
    HAS_CHRONIC_INFLAMMATION_REQ = "0=否, 1=是"

    nrs_disease_severity_score = Column(Integer, nullable=True)
    NRS_DISEASE_SEVERITY_SCORE_DESC = "NRS疾病严重程度评分"
    NRS_DISEASE_SEVERITY_SCORE_REQ = "0-3"

    stress_fever_level = Column(Integer, nullable=True)
    STRESS_FEVER_LEVEL_DESC = "代谢应激(发热)"
    STRESS_FEVER_LEVEL_REQ = "0=无, 1=低, 2=高"

    # --- Section F: 系统元数据 ---
    data_source = Column(String(20), default='Draft')
    status = Column(Integer, default=0) # 0=进行中, 1=已完成
    diagnosis_result_json = Column(Text, nullable=True)

    patient = relationship("Patient", back_populates="assessments")
    chat_logs = relationship("ChatLog", back_populates="assessment", cascade="all, delete-orphan")

# =============================================================================
# 4. 其他核心表 (聊天记录与指挥棒)
# =============================================================================
class ChatLog(Base):
    __tablename__ = 'chat_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    assessment_id = Column(Integer, ForeignKey('assessments.id'), nullable=False)
    session_id = Column(String(50), nullable=True)
    sender = Column(String(10)) # 'doctor', 'patient', 'ai'
    content = Column(Text)
    extracted_metadata = Column(Text, nullable=True) # 存JSON快照
    timestamp = Column(DateTime, default=func.now())

    assessment = relationship("Assessment", back_populates="chat_logs")

class SystemState(Base):
    __tablename__ = 'system_state'
    key = Column(String(50), primary_key=True)
    value = Column(String(50))
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())