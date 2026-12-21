"""
患者UI连接器 - 处理患者端界面交互
"""
import logging
from typing import Dict, Any, Optional
from PySide6.QtCore import QObject, Signal, Slot, Property

from ..utils.logger import get_logger
from ..core.assessment_flow import AssessmentFlow
from db.db_utils import get_db

logger = get_logger(__name__)


class PatientConnector(QObject):
    """患者UI连接器"""

    # 信号定义
    dataSaved = Signal(bool, str)  # (是否成功, 消息)
    statusChanged = Signal(str)  # 状态变化
    missingFieldsUpdated = Signal(list)  # 缺失字段更新

    def __init__(self, parent=None):
        super().__init__(parent)
        self.assessment_flow = AssessmentFlow()
        self.db = get_db()
        self.current_assessment_id = None

        # 缓存数据
        self._anthropometrics_data = {}
        self._symptoms_data = {}
        self._risks_function_data = {}

    @Slot(int)
    def setCurrentAssessment(self, assessment_id: int):
        """设置当前评估ID"""
        try:
            self.current_assessment_id = assessment_id
            self._load_assessment_data()
            logger.info(f"设置当前评估: {assessment_id}")
        except Exception as e:
            logger.error(f"设置当前评估失败: {e}")

    def _load_assessment_data(self):
        """加载评估数据"""
        if not self.current_assessment_id:
            return

        try:
            data = self.db.get_assessment_data(self.current_assessment_id)

            # 加载人体测量数据
            anthro = data.get('anthropometrics', {})
            self._anthropometrics_data = {
                'height_cm': anthro.get('height_cm', 0),
                'weight_current_kg': anthro.get('weight_current_kg', 0),
                'weight_change_2w_trend': anthro.get('weight_change_2w_trend', 'stable')
            }

            # 加载症状数据
            symptoms = data.get('symptoms', {})
            self._symptoms_data = {
                'has_nausea': symptoms.get('has_nausea', False),
                'has_vomiting': symptoms.get('has_vomiting', False),
                'has_diarrhea': symptoms.get('has_diarrhea', False),
                'has_constipation': symptoms.get('has_constipation', False),
                'has_mouth_dry': symptoms.get('has_mouth_dry', False),
                'has_dysphagia': symptoms.get('has_dysphagia', False),
                'has_early_satiety': symptoms.get('has_early_satiety', False),
                'has_anorexia': symptoms.get('has_anorexia', False),
                'has_pain': symptoms.get('has_pain', False)
            }

            # 加载功能数据
            risks = data.get('risks_function', {})
            self._risks_function_data = {
                'activity_level': risks.get('activity_level', 'normal'),
                'has_fever': risks.get('has_fever', False)
            }

        except Exception as e:
            logger.error(f"加载评估数据失败: {e}")

    # 人体测量数据相关方法
    @Slot(float)
    def setHeight(self, height_cm: float):
        """设置身高"""
        self._anthropometrics_data['height_cm'] = height_cm
        logger.debug(f"设置身高: {height_cm}cm")

    @Slot(float)
    def setWeight(self, weight_kg: float):
        """设置体重"""
        self._anthropometrics_data['weight_current_kg'] = weight_kg
        logger.debug(f"设置体重: {weight_kg}kg")

    @Slot(str)
    def setWeightTrend(self, trend: str):
        """设置体重趋势"""
        if trend in ['decrease', 'stable', 'increase']:
            self._anthropometrics_data['weight_change_2w_trend'] = trend
            logger.debug(f"设置体重趋势: {trend}")

    @Property(float)
    def height(self):
        """获取身高"""
        return self._anthropometrics_data.get('height_cm', 0)

    @Property(float)
    def weight(self):
        """获取体重"""
        return self._anthropometrics_data.get('weight_current_kg', 0)

    @Property(str)
    def weightTrend(self):
        """获取体重趋势"""
        return self._anthropometrics_data.get('weight_change_2w_trend', 'stable')

    # 症状数据相关方法
    @Slot(str, bool)
    def setSymptom(self, symptom_name: str, has_symptom: bool):
        """设置症状"""
        if symptom_name in self._symptoms_data:
            self._symptoms_data[symptom_name] = has_symptom
            logger.debug(f"设置症状 {symptom_name}: {has_symptom}")

    @Slot(bool)
    def setNausea(self, has_nausea: bool):
        """设置恶心症状"""
        self.setSymptom('has_nausea', has_nausea)

    @Slot(bool)
    def setVomiting(self, has_vomiting: bool):
        """设置呕吐症状"""
        self.setSymptom('has_vomiting', has_vomiting)

    @Slot(bool)
    def setDiarrhea(self, has_diarrhea: bool):
        """设置腹泻症状"""
        self.setSymptom('has_diarrhea', has_diarrhea)

    @Slot(bool)
    def setConstipation(self, has_constipation: bool):
        """设置便秘症状"""
        self.setSymptom('has_constipation', has_constipation)

    @Slot(bool)
    def setPain(self, has_pain: bool):
        """设置疼痛症状"""
        self.setSymptom('has_pain', has_pain)

    @Property(bool)
    def hasNausea(self):
        """获取是否恶心"""
        return self._symptoms_data.get('has_nausea', False)

    @Property(bool)
    def hasVomiting(self):
        """获取是否呕吐"""
        return self._symptoms_data.get('has_vomiting', False)

    @Property(bool)
    def hasDiarrhea(self):
        """获取是否腹泻"""
        return self._symptoms_data.get('has_diarrhea', False)

    @Property(bool)
    def hasConstipation(self):
        """获取是否便秘"""
        return self._symptoms_data.get('has_constipation', False)

    @Property(bool)
    def hasPain(self):
        """获取是否疼痛"""
        return self._symptoms_data.get('has_pain', False)

    # 功能状态相关方法
    @Slot(str)
    def setActivityLevel(self, level: str):
        """设置活动能力"""
        if level in ['normal', 'restricted', 'bed_chair_50pct', 'bedridden']:
            self._risks_function_data['activity_level'] = level
            logger.debug(f"设置活动能力: {level}")

    @Slot(bool)
    def setHasFever(self, has_fever: bool):
        """设置是否有发热"""
        self._risks_function_data['has_fever'] = has_fever
        logger.debug(f"设置发热: {has_fever}")

    @Property(str)
    def activityLevel(self):
        """获取活动能力"""
        return self._risks_function_data.get('activity_level', 'normal')

    @Property(bool)
    def hasFever(self):
        """获取是否有发热"""
        return self._risks_function_data.get('has_fever', False)

    @Slot()
    def savePatientInput(self):
        """保存患者输入数据"""
        if not self.current_assessment_id:
            self.dataSaved.emit(False, "未选择评估")
            return

        try:
            # 准备数据
            anthro_data = {}
            if self._anthropometrics_data.get('height_cm'):
                anthro_data['height_cm'] = self._anthropometrics_data['height_cm']
            if self._anthropometrics_data.get('weight_current_kg'):
                anthro_data['weight_current_kg'] = self._anthropometrics_data['weight_current_kg']
            if 'weight_change_2w_trend' in self._anthropometrics_data:
                anthro_data['weight_change_2w_trend'] = self._anthropometrics_data['weight_change_2w_trend']

            # 保存到数据库
            success = self.assessment_flow.update_patient_input(
                assessment_id=self.current_assessment_id,
                anthropometrics=anthro_data,
                symptoms=self._symptoms_data,
                risks_function=self._risks_function_data
            )

            if success:
                # 检查缺失字段
                missing = self.assessment_flow.get_missing_fields(self.current_assessment_id)
                self.missingFieldsUpdated.emit(missing['patient_input'])

                # 更新状态
                status = self.assessment_flow.get_assessment_status(self.current_assessment_id)
                self.statusChanged.emit(status)

                message = "患者输入保存成功"
                self.dataSaved.emit(True, message)
                logger.info(f"患者输入保存成功: assessment_id={self.current_assessment_id}")
            else:
                message = "患者输入保存失败"
                self.dataSaved.emit(False, message)
                logger.error(f"患者输入保存失败: assessment_id={self.current_assessment_id}")

        except Exception as e:
            message = f"保存患者输入时发生错误: {str(e)}"
            self.dataSaved.emit(False, message)
            logger.error(f"保存患者输入异常: {e}")

    @Slot(result=bool)
    def validateInput(self) -> bool:
        """验证患者输入"""
        try:
            # 检查必要字段
            if not self._anthropometrics_data.get('height_cm'):
                return False
            if not self._anthropometrics_data.get('weight_current_kg'):
                return False
            if not self._risks_function_data.get('activity_level'):
                return False

            # 检查身高体重范围
            height = self._anthropometrics_data['height_cm']
            weight = self._anthropometrics_data['weight_current_kg']

            if height <= 0 or height > 300:
                return False
            if weight <= 0 or weight > 300:
                return False

            return True

        except Exception as e:
            logger.error(f"验证输入失败: {e}")
            return False

    @Slot(result=list)
    def getMissingFields(self) -> list:
        """获取缺失字段"""
        if not self.current_assessment_id:
            return []

        try:
            missing = self.assessment_flow.get_missing_fields(self.current_assessment_id)
            return missing['patient_input']
        except Exception as e:
            logger.error(f"获取缺失字段失败: {e}")
            return []

    @Slot(result=dict)
    def getCurrentData(self) -> dict:
        """获取当前数据"""
        return {
            'anthropometrics': self._anthropometrics_data,
            'symptoms': self._symptoms_data,
            'risks_function': self._risks_function_data
        }

    @Slot(result=str)
    def getAssessmentStatus(self) -> str:
        """获取评估状态"""
        if not self.current_assessment_id:
            return "未知"

        try:
            status = self.assessment_flow.get_assessment_status(self.current_assessment_id)
            return status or "未知"
        except Exception as e:
            logger.error(f"获取评估状态失败: {e}")
            return "未知"