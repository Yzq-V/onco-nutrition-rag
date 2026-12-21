"""
NRS2002评分计算器 - 营养风险筛查
参考：营养风险筛查NRS2002评估表.pdf
"""
import logging
from typing import Dict, Any, List, Optional

from ..utils.logger import get_logger
from ..utils.common import calculate_bmi, calculate_weight_loss_percentage

logger = get_logger(__name__)


class NRS2002Scorer:
    """营养风险筛查NRS2002评分器"""

    def __init__(self):
        self.logger = get_logger(__name__)

    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算NRS2002评分

        Args:
            data: 患者数据字典

        Returns:
            NRS2002评分结果
        """
        try:
            self.logger.info("开始计算NRS2002评分")

            # 初始化结果
            result = {
                'nutrition_score': 0,  # 营养受损评分
                'disease_score': 0,  # 疾病严重程度评分
                'age_score': 0,  # 年龄评分
                'total_score': 0,  # 总评分
                'risk_level': '无风险',  # 风险等级
                'conclusion': '无营养风险',
                'details': {}
            }

            # 1. 计算营养受损评分
            nutrition_result = self._calculate_nutrition_score(data)
            result['nutrition_score'] = nutrition_result['score']
            result['details']['nutrition'] = nutrition_result

            # 2. 计算疾病严重程度评分
            disease_result = self._calculate_disease_score(data)
            result['disease_score'] = disease_result['score']
            result['details']['disease'] = disease_result

            # 3. 计算年龄评分
            age_result = self._calculate_age_score(data)
            result['age_score'] = age_result['score']
            result['details']['age'] = age_result

            # 4. 计算总评分
            total_score = (
                    result['nutrition_score'] +
                    result['disease_score'] +
                    result['age_score']
            )
            result['total_score'] = total_score

            # 5. 确定风险等级
            risk_level = self._determine_risk_level(total_score)
            result['risk_level'] = risk_level

            # 6. 设置结论
            if total_score >= 3:
                result['conclusion'] = '存在营养风险，需制定营养支持计划'
            else:
                result['conclusion'] = '无营养风险，建议每2周复查'

            self.logger.info(f"NRS2002评分完成: 总分={total_score}, 风险等级={risk_level}")
            return result

        except Exception as e:
            self.logger.error(f"计算NRS2002评分失败: {e}", exc_info=True)
            return self._create_error_result()

    def _calculate_nutrition_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算营养受损评分"""
        result = {
            'score': 0,
            'components': [],
            'details': {}
        }

        try:
            components = []

            # 1. BMI评分
            bmi_score = self._calculate_bmi_score(data)
            components.append(bmi_score)

            # 2. 体重减轻评分
            weight_loss_score = self._calculate_weight_loss_score(data)
            components.append(weight_loss_score)

            # 3. 膳食摄入减少评分
            intake_score = self._calculate_intake_score(data)
            components.append(intake_score)

            result['components'] = components

            # 取最高分作为营养受损评分
            if components:
                max_score = max(comp['score'] for comp in components)
                result['score'] = max_score

            result['details'] = {
                'bmi_score': bmi_score['score'],
                'weight_loss_score': weight_loss_score['score'],
                'intake_score': intake_score['score']
            }

        except Exception as e:
            self.logger.error(f"计算营养受损评分失败: {e}")

        return result

    def _calculate_bmi_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算BMI评分"""
        result = {
            'component': 'BMI',
            'score': 0,
            'details': {}
        }

        try:
            height_cm = data.get('height_cm')
            weight_kg = data.get('weight_current_kg')
            albumin = data.get('albumin_g_L')
            has_edema = data.get('is_edema_present', False)

            # 如果有严重水肿无法测量BMI，用白蛋白替代
            if has_edema and albumin is not None:
                result['details']['method'] = '白蛋白替代(BMI无法测量)'
                result['details']['albumin'] = albumin

                if albumin < 30:
                    result['score'] = 3
                    result['details']['reason'] = '白蛋白<30g/L (3分)'
                else:
                    result['score'] = 0
                    result['details']['reason'] = '白蛋白≥30g/L'
            elif height_cm and height_cm > 0 and weight_kg:
                # 计算BMI
                bmi = calculate_bmi(height_cm, weight_kg)
                result['details']['bmi'] = bmi

                if bmi < 18.5:
                    result['score'] = 3
                    result['details']['reason'] = 'BMI<18.5 (3分)'
                else:
                    result['score'] = 0
                    result['details']['reason'] = 'BMI≥18.5'
            else:
                result['score'] = 0
                result['details']['reason'] = '数据不足，按0分计'

        except Exception as e:
            self.logger.error(f"计算BMI评分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_weight_loss_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算体重减轻评分"""
        result = {
            'component': '体重减轻',
            'score': 0,
            'details': {}
        }

        try:
            current_weight = data.get('weight_current_kg')
            weight_1m_ago = data.get('weight_1_month_ago_kg')
            weight_2m_ago = data.get('weight_2_months_ago_kg')  # 需要扩展字段
            weight_3m_ago = data.get('weight_3_months_ago_kg')

            # 优先使用1个月数据，其次3个月数据
            if current_weight and weight_1m_ago and weight_1m_ago > 0:
                loss_percent = calculate_weight_loss_percentage(weight_1m_ago, current_weight)
                result['details']['loss_percent_1m'] = loss_percent

                if loss_percent > 5:
                    result['score'] = 3
                    result['details']['reason'] = '1个月内体重下降>5% (3分)'
                    return result

            if current_weight and weight_3m_ago and weight_3m_ago > 0:
                loss_percent = calculate_weight_loss_percentage(weight_3m_ago, current_weight)
                result['details']['loss_percent_3m'] = loss_percent

                if loss_percent > 5:
                    result['score'] = 1
                    result['details']['reason'] = '3个月内体重下降>5% (1分)'
                    return result

            result['details']['reason'] = '无显著体重减轻'

        except Exception as e:
            self.logger.error(f"计算体重减轻评分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_intake_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算膳食摄入减少评分"""
        result = {
            'component': '膳食摄入减少',
            'score': 0,
            'details': {}
        }

        try:
            intake_reduction_ratio = data.get('intake_reduction_ratio', 'none')

            if intake_reduction_ratio == '25-50%':
                result['score'] = 1
                result['details']['reason'] = '较从前减少25%~50% (1分)'
            elif intake_reduction_ratio == '50-75%':
                result['score'] = 2
                result['details']['reason'] = '较从前减少50%~75% (2分)'
            elif intake_reduction_ratio == '75-100%':
                result['score'] = 3
                result['details']['reason'] = '较从前减少75%~100% (3分)'
            else:
                result['details']['reason'] = '无明显摄入减少'

        except Exception as e:
            self.logger.error(f"计算膳食摄入减少评分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_disease_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算疾病严重程度评分"""
        result = {
            'score': 0,
            'diseases': [],
            'details': {}
        }

        try:
            nrs_diseases = data.get('nrs_diseases', {})
            max_score = 0
            diseases_found = []

            # 检查1分疾病
            if 'score_1' in nrs_diseases:
                for disease in nrs_diseases['score_1']:
                    diseases_found.append({'name': disease, 'score': 1})
                    max_score = max(max_score, 1)

            # 检查2分疾病
            if 'score_2' in nrs_diseases:
                for disease in nrs_diseases['score_2']:
                    diseases_found.append({'name': disease, 'score': 2})
                    max_score = max(max_score, 2)

            # 检查3分疾病
            if 'score_3' in nrs_diseases:
                for disease in nrs_diseases['score_3']:
                    diseases_found.append({'name': disease, 'score': 3})
                    max_score = max(max_score, 3)

            result['score'] = max_score
            result['diseases'] = diseases_found

            if diseases_found:
                result['details']['reason'] = f'存在特定疾病，最高评分{max_score}分'
            else:
                # 如果没有特定疾病，根据一般疾病程度评分
                activity_level = data.get('activity_level', 'normal')
                if activity_level == 'restricted':
                    result['score'] = 1
                    result['details']['reason'] = '轻度慢性疾病患者 (1分)'
                elif activity_level == 'bed_chair_50pct':
                    result['score'] = 2
                    result['details']['reason'] = '中度疾病需要卧床 (2分)'
                elif activity_level == 'bedridden':
                    result['score'] = 3
                    result['details']['reason'] = '重度疾病ICU患者 (3分)'
                else:
                    result['details']['reason'] = '无明显疾病负担'

        except Exception as e:
            self.logger.error(f"计算疾病严重程度评分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_age_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算年龄评分"""
        result = {
            'score': 0,
            'details': {}
        }

        try:
            age = data.get('age_at_assessment', 0)

            if age >= 70:
                result['score'] = 1
                result['details']['reason'] = '年龄≥70岁 (1分)'
            else:
                result['details']['reason'] = '年龄<70岁 (0分)'

        except Exception as e:
            self.logger.error(f"计算年龄评分失败: {e}")
            result['score'] = 0

        return result

    def _determine_risk_level(self, total_score: int) -> str:
        """确定风险等级"""
        if total_score >= 3:
            return '高风险'
        elif total_score >= 1:
            return '低风险'
        else:
            return '无风险'

    def _create_error_result(self) -> Dict[str, Any]:
        """创建错误结果"""
        return {
            'nutrition_score': 0,
            'disease_score': 0,
            'age_score': 0,
            'total_score': -1,
            'risk_level': '计算错误',
            'conclusion': '计算错误',
            'details': {'error': '计算失败'}
        }

    def get_detailed_report(self, result: Dict[str, Any]) -> str:
        """获取详细报告"""
        report = []
        report.append("营养风险筛查NRS2002评估报告")
        report.append("=" * 50)

        # 总分和风险等级
        report.append(f"总分: {result['total_score']}分")
        report.append(f"风险等级: {result['risk_level']}")
        report.append(f"结论: {result['conclusion']}")
        report.append("")

        # 详细评分
        report.append("详细评分:")
        report.append(f"  营养受损评分: {result['nutrition_score']}分")

        if 'nutrition' in result['details']:
            nutrition_details = result['details']['nutrition']
            if 'components' in nutrition_details:
                for comp in nutrition_details['components']:
                    report.append(f"    - {comp['component']}: {comp['score']}分")
                    if 'reason' in comp.get('details', {}):
                        report.append(f"      理由: {comp['details']['reason']}")

        report.append(f"  疾病严重程度评分: {result['disease_score']}分")

        if 'disease' in result['details']:
            disease_details = result['details']['disease']
            if 'diseases' in disease_details:
                for disease in disease_details['diseases']:
                    report.append(f"    - {disease['name']}: {disease['score']}分")
            if 'reason' in disease_details.get('details', {}):
                report.append(f"    理由: {disease_details['details']['reason']}")

        report.append(f"  年龄评分: {result['age_score']}分")

        if 'age' in result['details']:
            age_details = result['details']['age']
            if 'reason' in age_details.get('details', {}):
                report.append(f"    理由: {age_details['details']['reason']}")

        report.append("")

        # 结果判断
        report.append("结果判断标准:")
        report.append("  营养风险总评分 ≥3 分: 患者处于营养风险，制定一般性营养支持计划")
        report.append("  营养风险总评分 < 3 分: 每2周复查营养风险筛查")

        report.append("")
        report.append(f"最终评估: {result['conclusion']}")

        return "\n".join(report)