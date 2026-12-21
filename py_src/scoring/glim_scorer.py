"""
GLIM评分计算器 - 营养不良评定标准
参考：GLIM.docx
"""
import logging
from typing import Dict, Any, Optional, List
from enum import Enum

from ..utils.logger import get_logger
from ..utils.common import calculate_bmi, calculate_weight_loss_percentage

logger = get_logger(__name__)


class GLIMSeverity(Enum):
    """GLIM严重程度"""
    NORMAL = "normal"  # 无营养不良
    MODERATE = "moderate"  # 中度营养不良
    SEVERE = "severe"  # 重度营养不良


class GLIMScorer:
    """GLIM营养不良评定标准评分器"""

    def __init__(self):
        self.logger = get_logger(__name__)

    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算GLIM评分

        Args:
            data: 患者数据字典

        Returns:
            GLIM评分结果
        """
        try:
            self.logger.info("开始计算GLIM评分")

            # 初始化结果
            result = {
                'phenotype_criteria': [],
                'etiology_criteria': [],
                'phenotype_met': False,
                'etiology_met': False,
                'diagnosis': 'normal',
                'severity': 'none',
                'details': {},
                'score': 0,
                'conclusion': '无营养不良'
            }

            # 1. 检查表型标准
            phenotype_results = self._check_phenotype_criteria(data)
            result['phenotype_criteria'] = phenotype_results['criteria']
            result['phenotype_met'] = phenotype_results['met']
            result['details']['phenotype'] = phenotype_results

            # 2. 检查病因标准
            etiology_results = self._check_etiology_criteria(data)
            result['etiology_criteria'] = etiology_results['criteria']
            result['etiology_met'] = etiology_results['met']
            result['details']['etiology'] = etiology_results

            # 3. 确定诊断
            if result['phenotype_met'] and result['etiology_met']:
                result['diagnosis'] = 'malnutrition'

                # 确定严重程度
                severity = self._determine_severity(data, phenotype_results)
                result['severity'] = severity

                # 更新结论
                if severity == GLIMSeverity.MODERATE.value:
                    result['conclusion'] = '中度营养不良'
                    result['score'] = 1
                elif severity == GLIMSeverity.SEVERE.value:
                    result['conclusion'] = '重度营养不良'
                    result['score'] = 2
            else:
                result['diagnosis'] = 'normal'
                result['conclusion'] = '无营养不良'
                result['score'] = 0

            self.logger.info(f"GLIM评分完成: 诊断={result['diagnosis']}, 严重程度={result['severity']}")
            return result

        except Exception as e:
            self.logger.error(f"计算GLIM评分失败: {e}", exc_info=True)
            return self._create_error_result()

    def _check_phenotype_criteria(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        检查表型标准

        Returns:
            表型标准检查结果
        """
        criteria = []
        met = False

        # 1. 非自主性体重丢失
        weight_loss_result = self._check_weight_loss(data)
        criteria.append(weight_loss_result)
        if weight_loss_result['met']:
            met = True

        # 2. 低BMI
        bmi_result = self._check_low_bmi(data)
        criteria.append(bmi_result)
        if bmi_result['met']:
            met = True

        # 3. 肌肉减少
        muscle_result = self._check_muscle_loss(data)
        criteria.append(muscle_result)
        if muscle_result['met']:
            met = True

        return {
            'criteria': criteria,
            'met': met,
            'total_met': sum(1 for c in criteria if c['met'])
        }

    def _check_weight_loss(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """检查体重丢失标准"""
        result = {
            'criterion': '非自主性体重丢失',
            'met': False,
            'details': {}
        }

        try:
            # 获取体重数据
            current_weight = data.get('weight_current_kg')
            weight_6_months_ago = data.get('weight_6_months_ago_kg')

            if current_weight and weight_6_months_ago and weight_6_months_ago > 0:
                # 计算6个月体重丢失百分比
                loss_percent_6m = calculate_weight_loss_percentage(
                    weight_6_months_ago, current_weight
                )

                result['details']['loss_percent_6m'] = loss_percent_6m
                result['details']['current_weight'] = current_weight
                result['details']['weight_6_months_ago'] = weight_6_months_ago

                # GLIM标准：6个月内体重丢失 >5%
                if loss_percent_6m > 5:
                    result['met'] = True
                    result['details']['threshold'] = '>5% (6个月内)'
                else:
                    # 如果有更长期的体重数据，可以检查6个月以上>10%
                    # 这里简化处理，如果有1年数据可以扩展
                    pass

        except Exception as e:
            self.logger.error(f"检查体重丢失标准失败: {e}")

        return result

    def _check_low_bmi(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """检查低BMI标准"""
        result = {
            'criterion': '低BMI',
            'met': False,
            'details': {}
        }

        try:
            height_cm = data.get('height_cm')
            weight_kg = data.get('weight_current_kg')
            age = data.get('age_at_assessment', 0)

            if height_cm and height_cm > 0 and weight_kg:
                # 计算BMI
                bmi = calculate_bmi(height_cm, weight_kg)

                result['details']['bmi'] = bmi
                result['details']['age'] = age

                # GLIM标准（亚洲标准）：
                # <70岁: BMI <18.5
                # ≥70岁: BMI <20
                if age < 70:
                    threshold = 18.5
                else:
                    threshold = 20

                result['details']['threshold'] = threshold

                if bmi < threshold:
                    result['met'] = True

        except Exception as e:
            self.logger.error(f"检查低BMI标准失败: {e}")

        return result

    def _check_muscle_loss(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """检查肌肉量减少标准"""
        result = {
            'criterion': '肌肉量减少',
            'met': False,
            'details': {}
        }

        try:
            # 检查肌肉消耗情况（来自医生查体）
            muscle_wasting_present = data.get('is_muscle_wasting_present')
            muscle_wasting_severity = data.get('muscle_wasting_severity')

            if muscle_wasting_present is not None:
                result['details']['muscle_wasting_present'] = muscle_wasting_present
                result['details']['muscle_wasting_severity'] = muscle_wasting_severity

                # GLIM标准：明确有肌肉量减少
                if muscle_wasting_present:
                    result['met'] = True
                    result['details']['assessment_method'] = '体格检查'

            # 如果没有查体数据，检查是否有握力数据
            if not result['met']:
                handgrip = data.get('handgrip_strength')
                if handgrip is not None:
                    result['details']['handgrip'] = handgrip

                    # 根据年龄和性别判断（简化逻辑）
                    age = data.get('age_at_assessment', 0)
                    gender = data.get('gender')

                    if gender == 'M':
                        threshold = 27 if age < 70 else 20
                    else:
                        threshold = 16 if age < 70 else 13

                    result['details']['handgrip_threshold'] = threshold

                    if handgrip < threshold:
                        result['met'] = True
                        result['details']['assessment_method'] = '握力测试'

        except Exception as e:
            self.logger.error(f"检查肌肉量减少标准失败: {e}")

        return result

    def _check_etiology_criteria(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        检查病因标准

        Returns:
            病因标准检查结果
        """
        criteria = []
        met = False

        # 1. 食物摄入或消化吸收障碍
        intake_result = self._check_food_intake(data)
        criteria.append(intake_result)
        if intake_result['met']:
            met = True

        # 2. 疾病负担或炎症
        disease_result = self._check_disease_burden(data)
        criteria.append(disease_result)
        if disease_result['met']:
            met = True

        return {
            'criteria': criteria,
            'met': met,
            'total_met': sum(1 for c in criteria if c['met'])
        }

    def _check_food_intake(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """检查食物摄入或消化吸收障碍"""
        result = {
            'criterion': '食物摄入或消化吸收障碍',
            'met': False,
            'details': {}
        }

        try:
            # 检查摄入量减少
            intake_reduction_ratio = data.get('intake_reduction_ratio')
            reduction_duration_weeks = data.get('reduction_duration_weeks')
            diet_consistency = data.get('diet_consistency')

            # 条件1: 摄入量≤50%的能量需求超过1周
            if (intake_reduction_ratio in ['50-75%', '75-100%'] and
                    reduction_duration_weeks and reduction_duration_weeks >= 1):
                result['met'] = True
                result['details']['reason'] = '摄入量≤50%超过1周'
                return result

            # 条件2: 任何摄入量减少超过2周
            if (intake_reduction_ratio != 'none' and
                    reduction_duration_weeks and reduction_duration_weeks >= 2):
                result['met'] = True
                result['details']['reason'] = '摄入量减少超过2周'
                return result

            # 条件3: 存在影响消化吸收的慢性胃肠状况
            # 这里需要医生勾选的字段，暂时简化处理
            has_gi_condition = data.get('has_gi_chronic_condition', False)
            if has_gi_condition:
                result['met'] = True
                result['details']['reason'] = '存在慢性胃肠状况'
                return result

        except Exception as e:
            self.logger.error(f"检查食物摄入标准失败: {e}")

        return result

    def _check_disease_burden(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """检查疾病负担或炎症"""
        result = {
            'criterion': '疾病负担或炎症',
            'met': False,
            'details': {}
        }

        try:
            # 检查急性疾病/创伤
            # 这里需要医生勾选的字段，暂时简化处理
            has_acute_disease = data.get('has_acute_disease_trauma', False)
            if has_acute_disease:
                result['met'] = True
                result['details']['reason'] = '存在急性疾病/创伤'
                return result

            # 检查慢性疾病
            has_chronic_disease = data.get('has_chronic_inflammation', False)
            if has_chronic_disease:
                result['met'] = True
                result['details']['reason'] = '存在慢性炎症性疾病'
                return result

            # 从NRS2002疾病中检查慢性疾病
            nrs_diseases = data.get('nrs_diseases', {})
            chronic_diseases = ['copd', 'diabetes', 'tumor']

            for category in ['score_1', 'score_2', 'score_3']:
                if category in nrs_diseases:
                    for disease in nrs_diseases[category]:
                        if disease in chronic_diseases:
                            result['met'] = True
                            result['details']['reason'] = f'存在慢性疾病: {disease}'
                            return result

        except Exception as e:
            self.logger.error(f"检查疾病负担标准失败: {e}")

        return result

    def _determine_severity(self, data: Dict[str, Any],
                            phenotype_results: Dict[str, Any]) -> str:
        """
        确定营养不良严重程度

        Args:
            data: 患者数据
            phenotype_results: 表型标准检查结果

        Returns:
            严重程度: 'moderate' 或 'severe'
        """
        try:
            age = data.get('age_at_assessment', 0)
            height_cm = data.get('height_cm')
            weight_kg = data.get('weight_current_kg')
            weight_6m_ago = data.get('weight_6_months_ago_kg')
            muscle_wasting_severity = data.get('muscle_wasting_severity')

            # 检查每个表型标准的严重程度
            severity_found = False

            # 1. 检查体重丢失的严重程度
            if weight_kg and weight_6m_ago and weight_6m_ago > 0:
                loss_percent = calculate_weight_loss_percentage(
                    weight_6m_ago, weight_kg
                )

                # 根据GLIM标准判断严重程度
                if loss_percent > 10:  # 近6个月内下降>10%
                    return GLIMSeverity.SEVERE.value
                elif 5 <= loss_percent <= 10:  # 近6个月内下降5-10%
                    severity_found = True

            # 2. 检查低BMI的严重程度
            if height_cm and height_cm > 0 and weight_kg:
                bmi = calculate_bmi(height_cm, weight_kg)

                if age < 70:
                    if bmi < 18.5:
                        return GLIMSeverity.SEVERE.value
                    elif bmi < 20:
                        severity_found = True
                else:  # age >= 70
                    if bmi < 20:
                        return GLIMSeverity.SEVERE.value
                    elif bmi < 22:
                        severity_found = True

            # 3. 检查肌肉减少的严重程度
            if muscle_wasting_severity:
                if muscle_wasting_severity == 'severe':
                    return GLIMSeverity.SEVERE.value
                elif muscle_wasting_severity in ['mild', 'moderate']:
                    severity_found = True

            # 如果找到重度标准，返回severe，否则返回moderate
            if severity_found:
                return GLIMSeverity.MODERATE.value
            else:
                # 默认返回中度（理论上不会到达这里）
                return GLIMSeverity.MODERATE.value

        except Exception as e:
            self.logger.error(f"确定营养不良严重程度失败: {e}")
            return GLIMSeverity.MODERATE.value

    def _create_error_result(self) -> Dict[str, Any]:
        """创建错误结果"""
        return {
            'phenotype_criteria': [],
            'etiology_criteria': [],
            'phenotype_met': False,
            'etiology_met': False,
            'diagnosis': 'error',
            'severity': 'none',
            'details': {'error': '计算失败'},
            'score': -1,
            'conclusion': '计算错误'
        }

    def get_detailed_report(self, result: Dict[str, Any]) -> str:
        """获取详细报告"""
        report = []
        report.append("GLIM营养不良评定标准评估报告")
        report.append("=" * 50)

        # 诊断结论
        report.append(f"诊断结论: {result['conclusion']}")
        report.append(f"严重程度: {result['severity']}")
        report.append("")

        # 表型标准
        report.append("表型标准评估:")
        for criterion in result.get('phenotype_criteria', []):
            status = "符合" if criterion['met'] else "不符合"
            report.append(f"  - {criterion['criterion']}: {status}")
            for key, value in criterion.get('details', {}).items():
                report.append(f"    {key}: {value}")

        report.append("")

        # 病因标准
        report.append("病因标准评估:")
        for criterion in result.get('etiology_criteria', []):
            status = "符合" if criterion['met'] else "不符合"
            report.append(f"  - {criterion['criterion']}: {status}")
            for key, value in criterion.get('details', {}).items():
                report.append(f"    {key}: {value}")

        report.append("")
        report.append(f"总体评估: {result['conclusion']}")

        return "\n".join(report)