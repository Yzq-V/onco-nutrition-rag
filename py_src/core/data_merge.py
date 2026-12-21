"""
多源数据合并 - 整合患者UI、LLM和医生数据
"""
import logging
from typing import Dict, List, Any, Optional

from ..utils.logger import get_logger
from db.db_utils import get_db

logger = get_logger(__name__)


class DataMerger:
    """数据合并器"""

    def __init__(self):
        self.db = get_db()

    def merge_assessment_data(self, assessment_id: int) -> Dict[str, Any]:
        """
        合并评估的所有数据源

        Args:
            assessment_id: 评估ID

        Returns:
            合并后的完整数据字典
        """
        try:
            # 获取所有数据
            data = self.db.get_assessment_data(assessment_id)
            if not data:
                return {}

            merged_data = {}

            # 合并基本信息
            merged_data.update(data.get('assessment', {}))

            # 合并人体测量数据（优先级：医生 > AI > 患者）
            anthro = self._merge_anthropometrics(
                data.get('anthropometrics', {})
            )
            if anthro:
                merged_data.update(anthro)

            # 合并饮食数据（优先级：AI > 默认值）
            dietary = self._merge_dietary(
                data.get('dietary', {})
            )
            if dietary:
                merged_data.update(dietary)

            # 合并症状数据（优先级：AI细节 > 患者勾选 > 默认值）
            symptoms = self._merge_symptoms(
                data.get('symptoms', {})
            )
            if symptoms:
                merged_data.update(symptoms)

            # 合并功能与风险数据（优先级：医生 > 患者 > 默认值）
            risks = self._merge_risks_function(
                data.get('risks_function', {})
            )
            if risks:
                merged_data.update(risks)

            # 合并结果数据
            results = data.get('results', {})
            if results:
                merged_data.update(results)

            # 计算衍生字段
            self._calculate_derived_fields(merged_data)

            logger.debug(f"数据合并完成: assessment_id={assessment_id}")
            return merged_data

        except Exception as e:
            logger.error(f"合并评估数据失败: {e}")
            return {}

    def _merge_anthropometrics(self, anthro_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        合并人体测量数据

        优先级规则：
        1. 医生查体数据（水肿、肌肉消耗等）最高优先级
        2. AI提取的历史体重数据
        3. 患者输入的当前身高体重
        """
        merged = {}

        # 患者输入的当前数据（基础）
        if anthro_data.get('height_cm'):
            merged['height_cm'] = anthro_data['height_cm']
        if anthro_data.get('weight_current_kg'):
            merged['weight_current_kg'] = anthro_data['weight_current_kg']

        # AI提取的历史数据
        if anthro_data.get('weight_1_month_ago_kg'):
            merged['weight_1_month_ago_kg'] = anthro_data['weight_1_month_ago_kg']
        if anthro_data.get('weight_3_months_ago_kg'):
            merged['weight_3_months_ago_kg'] = anthro_data['weight_3_months_ago_kg']
        if anthro_data.get('weight_6_months_ago_kg'):
            merged['weight_6_months_ago_kg'] = anthro_data['weight_6_months_ago_kg']
        if anthro_data.get('weight_change_2w_trend'):
            merged['weight_change_2w_trend'] = anthro_data['weight_change_2w_trend']

        # 医生查体数据（最高优先级）
        if anthro_data.get('is_edema_present') is not None:
            merged['is_edema_present'] = anthro_data['is_edema_present']
        if anthro_data.get('edema_severity'):
            merged['edema_severity'] = anthro_data['edema_severity']
        if anthro_data.get('is_muscle_wasting_present') is not None:
            merged['is_muscle_wasting_present'] = anthro_data['is_muscle_wasting_present']
        if anthro_data.get('muscle_wasting_severity'):
            merged['muscle_wasting_severity'] = anthro_data['muscle_wasting_severity']
        if anthro_data.get('is_subcutaneous_fat_loss') is not None:
            merged['is_subcutaneous_fat_loss'] = anthro_data['is_subcutaneous_fat_loss']
        if anthro_data.get('albumin_g_L'):
            merged['albumin_g_L'] = anthro_data['albumin_g_L']

        return merged

    def _merge_dietary(self, dietary_data: Dict[str, Any]) -> Dict[str, Any]:
        """合并饮食数据"""
        merged = {}

        # AI提取的数据
        if dietary_data.get('intake_reduction_ratio'):
            merged['intake_reduction_ratio'] = dietary_data['intake_reduction_ratio']
        if dietary_data.get('reduction_duration_weeks'):
            merged['reduction_duration_weeks'] = dietary_data['reduction_duration_weeks']
        if dietary_data.get('diet_consistency'):
            merged['diet_consistency'] = dietary_data['diet_consistency']

        # 系统判断字段
        if dietary_data.get('is_intake_severe_deficit') is not None:
            merged['is_intake_severe_deficit'] = dietary_data['is_intake_severe_deficit']

        return merged

    def _merge_symptoms(self, symptoms_data: Dict[str, Any]) -> Dict[str, Any]:
        """合并症状数据"""
        merged = {}

        # 患者勾选的症状
        symptom_fields = [
            'has_nausea', 'has_vomiting', 'has_diarrhea',
            'has_constipation', 'has_mouth_dry', 'has_dysphagia',
            'has_early_satiety', 'has_anorexia', 'has_pain'
        ]

        for field in symptom_fields:
            if field in symptoms_data:
                merged[field] = symptoms_data[field]

        # AI提取的症状细节
        if symptoms_data.get('pain_location'):
            merged['pain_location'] = symptoms_data['pain_location']
        if symptoms_data.get('symptom_duration_weeks'):
            merged['symptom_duration_weeks'] = symptoms_data['symptom_duration_weeks']

        return merged

    def _merge_risks_function(self, risks_data: Dict[str, Any]) -> Dict[str, Any]:
        """合并功能与风险数据"""
        merged = {}

        # 患者输入的功能状态
        if risks_data.get('activity_level'):
            merged['activity_level'] = risks_data['activity_level']
        if risks_data.get('has_fever') is not None:
            merged['has_fever'] = risks_data['has_fever']

        # 医生输入的疾病评分
        if risks_data.get('nrs_score_1_diseases'):
            merged['nrs_score_1_diseases'] = risks_data['nrs_score_1_diseases']
        if risks_data.get('nrs_score_2_diseases'):
            merged['nrs_score_2_diseases'] = risks_data['nrs_score_2_diseases']
        if risks_data.get('nrs_score_3_diseases'):
            merged['nrs_score_3_diseases'] = risks_data['nrs_score_3_diseases']
        if risks_data.get('stamp_high_risk_diseases'):
            merged['stamp_high_risk_diseases'] = risks_data['stamp_high_risk_diseases']
        if risks_data.get('nrs_disease_severity_score') is not None:
            merged['nrs_disease_severity_score'] = risks_data['nrs_disease_severity_score']

        return merged

    def _calculate_derived_fields(self, data: Dict[str, Any]):
        """计算衍生字段"""
        try:
            # 计算BMI
            if 'height_cm' in data and 'weight_current_kg' in data:
                data['bmi'] = self.db.calculate_bmi(
                    data['height_cm'],
                    data['weight_current_kg']
                )

            # 计算体重丢失百分比
            if ('weight_current_kg' in data and
                'weight_1_month_ago_kg' in data and
                data['weight_1_month_ago_kg'] > 0):
                data['loss_percent_1m'] = self.db.calculate_weight_loss_percentage(
                    data['weight_1_month_ago_kg'],
                    data['weight_current_kg']
                )

            if ('weight_current_kg' in data and
                'weight_6_months_ago_kg' in data and
                data['weight_6_months_ago_kg'] > 0):
                data['loss_percent_6m'] = self.db.calculate_weight_loss_percentage(
                    data['weight_6_months_ago_kg'],
                    data['weight_current_kg']
                )

            # 判断是否为儿童（<18岁）
            if 'age_at_assessment' in data:
                data['is_child'] = data['age_at_assessment'] < 18
                data['is_elderly_pg_sga'] = data['age_at_assessment'] >= 65
                data['is_elderly_nrs'] = data['age_at_assessment'] >= 70

            # 判断是否满足GLIM表型标准
            if 'loss_percent_6m' in data:
                data['glim_phenotype_weight_loss'] = data['loss_percent_6m'] > 5

            # 判断是否满足GLIM病因标准
            if 'intake_reduction_ratio' in data:
                data['glim_etiology_intake'] = data['intake_reduction_ratio'] in ['50-75%', '75-100%']

            # 判断是否有影响进食的症状
            if any(data.get(field, False) for field in [
                'has_nausea', 'has_vomiting', 'has_dysphagia',
                'has_anorexia', 'has_early_satiety'
            ]):
                data['has_symptoms_affecting_intake'] = True

        except Exception as e:
            logger.error(f"计算衍生字段失败: {e}")

    def validate_data_completeness(self, assessment_id: int) -> Dict[str, bool]:
        """
        验证数据完整性

        Args:
            assessment_id: 评估ID

        Returns:
            各阶段数据完整性状态
        """
        completeness = {
            'patient_input': False,
            'ai_interview': False,
            'doctor_input': False,
            'overall': False
        }

        try:
            # 获取缺失字段
            missing_fields = self.get_missing_fields(assessment_id)

            # 检查各阶段完整性
            completeness['patient_input'] = len(missing_fields['patient_input']) == 0
            completeness['ai_interview'] = len(missing_fields['ai_interview']) == 0
            completeness['doctor_input'] = len(missing_fields['doctor_input']) == 0

            # 总体完整性
            completeness['overall'] = (
                completeness['patient_input'] and
                completeness['ai_interview'] and
                completeness['doctor_input']
            )

            return completeness

        except Exception as e:
            logger.error(f"验证数据完整性失败: {e}")
            return completeness

    def get_missing_fields(self, assessment_id: int) -> Dict[str, List[str]]:
        """
        获取缺失字段

        Args:
            assessment_id: 评估ID

        Returns:
            缺失字段列表
        """
        missing_fields = {
            'patient_input': [],
            'ai_interview': [],
            'doctor_input': []
        }

        try:
            # 获取合并后的数据
            data = self.merge_assessment_data(assessment_id)

            # 检查患者输入缺失
            if not data.get('height_cm'):
                missing_fields['patient_input'].append('身高')
            if not data.get('weight_current_kg'):
                missing_fields['patient_input'].append('当前体重')
            if not data.get('activity_level'):
                missing_fields['patient_input'].append('活动能力')

            # 检查AI对话缺失
            if not data.get('weight_6_months_ago_kg'):
                missing_fields['ai_interview'].append('6个月前体重')
            if not data.get('intake_reduction_ratio'):
                missing_fields['ai_interview'].append('进食减少比例')
            if data.get('has_pain') and not data.get('pain_location'):
                missing_fields['ai_interview'].append('疼痛部位')

            # 检查医生输入缺失
            if data.get('is_edema_present') is None:
                missing_fields['doctor_input'].append('水肿检查')
            if data.get('is_muscle_wasting_present') is None:
                missing_fields['doctor_input'].append('肌肉消耗检查')
            if data.get('nrs_disease_severity_score') is None:
                missing_fields['doctor_input'].append('疾病严重程度评分')

            return missing_fields

        except Exception as e:
            logger.error(f"获取缺失字段失败: {e}")
            return missing_fields

    def get_data_summary(self, assessment_id: int) -> Dict[str, Any]:
        """
        获取数据摘要

        Args:
            assessment_id: 评估ID

        Returns:
            数据摘要
        """
        try:
            data = self.merge_assessment_data(assessment_id)

            summary = {
                'basic_info': {
                    '姓名': data.get('name'),
                    '性别': '男' if data.get('gender') == 'M' else '女',
                    '年龄': round(data.get('age_at_assessment', 0), 1),
                    '病区': data.get('ward_name'),
                    '床号': data.get('bed_number'),
                    '诊断': data.get('primary_diagnosis')
                },
                'anthropometrics': {
                    '身高': f"{data.get('height_cm')} cm" if data.get('height_cm') else '未填写',
                    '体重': f"{data.get('weight_current_kg')} kg" if data.get('weight_current_kg') else '未填写',
                    'BMI': data.get('bmi'),
                    '6个月前体重': f"{data.get('weight_6_months_ago_kg')} kg" if data.get('weight_6_months_ago_kg') else '未填写',
                    '体重丢失': f"{data.get('loss_percent_6m', 0)}%" if data.get('loss_percent_6m') else '未计算',
                    '水肿': '有' if data.get('is_edema_present') else '无' if data.get('is_edema_present') is not None else '未检查'
                },
                'dietary': {
                    '进食减少': data.get('intake_reduction_ratio', '未填写'),
                    '饮食性状': data.get('diet_consistency', '未填写')
                },
                'status': {
                    '数据完整性': self.validate_data_completeness(assessment_id)
                }
            }

            return summary

        except Exception as e:
            logger.error(f"获取数据摘要失败: {e}")
            return {}