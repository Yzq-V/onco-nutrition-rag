#会话管理工具

from sqlalchemy.orm import Session
from sqlalchemy import and_, desc
from models import Assessment, Patient
from logger_module import get_logger

log = get_logger("SessionManager")


class SessionManager:
    """
    会话管理器 (Session Manager)
    职责：
    1. 管理当前的上下文 (Current Context): Patient, Assessment.
    2. 提供统一的会话切换接口，供医生端和患者端共用。
    3. 维护会话状态 (Active/Archived).
    """

    def __init__(self, db_session: Session):
        self.db = db_session
        self._current_patient_id = None
        self._current_assessment_id = None
        self._current_visit_id = None

    @property
    def current_assessment_id(self):
        return self._current_assessment_id

    @property
    def current_patient_id(self):
        return self._current_patient_id

    def switch_patient(self, patient_id: int, visit_id: int = None, auto_create: bool = True):
        """
        [核心方法] 切换到指定患者
        :param patient_id: 患者ID
        :param visit_id: 就诊ID (可选，如果不传则自动查找最近一次或新建)
        :param auto_create: 如果没找到进行中的评估，是否自动创建
        :return: Assessment 对象 或 None
        """
        log.audit("SYS", f"会话切换请求: Patient {patient_id}")

        # 1. 验证患者是否存在
        patient = self.db.query(Patient).filter_by(id=patient_id).first()
        if not patient:
            log.error("SYS", f"切换失败: 患者ID {patient_id} 不存在")
            return None

        self._current_patient_id = patient_id

        # 2. 查找该患者【进行中】的评估单 (status=0)
        # 按照时间倒序，取最近的一个
        query = self.db.query(Assessment).filter(
            and_(Assessment.patient_id == patient_id, Assessment.status == 0)
        )

        # 如果指定了 visit_id (比如医生端指定了某次具体住院记录)
        # 暂时 models 里没有 visit_id 字段，我们假设 Assessment 本身就代表一次评估会话
        # 如果未来加了 visit 表，在这里加 filter(Assessment.visit_id == visit_id)

        assessment = query.order_by(desc(Assessment.assessment_date)).first()

        # 3. 如果没找到，且允许自动创建
        if not assessment and auto_create:
            log.audit("DB", "未找到活跃会话，正在创建新会话...")
            assessment = Assessment(
                patient_id=patient_id,
                status=0,  # 进行中
                data_source='AI_Collected'  # 默认为 AI 采集阶段
            )
            self.db.add(assessment)
            self.db.commit()
            log.audit("DB", f"新会话已建立 (ID: {assessment.id})")

        if assessment:
            self._current_assessment_id = assessment.id
            return assessment

        return None

    def get_current_assessment(self):
        """获取当前会话的数据库对象"""
        if not self._current_assessment_id:
            return None
        return self.db.query(Assessment).filter_by(id=self._current_assessment_id).first()

    def close_current_session(self):
        """结束/归档当前会话"""
        asm = self.get_current_assessment()
        if asm:
            asm.status = 1  # 设为已完成
            self.db.commit()
            log.audit("SYS", f"会话已归档 (ID: {asm.id})")
            self._current_assessment_id = None