"""
改良PG-SGA评分计算器 - 改良主观整体营养状况评量表
参考：改良CPG-SGA.docx
"""
import logging
from typing import Dict, Any, List, Optional

from ..utils.logger import get_logger
from ..utils.common import calculate_weight_loss_percentage

logger = get_logger(__name__)


class PGSGAScorer:
    """改良主观整体营养状况评量表(PG-SGA)评分器"""

    def __init__(self):
        self.logger = get_logger(__name__)

    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算PG-SGA评分

        Args:
            data: 患者数据字典

        Returns:
            PG-SGA评分结果
        """
        try:
            self.logger.info("开始计算PG-SGA评分")

            # 初始化结果
            result = {
                'box_scores': {},  # 各box得分
                'total_score': 0,  # 总分
                'severity': '无营养不良',  # 严重程度
                'recommendation': '无需干预',  # 建议
                'details': {}
            }

            # 计算各box得分
            box_scores = {}

            # Box1: 体重
            box1_score = self._calculate_box1_score(data)
            box_scores['box1'] = box1_score

            # Box2: 膳食摄入
            box2_score = self._calculate_box2_score(data)
            box_scores['box2'] = box2_score

            # Box3: 症状
            box3_score = self._calculate_box3_score(data)
            box_scores['box3'] = box3_score

            # Box4: 活动和功能
            box4_score = self._calculate_box4_score(data)
            box_scores['box4'] = box4_score

            # Box5: 年龄
            box5_score = self._calculate_box5_score(data)
            box_scores['box5'] = box5_score

            result['box_scores'] = box_scores

            # 计算总分
            total_score = sum(score['score'] for score in box_scores.values())
            result['total_score'] = total_score

            # 确定严重程度和建议
            severity, recommendation = self._determine_severity_and_recommendation(total_score)
            result['severity'] = severity
            result['recommendation'] = recommendation

            # 记录详细信息
            result['details'] = {
                'weight_loss_details': box1_score.get('details', {}),
                'diet_details': box2_score.get('details', {}),
                'symptom_details': box3_score.get('details', {}),
                'activity_details': box4_score.get('details', {}),
                'age_details': box5_score.get('details', {})
            }

            self.logger.info(f"PG-SGA评分完成: 总分={total_score}, 严重程度={severity}")
            return result

        except Exception as e:
            self.logger.error(f"计算PG-SGA评分失败: {e}", exc_info=True)
            return self._create_error_result()

    def _calculate_box1_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算Box1: 体重得分"""
        result = {
            'box': 'Box1: 体重',
            'score': 0,
            'details': {}
        }

        try:
            current_weight = data.get('weight_current_kg')
            weight_1m_ago = data.get('weight_1_month_ago_kg')
            weight_6m_ago = data.get('weight_6_months_ago_kg')
            weight_change_2w = data.get('weight_change_2w_trend', 'stable')

            # 优先使用1个月数据，其次6个月数据
            loss_percent = 0
            time_period = ""

            if current_weight and weight_1m_ago and weight_1m_ago > 0:
                loss_percent = calculate_weight_loss_percentage(weight_1m_ago, current_weight)
                time_period = "1月内"
                result['details']['weight_1m_ago'] = weight_1m_ago
            elif current_weight and weight_6m_ago and weight_6m_ago > 0:
                loss_percent = calculate_weight_loss_percentage(weight_6m_ago, current_weight)
                time_period = "6月内"
                result['details']['weight_6m_ago'] = weight_6m_ago

            result['details']['current_weight'] = current_weight
            result['details']['loss_percent'] = loss_percent
            result['details']['time_period'] = time_period

            # 根据体重丢失百分比计算得分
            if time_period == "1月内":
                if loss_percent >= 10:
                    score = 4
                elif 5 <= loss_percent < 9.9:
                    score = 3
                elif 3 <= loss_percent < 4.9:
                    score = 2
                elif 2 <= loss_percent < 2.9:
                    score = 1
                else:
                    score = 0
            else:  # 6月内
                if loss_percent >= 20:
                    score = 4
                elif 10 <= loss_percent < 19.9:
                    score = 3
                elif 6 <= loss_percent < 9.9:
                    score = 2
                elif 2 <= loss_percent < 5.9:
                    score = 1
                else:
                    score = 0

            # 如果最近2周体重下降，额外加1分
            if weight_change_2w == 'decrease':
                score += 1
                result['details']['weight_change_2w'] = '下降 (+1分)'
            else:
                result['details']['weight_change_2w'] = weight_change_2w

            result['score'] = score
            result['details']['final_score'] = score

        except Exception as e:
            self.logger.error(f"计算Box1得分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_box2_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算Box2: 膳食摄入得分"""
        result = {
            'box': 'Box2: 膳食摄入',
            'score': 0,
            'details': {}
        }

        try:
            intake_reduction_ratio = data.get('intake_reduction_ratio', 'none')
            diet_consistency = data.get('diet_consistency', 'normal')

            # 2.1 与正常饮食相比，上个月整体的饭量
            # 题目2.1: 小于平常得1分
            if intake_reduction_ratio != 'none':
                score_2_1 = 1
                result['details']['intake_reduction'] = f"减少 ({score_2_1}分)"
            else:
                score_2_1 = 0
                result['details']['intake_reduction'] = f"无改变 ({score_2_1}分)"

            # 2.2 我现在进食（如果上题选择饭量小于平常）
            score_2_2 = 0
            if intake_reduction_ratio != 'none':
                if diet_consistency == 'suboptimal_solid':
                    score_2_2 = 1  # 普通饮食，只是饭量下降
                    result['details']['diet_consistency'] = f"普通饮食量少 ({score_2_2}分)"
                elif diet_consistency == 'full_liquid':
                    score_2_2 = 3  # 只能进食流食或营养液
                    result['details']['diet_consistency'] = f"只能进食流食 ({score_2_2}分)"
                elif diet_consistency == 'starvation':
                    score_2_2 = 4  # 每日总体进食量非常少
                    result['details']['diet_consistency'] = f"进食量非常少 ({score_2_2}分)"
                else:
                    result['details']['diet_consistency'] = f"正常 ({score_2_2}分)"
            else:
                result['details']['diet_consistency'] = f"正常 ({score_2_2}分)"

            # 取最高分作为该项目的得分
            result['score'] = max(score_2_1, score_2_2)
            result['details']['final_score'] = result['score']

        except Exception as e:
            self.logger.error(f"计算Box2得分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_box3_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算Box3: 症状得分"""
        result = {
            'box': 'Box3: 症状',
            'score': 0,
            'details': {}
        }

        try:
            # 症状列表和对应的分数
            symptoms = [
                # (症状字段, 症状名称, 分数)
                ('has_anorexia', '没有胃口', 3),
                ('has_nausea', '恶心、反胃', 1),
                ('has_vomiting', '呕吐', 3),
                ('has_constipation', '便秘', 1),
                ('has_diarrhea', '腹泻', 3),
                ('has_mouth_dry', '口干', 1),
                ('has_dysphagia', '吞咽困难', 2),
                ('has_taste_change', '味觉异常', 1),
                ('has_smell_change', '嗅觉异常', 1),
                ('has_early_satiety', '吃一点就饱', 1),
                ('has_pain', '疼痛', 3)
            ]

            symptom_scores = []
            symptom_details = []

            for field, name, score in symptoms:
                if data.get(field, False):
                    symptom_scores.append(score)
                    symptom_details.append(f"{name}({score}分)")

            # 计算总分
            total_score = sum(symptom_scores)
            result['score'] = total_score
            result['details']['symptoms'] = symptom_details
            result['details']['final_score'] = total_score

            if not symptom_details:
                result['details']['symptoms'] = ['无症状(0分)']

        except Exception as e:
            self.logger.error(f"计算Box3得分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_box4_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算Box4: 活动和功能得分"""
        result = {
            'box': 'Box4: 活动和功能',
            'score': 0,
            'details': {}
        }

        try:
            activity_level = data.get('activity_level', 'normal')

            # 根据活动能力评分
            if activity_level == 'normal':
                score = 0
                reason = '正常无限制'
            elif activity_level == 'restricted':
                score = 1
                reason = '与平常相比稍差，但尚能正常活动'
            elif activity_level == 'bed_chair_50pct':
                score = 3  # 多数时间卧床或坐着
                reason = '活动很少，一天多数时间卧床或坐着'
            elif activity_level == 'bedridden':
                score = 3  # 卧床不起
                reason = '卧床不起，很少下床'
            else:
                score = 0
                reason = '数据不足'

            result['score'] = score
            result['details']['activity_level'] = activity_level
            result['details']['reason'] = reason
            result['details']['final_score'] = score

        except Exception as e:
            self.logger.error(f"计算Box4得分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_box5_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算Box5: 年龄得分"""
        result = {
            'box': 'Box5: 年龄',
            'score': 0,
            'details': {}
        }

        try:
            age = data.get('age_at_assessment', 0)

            if age >= 65:
                result['score'] = 1
                result['details']['reason'] = '年龄≥65岁 (1分)'
            else:
                result['details']['reason'] = '年龄<65岁 (0分)'

            result['details']['age'] = age
            result['details']['final_score'] = result['score']

        except Exception as e:
            self.logger.error(f"计算Box5得分失败: {e}")
            result['score'] = 0

        return result

    def _determine_severity_and_recommendation(self, total_score: int) -> tuple:
        """
        根据总分确定严重程度和建议

        Returns:
            (严重程度, 建议)
        """
        if total_score == 0:
            return '无营养不良', '无需干预'
        elif 1 <= total_score <= 2:
            return '轻度营养不良', '需要营养宣教'
        elif 3 <= total_score <= 6:
            return '中度营养不良', '需要营养干预'
        else:  # total_score >= 7
            return '重度营养不良', '急需营养干预'

    def _create_error_result(self) -> Dict[str, Any]:
        """创建错误结果"""
        return {
            'box_scores': {},
            'total_score': -1,
            'severity': '计算错误',
            'recommendation': '计算错误',
            'details': {'error': '计算失败'}
        }

    def get_detailed_report(self, result: Dict[str, Any]) -> str:
        """获取详细报告"""
        report = []
        report.append("改良主观整体营养状况评量表(PG-SGA)评估报告")
        report.append("=" * 50)

        # 总体结论
        report.append(f"总分: {result['total_score']}分")
        report.append(f"严重程度: {result['severity']}")
        report.append(f"建议: {result['recommendation']}")
        report.append("")

        # 各box得分详情
        report.append("各项得分详情:")

        for box_name, box_result in result.get('box_scores', {}).items():
            report.append(f"  {box_result['box']}: {box_result['score']}分")
            if 'details' in box_result:
                for key, value in box_result['details'].items():
                    if key != 'final_score':
                        report.append(f"    {key}: {value}")

        report.append("")

        # 严重程度分级标准
        report.append("严重程度分级标准:")
        report.append("  0分: 无营养不良")
        report.append("  1-2分: 轻度营养不良")
        report.append("  3-6分: 中度营养不良")
        report.append("  ≥7分: 重度营养不良")

        report.append("")
        report.append(f"最终评估: {result['severity']}, {result['recommendation']}")

        return "\n".join(report)