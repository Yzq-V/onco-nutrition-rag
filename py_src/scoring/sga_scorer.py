"""
SGA评分计算器 - 主观整体评估表
参考：sga.pdf
"""
import logging
from typing import Dict, Any, List, Optional
from enum import Enum

from ..utils.logger import get_logger
from ..utils.common import calculate_weight_loss_percentage

logger = get_logger(__name__)


class SGAGrade(Enum):
    """SGA分级"""
    A = "A"  # 营养状况正常
    B = "B"  # 轻~中度营养不良
    C = "C"  # 重度营养不良


class SGAScorer:
    """主观整体评估表(SGA)评分器"""

    def __init__(self):
        self.logger = get_logger(__name__)

    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算SGA评分

        Args:
            data: 患者数据字典

        Returns:
            SGA评分结果
        """
        try:
            self.logger.info("开始计算SGA评分")

            # 初始化结果
            result = {
                'items': [],
                'grade': 'A',  # 默认A级
                'conclusion': '营养状况正常',
                'details': {},
                'score': 0  # A=0, B=1, C=2
            }

            # 评估各项指标
            items = []

            # 1. 体重下降
            weight_result = self._assess_weight_loss(data)
            items.append(weight_result)

            # 2. 饮食改变
            diet_result = self._assess_diet_change(data)
            items.append(diet_result)

            # 3. 胃肠道症状
            symptom_result = self._assess_gi_symptoms(data)
            items.append(symptom_result)

            # 4. 活动能力
            activity_result = self._assess_activity(data)
            items.append(activity_result)

            # 5. 应激反应
            stress_result = self._assess_stress(data)
            items.append(stress_result)

            # 6. 肌肉萎缩
            muscle_result = self._assess_muscle_wasting(data)
            items.append(muscle_result)

            # 7. 皮下脂肪丢失
            fat_result = self._assess_fat_loss(data)
            items.append(fat_result)

            # 8. 踝部水肿
            edema_result = self._assess_edema(data)
            items.append(edema_result)

            result['items'] = items

            # 确定分级
            grade = self._determine_grade(items)
            result['grade'] = grade

            # 设置结论和分数
            if grade == SGAGrade.A.value:
                result['conclusion'] = '营养状况正常'
                result['score'] = 0
            elif grade == SGAGrade.B.value:
                result['conclusion'] = '轻~中度营养不良'
                result['score'] = 1
            elif grade == SGAGrade.C.value:
                result['conclusion'] = '重度营养不良'
                result['score'] = 2

            # 记录详细信息
            result['details'] = {
                'grade_counts': self._count_grades(items),
                'total_items': len(items)
            }

            self.logger.info(f"SGA评分完成: 分级={grade}, 结论={result['conclusion']}")
            return result

        except Exception as e:
            self.logger.error(f"计算SGA评分失败: {e}", exc_info=True)
            return self._create_error_result()

    def _assess_weight_loss(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估体重下降"""
        result = {
            'item': '体重下降',
            'grade': 'A',
            'details': {}
        }

        try:
            current_weight = data.get('weight_current_kg')
            weight_6m_ago = data.get('weight_6_months_ago_kg')
            weight_1m_ago = data.get('weight_1_month_ago_kg')

            if current_weight and weight_6m_ago and weight_6m_ago > 0:
                # 计算6个月体重丢失百分比
                loss_percent_6m = calculate_weight_loss_percentage(
                    weight_6m_ago, current_weight
                )

                result['details']['loss_percent_6m'] = loss_percent_6m

                # 判断分级
                if loss_percent_6m < 5:
                    # 近6个月内体重无下降
                    result['grade'] = 'A'
                    result['details']['reason'] = '近6个月内体重无下降'
                elif 5 <= loss_percent_6m <= 10:
                    # 近6个月内体重持续性下降达5%~10%
                    result['grade'] = 'B'
                    result['details']['reason'] = '近6个月内体重持续性下降达5%~10%'
                elif loss_percent_6m > 10:
                    # 检查是否近1个月体重恢复
                    if weight_1m_ago and weight_1m_ago > 0:
                        loss_1m = calculate_weight_loss_percentage(weight_1m_ago, current_weight)
                        if loss_1m < 0:  # 体重增加
                            result['grade'] = 'A'
                            result['details']['reason'] = '近6个月体重下降>10%，但近1个月体重恢复'
                        else:
                            result['grade'] = 'C'
                            result['details']['reason'] = '近6个月内体重下降>10%'
                    else:
                        result['grade'] = 'C'
                        result['details']['reason'] = '近6个月内体重下降>10%'

        except Exception as e:
            self.logger.error(f"评估体重下降失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_diet_change(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估饮食改变"""
        result = {
            'item': '饮食改变',
            'grade': 'A',
            'details': {}
        }

        try:
            intake_reduction_ratio = data.get('intake_reduction_ratio', 'none')
            diet_consistency = data.get('diet_consistency', 'normal')

            # 判断分级
            if intake_reduction_ratio == 'none' and diet_consistency == 'normal':
                result['grade'] = 'A'
                result['details']['reason'] = '无或较少饮食改变'
            elif intake_reduction_ratio in ['25-50%', '50-75%'] or diet_consistency in ['suboptimal_solid',
                                                                                        'full_liquid']:
                result['grade'] = 'B'
                result['details']['reason'] = '摄食量减少或呈流质饮食'
            elif intake_reduction_ratio == '75-100%' or diet_consistency == 'starvation':
                result['grade'] = 'C'
                result['details']['reason'] = '摄食严重减少或呈饥饿状态'

            result['details']['intake_reduction'] = intake_reduction_ratio
            result['details']['diet_consistency'] = diet_consistency

        except Exception as e:
            self.logger.error(f"评估饮食改变失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_gi_symptoms(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估胃肠道症状"""
        result = {
            'item': '胃肠道症状',
            'grade': 'A',
            'details': {}
        }

        try:
            # 检查症状
            has_nausea = data.get('has_nausea', False)
            has_vomiting = data.get('has_vomiting', False)
            has_diarrhea = data.get('has_diarrhea', False)
            symptom_duration_weeks = data.get('symptom_duration_weeks', 0)

            has_symptoms = has_nausea or has_vomiting or has_diarrhea

            # 判断分级
            if not has_symptoms:
                result['grade'] = 'A'
                result['details']['reason'] = '无消化道症状'
            elif has_symptoms and symptom_duration_weeks < 2:
                result['grade'] = 'B'
                result['details']['reason'] = '轻度消化道症状持续时间<2周'
            elif has_symptoms and symptom_duration_weeks >= 2:
                result['grade'] = 'C'
                result['details']['reason'] = '重度消化道症状持续时间>2周'

            result['details']['has_nausea'] = has_nausea
            result['details']['has_vomiting'] = has_vomiting
            result['details']['has_diarrhea'] = has_diarrhea
            result['details']['symptom_duration_weeks'] = symptom_duration_weeks

        except Exception as e:
            self.logger.error(f"评估胃肠道症状失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_activity(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估活动能力"""
        result = {
            'item': '活动能力',
            'grade': 'A',
            'details': {}
        }

        try:
            activity_level = data.get('activity_level', 'normal')

            # 判断分级
            if activity_level == 'normal':
                result['grade'] = 'A'
                result['details']['reason'] = '无限制'
            elif activity_level == 'restricted':
                result['grade'] = 'B'
                result['details']['reason'] = '正常活动受限'
            elif activity_level in ['bed_chair_50pct', 'bedridden']:
                result['grade'] = 'C'
                result['details']['reason'] = '活动明显受限，仅能卧床或坐椅子'

            result['details']['activity_level'] = activity_level

        except Exception as e:
            self.logger.error(f"评估活动能力失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_stress(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估应激反应"""
        result = {
            'item': '应激反应',
            'grade': 'A',
            'details': {}
        }

        try:
            has_fever = data.get('has_fever', False)
            fever_max_temp = data.get('fever_max_temp', 0)
            fever_duration_days = data.get('fever_duration_days', 0)

            # 判断分级
            if not has_fever:
                result['grade'] = 'A'
                result['details']['reason'] = '无发热'
            elif has_fever and 37 <= fever_max_temp < 39 and fever_duration_days < 3:
                result['grade'] = 'B'
                result['details']['reason'] = '近3天体温波动在37℃~39℃之间'
            elif has_fever and fever_max_temp >= 39 and fever_duration_days >= 3:
                result['grade'] = 'C'
                result['details']['reason'] = '体温≥39℃持续3天以上'

            result['details']['has_fever'] = has_fever
            result['details']['fever_max_temp'] = fever_max_temp
            result['details']['fever_duration_days'] = fever_duration_days

        except Exception as e:
            self.logger.error(f"评估应激反应失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_muscle_wasting(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估肌肉萎缩"""
        result = {
            'item': '肌肉萎缩',
            'grade': 'A',
            'details': {}
        }

        try:
            muscle_wasting_severity = data.get('muscle_wasting_severity', 'none')

            # 判断分级
            if muscle_wasting_severity == 'none':
                result['grade'] = 'A'
                result['details']['reason'] = '无'
            elif muscle_wasting_severity in ['mild', 'moderate']:
                result['grade'] = 'B'
                result['details']['reason'] = '轻度~中度'
            elif muscle_wasting_severity == 'severe':
                result['grade'] = 'C'
                result['details']['reason'] = '重度'

            result['details']['muscle_wasting_severity'] = muscle_wasting_severity

        except Exception as e:
            self.logger.error(f"评估肌肉萎缩失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_fat_loss(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估皮下脂肪丢失"""
        result = {
            'item': '皮下脂肪丢失',
            'grade': 'A',
            'details': {}
        }

        try:
            fat_loss_present = data.get('is_subcutaneous_fat_loss', False)
            fat_loss_severity = data.get('fat_loss_severity', 'none')

            # 判断分级
            if not fat_loss_present or fat_loss_severity == 'none':
                result['grade'] = 'A'
                result['details']['reason'] = '无'
            elif fat_loss_severity in ['mild', 'moderate']:
                result['grade'] = 'B'
                result['details']['reason'] = '轻度~中度'
            elif fat_loss_severity == 'severe':
                result['grade'] = 'C'
                result['details']['reason'] = '重度'

            result['details']['fat_loss_present'] = fat_loss_present
            result['details']['fat_loss_severity'] = fat_loss_severity

        except Exception as e:
            self.logger.error(f"评估皮下脂肪丢失失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _assess_edema(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """评估踝部水肿"""
        result = {
            'item': '踝部水肿',
            'grade': 'A',
            'details': {}
        }

        try:
            edema_present = data.get('is_edema_present', False)
            edema_severity = data.get('edema_severity', 'none')

            # 判断分级
            if not edema_present or edema_severity == 'none':
                result['grade'] = 'A'
                result['details']['reason'] = '无'
            elif edema_severity in ['mild', 'moderate']:
                result['grade'] = 'B'
                result['details']['reason'] = '轻度~中度'
            elif edema_severity == 'severe':
                result['grade'] = 'C'
                result['details']['reason'] = '重度'

            result['details']['edema_present'] = edema_present
            result['details']['edema_severity'] = edema_severity

        except Exception as e:
            self.logger.error(f"评估踝部水肿失败: {e}")
            result['grade'] = 'A'  # 默认A级

        return result

    def _determine_grade(self, items: List[Dict[str, Any]]) -> str:
        """
        确定SGA分级

        Args:
            items: 各项评估结果

        Returns:
            SGA分级: 'A', 'B', 或 'C'
        """
        try:
            # 统计各分级数量
            grade_counts = self._count_grades(items)

            # SGA标准：至少5项属于C或B级者，才可分别判定为重或中度营养不良
            c_count = grade_counts.get('C', 0)
            b_count = grade_counts.get('B', 0)

            if c_count >= 5:
                return 'C'  # 重度营养不良
            elif b_count >= 5:
                return 'B'  # 轻~中度营养不良
            else:
                return 'A'  # 营养状况正常

        except Exception as e:
            self.logger.error(f"确定SGA分级失败: {e}")
            return 'A'  # 默认A级

    def _count_grades(self, items: List[Dict[str, Any]]) -> Dict[str, int]:
        """统计各分级数量"""
        counts = {'A': 0, 'B': 0, 'C': 0}
        for item in items:
            grade = item.get('grade', 'A')
            if grade in counts:
                counts[grade] += 1
        return counts

    def _create_error_result(self) -> Dict[str, Any]:
        """创建错误结果"""
        return {
            'items': [],
            'grade': 'error',
            'conclusion': '计算错误',
            'details': {'error': '计算失败'},
            'score': -1
        }

    def get_detailed_report(self, result: Dict[str, Any]) -> str:
        """获取详细报告"""
        report = []
        report.append("主观整体评估表(SGA)评估报告")
        report.append("=" * 50)

        # 总体结论
        report.append(f"评估结果: SGA-{result['grade']}级")
        report.append(f"结论: {result['conclusion']}")
        report.append("")

        # 各项评估结果
        report.append("各项指标评估:")
        for item in result.get('items', []):
            report.append(f"  - {item['item']}: {item['grade']}级")
            for key, value in item.get('details', {}).items():
                if key != 'reason':
                    report.append(f"    {key}: {value}")
            if 'reason' in item.get('details', {}):
                report.append(f"    理由: {item['details']['reason']}")

        report.append("")

        # 分级统计
        if 'details' in result and 'grade_counts' in result['details']:
            counts = result['details']['grade_counts']
            report.append(f"分级统计: A级={counts.get('A', 0)}, B级={counts.get('B', 0)}, C级={counts.get('C', 0)}")
            report.append(f"评估标准: 至少5项属于C或B级者，才可分别判定为重或中度营养不良")

        report.append("")
        report.append(f"最终评估: {result['conclusion']}")

        return "\n".join(report)