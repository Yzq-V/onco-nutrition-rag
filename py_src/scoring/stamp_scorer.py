"""
STAMP评分计算器 - 儿童营养风险筛查
参考：儿童营养风险筛查表.docx
"""
import logging
from typing import Dict, Any, List, Optional

from ..utils.logger import get_logger

logger = get_logger(__name__)


class STAMPScorer:
    """儿童营养风险筛查表(STAMP)评分器"""

    def __init__(self):
        self.logger = get_logger(__name__)

    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        计算STAMP评分

        Args:
            data: 患者数据字典

        Returns:
            STAMP评分结果
        """
        try:
            self.logger.info("开始计算STAMP评分")

            # 初始化结果
            result = {
                'scores': {},  # 各项得分
                'total_score': 0,  # 总分
                'risk_category': '低风险',  # 风险等级
                'recommendation': '继续常规临床治疗，每周重测',
                'details': {}
            }

            # 计算各项得分
            scores = {}

            # 1. 疾病风险评分
            disease_score = self._calculate_disease_score(data)
            scores['disease'] = disease_score

            # 2. 营养摄入评分
            intake_score = self._calculate_intake_score(data)
            scores['intake'] = intake_score

            # 3. 生长情况评分
            growth_score = self._calculate_growth_score(data)
            scores['growth'] = growth_score

            result['scores'] = scores

            # 计算总分
            total_score = (
                    disease_score['score'] +
                    intake_score['score'] +
                    growth_score['score']
            )
            result['total_score'] = total_score

            # 确定风险等级和建议
            risk_category, recommendation = self._determine_risk_category_and_recommendation(total_score)
            result['risk_category'] = risk_category
            result['recommendation'] = recommendation

            # 记录详细信息
            result['details'] = {
                'disease_details': disease_score.get('details', {}),
                'intake_details': intake_score.get('details', {}),
                'growth_details': growth_score.get('details', {})
            }

            self.logger.info(f"STAMP评分完成: 总分={total_score}, 风险等级={risk_category}")
            return result

        except Exception as e:
            self.logger.error(f"计算STAMP评分失败: {e}", exc_info=True)
            return self._create_error_result()

    def _calculate_disease_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算疾病风险评分"""
        result = {
            'category': '疾病风险',
            'score': 0,
            'details': {}
        }

        try:
            stamp_diseases = data.get('stamp_high_risk_diseases', '')
            age = data.get('age_at_assessment', 0)

            # 检查是否为儿童
            if age >= 18:
                result['details']['reason'] = '非儿童患者，按0分计'
                return result

            # 2分疾病列表
            score_2_diseases = [
                '小手术', '饮食行为问题', '心脏病', '糖尿病', '神经肌肉病',
                '精神疾病', '脑瘫', '胃食管反流', '唇/腭裂', '呼吸道合胞病毒感染',
                '乳糜泻', '单一食物过敏', '单一食物不耐受'
            ]

            # 3分疾病列表
            score_3_diseases = [
                '大手术', '吞咽困难', '肠衰竭', '顽固性腹泻', '肾病', '肾衰竭',
                '克罗恩病', '囊性纤维化', '烧伤', '严重创伤', '肝脏疾病',
                '积极治疗中的肿瘤', '先天性代谢异常', '多种食物过敏', '多种食物不耐受'
            ]

            # 检查疾病
            found_diseases = []
            max_score = 0

            # 从医生输入的疾病字符串中检查
            if stamp_diseases:
                diseases_list = [d.strip() for d in stamp_diseases.split(',')]
                for disease in diseases_list:
                    if disease in score_3_diseases:
                        found_diseases.append({'name': disease, 'score': 3})
                        max_score = max(max_score, 3)
                    elif disease in score_2_diseases:
                        found_diseases.append({'name': disease, 'score': 2})
                        max_score = max(max_score, 2)

            result['score'] = max_score
            result['details']['found_diseases'] = found_diseases

            if found_diseases:
                result['details']['reason'] = f'存在相关疾病，最高评分{max_score}分'
            else:
                result['details']['reason'] = '无相关疾病，正常营养状态 (0分)'

        except Exception as e:
            self.logger.error(f"计算疾病风险评分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_intake_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算营养摄入评分"""
        result = {
            'category': '营养摄入',
            'score': 0,
            'details': {}
        }

        try:
            intake_reduction_ratio = data.get('intake_reduction_ratio', 'none')
            diet_consistency = data.get('diet_consistency', 'normal')

            # 判断评分
            if intake_reduction_ratio == 'none' and diet_consistency == 'normal':
                result['score'] = 0
                result['details']['reason'] = '饮食较前无变化或饮食摄入良好 (0分)'
            elif intake_reduction_ratio in ['50-75%', '75-100%']:
                result['score'] = 2
                result['details']['reason'] = '饮食较前进食减少一半及以上 (2分)'
            elif diet_consistency == 'starvation':
                result['score'] = 3
                result['details']['reason'] = '无营养摄入 (3分)'
            else:
                result['details']['reason'] = '无明显摄入减少 (0分)'

            result['details']['intake_reduction'] = intake_reduction_ratio
            result['details']['diet_consistency'] = diet_consistency

        except Exception as e:
            self.logger.error(f"计算营养摄入评分失败: {e}")
            result['score'] = 0

        return result

    def _calculate_growth_score(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """计算生长情况评分"""
        result = {
            'category': '生长情况',
            'score': 0,
            'details': {}
        }

        try:
            # 这里需要生长曲线百分位数据
            # 由于数据采集时可能没有这些数据，这里使用简化逻辑
            growth_chart_deviation = data.get('growth_chart_deviation', 'none')

            if growth_chart_deviation == 'none':
                result['score'] = 0
                result['details']['reason'] = '相似的百分位数/栏 (0分)'
            elif growth_chart_deviation == 'gt_2_percentiles':
                result['score'] = 1
                result['details']['reason'] = '＞2个百分位数/栏 (1分)'
            elif growth_chart_deviation == 'gt_3_percentiles_or_low_weight':
                result['score'] = 3
                result['details']['reason'] = '＞3个百分位数/栏或体重＜第2个百分位 (3分)'
            else:
                result['details']['reason'] = '数据不足，按0分计'

            result['details']['growth_chart_deviation'] = growth_chart_deviation

        except Exception as e:
            self.logger.error(f"计算生长情况评分失败: {e}")
            result['score'] = 0

        return result

    def _determine_risk_category_and_recommendation(self, total_score: int) -> tuple:
        """
        根据总分确定风险等级和建议

        Returns:
            (风险等级, 建议)
        """
        if total_score >= 4:
            return '高风险', '须进行营养治疗'
        elif 2 <= total_score <= 3:
            return '中等风险', '须连续3天监测营养摄入状况，3天后再行筛查'
        else:  # 0-1分
            return '低风险', '可继续常规临床治疗，每周重测'

    def _create_error_result(self) -> Dict[str, Any]:
        """创建错误结果"""
        return {
            'scores': {},
            'total_score': -1,
            'risk_category': '计算错误',
            'recommendation': '计算错误',
            'details': {'error': '计算失败'}
        }

    def get_detailed_report(self, result: Dict[str, Any]) -> str:
        """获取详细报告"""
        report = []
        report.append("儿童营养风险筛查表(STAMP)评估报告")
        report.append("=" * 50)

        # 总体结论
        report.append(f"总分: {result['total_score']}分")
        report.append(f"风险等级: {result['risk_category']}")
        report.append(f"建议: {result['recommendation']}")
        report.append("")

        # 详细评分
        report.append("详细评分:")

        for category, category_result in result.get('scores', {}).items():
            report.append(f"  {category_result['category']}: {category_result['score']}分")
            if 'details' in category_result:
                if 'reason' in category_result['details']:
                    report.append(f"    理由: {category_result['details']['reason']}")
                if 'found_diseases' in category_result['details']:
                    for disease in category_result['details']['found_diseases']:
                        report.append(f"    - {disease['name']}: {disease['score']}分")

        report.append("")

        # 风险等级标准
        report.append("风险等级标准:")
        report.append("  分数≥4: 高风险，须进行营养治疗")
        report.append("  分数2-3分: 中等风险，须连续3天监测营养摄入状况，3天后再行筛查")
        report.append("  分数0-1: 低风险，可继续常规临床治疗，每周重测")

        report.append("")
        report.append(f"最终评估: {result['risk_category']}, {result['recommendation']}")

        return "\n".join(report)