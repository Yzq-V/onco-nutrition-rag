"""
评估流程控制 - 管理从创建到完成的完整流程
"""
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from enum import Enum

from ..utils.logger import get_logger
from ..utils.config_loader import get_config
from db.db_utils import get_db

logger = get_logger(__name__)


class AssessmentStatus(Enum):
    """评估状态枚举"""
    DRAFT = 'draft'  # 草稿
    PATIENT_INPUT_DONE = 'patient_input_done'  # 患者输入完成
    AI_INTERVIEW_DONE = 'ai_interview_done'  # AI对话完成
    COMPLETED = 'completed'  # 评估完成


class AssessmentFlow:
    """评估流程管理器"""

    def __init__(self):
        self.db = get_db()
        self.config = get_config()

    def create_assessment(self, visit_id: int, assessor_name: str = None) -> Optional[int]:
        """
        创建新的评估

        Args:
            visit_id: 就诊ID
            assessor_name: 评估人姓名

        Returns:
            评估ID，如果创建失败则返回None
        """
        try:
            assessment_id = self.db.create_assessment(visit_id, assessor_name)
            logger.info(f"创建评估成功: assessment_id={assessment_id}, visit_id={visit_id}")

            # 初始化相关数据表
            self._initialize_assessment_data(assessment_id)

            return assessment_id
        except Exception as e:
            logger.error(f"创建评估失败: {e}")
            return None

    def _initialize_assessment_data(self, assessment_id: int):
        """初始化评估相关数据表"""
        try:
            # 初始化人体测量数据
            anthro_data = {
                'assessment_id': assessment_id,
                'edema_severity': 'none',
                'muscle_wasting_severity': 'none'
            }
            self.db.insert('data_anthropometrics', anthro_data)

            # 初始化饮食数据
            dietary_data = {
                'assessment_id': assessment_id,
                'intake_reduction_ratio': 'none',
                'diet_consistency': 'normal'
            }
            self.db.insert('data_dietary', dietary_data)

            # 初始化症状数据
            symptoms_data = {
                'assessment_id': assessment_id
            }
            self.db.insert('data_symptoms', symptoms_data)

            # 初始化功能与风险数据
            risks_data = {
                'assessment_id': assessment_id,
                'activity_level': 'normal'
            }
            self.db.insert('data_risks_function', risks_data)

            logger.debug(f"评估数据初始化完成: assessment_id={assessment_id}")
        except Exception as e:
            logger.error(f"初始化评估数据失败: {e}")

    def update_patient_input(self, assessment_id: int,
                             anthropometrics: Dict[str, Any] = None,
                             symptoms: Dict[str, Any] = None,
                             risks_function: Dict[str, Any] = None) -> bool:
        """
        更新患者输入的数据

        Args:
            assessment_id: 评估ID
            anthropometrics: 人体测量数据
            symptoms: 症状数据
            risks_function: 功能与风险数据

        Returns:
            是否成功
        """
        try:
            # 更新人体测量数据
            if anthropometrics:
                anthropometrics['assessment_id'] = assessment_id
                # 如果提供了身高体重，计算BMI
                if 'height_cm' in anthropometrics and 'weight_current_kg' in anthropometrics:
                    bmi = self.db.calculate_bmi(
                        anthropometrics['height_cm'],
                        anthropometrics['weight_current_kg']
                    )
                    anthropometrics['bmi'] = bmi

                self.db.update(
                    'data_anthropometrics',
                    anthropometrics,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新症状数据
            if symptoms:
                symptoms['assessment_id'] = assessment_id
                self.db.update(
                    'data_symptoms',
                    symptoms,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新功能与风险数据
            if risks_function:
                risks_function['assessment_id'] = assessment_id
                self.db.update(
                    'data_risks_function',
                    risks_function,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新评估状态
            self.db.update_assessment_status(assessment_id,
                                             AssessmentStatus.PATIENT_INPUT_DONE.value)

            logger.info(f"患者输入更新完成: assessment_id={assessment_id}")
            return True

        except Exception as e:
            logger.error(f"更新患者输入失败: {e}")
            return False

    def update_ai_interview_data(self, assessment_id: int,
                                 anthropometrics: Dict[str, Any] = None,
                                 dietary: Dict[str, Any] = None,
                                 symptoms: Dict[str, Any] = None) -> bool:
        """
        更新AI对话提取的数据

        Args:
            assessment_id: 评估ID
            anthropometrics: 人体测量历史数据
            dietary: 饮食数据
            symptoms: 症状细节数据

        Returns:
            是否成功
        """
        try:
            # 更新人体测量历史数据
            if anthropometrics:
                # 计算体重丢失百分比
                if ('weight_current_kg' in anthropometrics and
                        'weight_6_months_ago_kg' in anthropometrics):
                    loss_percent = self.db.calculate_weight_loss_percentage(
                        anthropometrics['weight_6_months_ago_kg'],
                        anthropometrics['weight_current_kg']
                    )
                    anthropometrics['loss_percent_6m'] = loss_percent

                self.db.update(
                    'data_anthropometrics',
                    anthropometrics,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新饮食数据
            if dietary:
                # 判断是否严重摄入不足（用于SGA评分）
                if dietary.get('intake_reduction_ratio') in ['50-75%', '75-100%']:
                    dietary['is_intake_severe_deficit'] = True

                self.db.update(
                    'data_dietary',
                    dietary,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新症状细节数据
            if symptoms:
                self.db.update(
                    'data_symptoms',
                    symptoms,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新评估状态
            self.db.update_assessment_status(assessment_id,
                                             AssessmentStatus.AI_INTERVIEW_DONE.value)

            logger.info(f"AI对话数据更新完成: assessment_id={assessment_id}")
            return True

        except Exception as e:
            logger.error(f"更新AI对话数据失败: {e}")
            return False

    def update_doctor_input(self, assessment_id: int,
                            anthropometrics: Dict[str, Any] = None,
                            risks_function: Dict[str, Any] = None) -> bool:
        """
        更新医生输入的数据

        Args:
            assessment_id: 评估ID
            anthropometrics: 医生查体数据
            risks_function: 疾病评分数据

        Returns:
            是否成功
        """
        try:
            # 更新医生查体数据
            if anthropometrics:
                self.db.update(
                    'data_anthropometrics',
                    anthropometrics,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            # 更新疾病评分数据
            if risks_function:
                # 计算NRS疾病严重程度评分
                severity_score = self._calculate_nrs_severity_score(risks_function)
                risks_function['nrs_disease_severity_score'] = severity_score

                self.db.update(
                    'data_risks_function',
                    risks_function,
                    'assessment_id = ?',
                    (assessment_id,)
                )

            logger.info(f"医生输入更新完成: assessment_id={assessment_id}")
            return True

        except Exception as e:
            logger.error(f"更新医生输入失败: {e}")
            return False

    def _calculate_nrs_severity_score(self, risks_data: Dict[str, Any]) -> int:
        """
        计算NRS疾病严重程度评分

        Args:
            risks_data: 疾病风险数据

        Returns:
            疾病严重程度评分 (0-3)
        """
        # 如果有3分疾病，返回3分
        if risks_data.get('nrs_score_3_diseases'):
            return 3

        # 如果有2分疾病，返回2分
        if risks_data.get('nrs_score_2_diseases'):
            return 2

        # 如果有1分疾病，返回1分
        if risks_data.get('nrs_score_1_diseases'):
            return 1

        return 0

    def complete_assessment(self, assessment_id: int,
                            doctor_notes: str = None) -> bool:
        """
        完成评估

        Args:
            assessment_id: 评估ID
            doctor_notes: 医生备注

        Returns:
            是否成功
        """
        try:
            # 更新评估状态
            self.db.update_assessment_status(assessment_id,
                                             AssessmentStatus.COMPLETED.value)

            # 获取当前时间
            finalized_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            # 创建结果记录（评分将在后续计算）
            results_data = {
                'assessment_id': assessment_id,
                'doctor_notes': doctor_notes,
                'finalized_at': finalized_at
            }

            self.db.insert('results_summary', results_data)

            logger.info(f"评估完成: assessment_id={assessment_id}")
            return True

        except Exception as e:
            logger.error(f"完成评估失败: {e}")
            return False

    def get_assessment_status(self, assessment_id: int) -> Optional[str]:
        """
        获取评估状态

        Args:
            assessment_id: 评估ID

        Returns:
            评估状态字符串
        """
        try:
            result = self.db.fetch_one(
                "SELECT status FROM assessments WHERE assessment_id = ?",
                (assessment_id,)
            )
            return result['status'] if result else None
        except Exception as e:
            logger.error(f"获取评估状态失败: {e}")
            return None

    def get_missing_fields(self, assessment_id: int) -> Dict[str, List[str]]:
        """
        获取缺失的字段

        Args:
            assessment_id: 评估ID

        Returns:
            按类别分组的缺失字段列表
        """
        missing_fields = {
            'patient_input': [],
            'ai_interview': [],
            'doctor_input': []
        }

        try:
            # 获取评估数据
            data = self.db.get_assessment_data(assessment_id)

            # 检查患者输入缺失
            anthro = data.get('anthropometrics', {})
            if not anthro.get('height_cm'):
                missing_fields['patient_input'].append('身高')
            if not anthro.get('weight_current_kg'):
                missing_fields['patient_input'].append('当前体重')

            # 检查AI对话缺失
            if not anthro.get('weight_6_months_ago_kg'):
                missing_fields['ai_interview'].append('6个月前体重')

            dietary = data.get('dietary', {})
            if not dietary.get('intake_reduction_ratio'):
                missing_fields['ai_interview'].append('进食减少比例')

            # 检查医生输入缺失
            if not anthro.get('is_edema_present'):
                missing_fields['doctor_input'].append('水肿检查')
            if not anthro.get('is_muscle_wasting_present'):
                missing_fields['doctor_input'].append('肌肉消耗检查')

            risks = data.get('risks_function', {})
            if risks.get('nrs_disease_severity_score') is None:
                missing_fields['doctor_input'].append('疾病严重程度评分')

            return missing_fields

        except Exception as e:
            logger.error(f"获取缺失字段失败: {e}")
            return missing_fields

    def can_proceed_to_ai_interview(self, assessment_id: int) -> bool:
        """
        检查是否可以进入AI对话阶段

        Args:
            assessment_id: 评估ID

        Returns:
            是否可以进入AI对话
        """
        try:
            status = self.get_assessment_status(assessment_id)
            if status == AssessmentStatus.DRAFT.value:
                # 检查患者输入是否完整
                missing = self.get_missing_fields(assessment_id)
                return len(missing['patient_input']) == 0
            return status == AssessmentStatus.PATIENT_INPUT_DONE.value
        except Exception as e:
            logger.error(f"检查是否可以进入AI对话失败: {e}")
            return False

    def can_proceed_to_doctor_review(self, assessment_id: int) -> bool:
        """
        检查是否可以进入医生审核阶段

        Args:
            assessment_id: 评估ID

        Returns:
            是否可以进入医生审核
        """
        try:
            status = self.get_assessment_status(assessment_id)
            if status == AssessmentStatus.AI_INTERVIEW_DONE.value:
                # 检查AI对话数据是否完整
                missing = self.get_missing_fields(assessment_id)
                return len(missing['ai_interview']) == 0
            return status in [AssessmentStatus.AI_INTERVIEW_DONE.value,
                              AssessmentStatus.COMPLETED.value]
        except Exception as e:
            logger.error(f"检查是否可以进入医生审核失败: {e}")
            return False