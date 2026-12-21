"""
提示词引擎 - 设计和管理LLM提示词模板
"""
import json
import logging
from typing import Dict, Any, List, Optional
from string import Template

from ..utils.logger import get_logger
from ..utils.config_loader import get_config

logger = get_logger(__name__)


class PromptEngine:
    """提示词引擎"""

    def __init__(self):
        self.config = get_config()
        self._templates = self._load_templates()

    def _load_templates(self) -> Dict[str, str]:
        """加载提示词模板"""
        templates = {
            # 开场白模板
            'opening': """你好！我是医疗营养评估助手，我将通过几个简单的问题来了解您的营养状况。

首先，感谢您配合完成这次评估。我们的对话是完全保密的，所有信息仅用于医疗评估。

让我们开始吧！""",

            # 体重历史询问模板
            'weight_history': """为了更好地了解您的营养状况，我需要了解您的体重变化情况。

您还记得大概6个月前的体重吗？或者可以回忆一下，半年前您的衣服是否比现在更合身或更紧？

如果您记不清具体数字，可以告诉我一个大概的范围，比如"大概70公斤左右"或者"大概140斤"。""",

            # 饮食摄入询问模板
            'dietary_intake': """接下来，我想了解一下您的饮食情况。

和平时正常吃饭的时候相比，您最近的饭量减少了多少？
- 减少了大约四分之一（25%）？
- 减少了大约一半（50%）？
- 减少了四分之三（75%）以上？
- 还是基本没怎么吃？

请选择一个最接近的描述。""",

            # 症状细节询问模板
            'symptom_details': """您提到有${symptom}的情况，能告诉我更多细节吗？

1. 这种情况持续多久了？（几天？几周？）
2. ${specific_question}

请尽量详细描述，这有助于医生更好地了解您的情况。""",

            # 疼痛部位询问模板
            'pain_location': """您提到有疼痛的情况，请问具体是哪个部位疼痛？

例如：腹部、胸部、头部、关节等。""",

            # 确认模板
            'confirmation': """我理解您说的是：${summary}

请问我的理解正确吗？如果不正确，请告诉我需要修改的地方。""",

            # 感谢模板
            'thanks': """感谢您提供的信息！我已经记录了您的情况：

${summary}

医生会根据这些信息进行专业的营养评估。如果还有其他需要补充的信息，请随时告诉我。""",

            # 通用引导模板
            'general_guidance': """我注意到还有一些信息需要了解：

${missing_fields}

让我们从${next_field}开始吧，${question}"""
        }

        return templates

    def get_opening_prompt(self, patient_name: str = None) -> str:
        """获取开场白提示"""
        prompt = self._templates['opening']
        if patient_name:
            prompt = f"{patient_name}，{prompt}"
        return prompt

    def get_weight_history_prompt(self, current_weight: float = None) -> str:
        """获取体重历史询问提示"""
        prompt = self._templates['weight_history']
        if current_weight:
            prompt += f"\n\n您当前的体重是{current_weight}公斤，请对比这个数值回忆。"
        return prompt

    def get_dietary_intake_prompt(self) -> str:
        """获取饮食摄入询问提示"""
        return self._templates['dietary_intake']

    def get_symptom_details_prompt(self, symptom: str, specific_question: str = None) -> str:
        """获取症状细节询问提示"""
        template = Template(self._templates['symptom_details'])

        if not specific_question:
            if symptom == '疼痛':
                specific_question = "疼痛的程度如何？（轻微、中等、严重）"
            elif symptom == '恶心':
                specific_question = "恶心的频率如何？（每天几次？饭后更明显？）"
            elif symptom == '呕吐':
                specific_question = "呕吐的频率和量大约是多少？"
            else:
                specific_question = "这种情况对您的日常生活影响大吗？"

        return template.substitute(
            symptom=symptom,
            specific_question=specific_question
        )

    def get_pain_location_prompt(self) -> str:
        """获取疼痛部位询问提示"""
        return self._templates['pain_location']

    def get_confirmation_prompt(self, summary: str) -> str:
        """获取确认提示"""
        template = Template(self._templates['confirmation'])
        return template.substitute(summary=summary)

    def get_thanks_prompt(self, summary: str) -> str:
        """获取感谢提示"""
        template = Template(self._templates['thanks'])
        return template.substitute(summary=summary)

    def get_guidance_prompt(self, missing_fields: List[str],
                            next_field: str, question: str) -> str:
        """获取引导提示"""
        template = Template(self._templates['general_guidance'])

        fields_text = "\n".join([f"- {field}" for field in missing_fields])

        return template.substitute(
            missing_fields=fields_text,
            next_field=next_field,
            question=question
        )

    def get_field_specific_prompt(self, field_name: str, context: Dict[str, Any] = None) -> str:
        """获取字段特定的询问提示"""
        field_prompts = {
            '6个月前体重': self.get_weight_history_prompt(context.get('current_weight') if context else None),
            '进食减少比例': self.get_dietary_intake_prompt(),
            '疼痛部位': self.get_pain_location_prompt(),
            '症状持续时间': "这个症状持续多久了？（请用周或天来描述）",
            '饮食性状': "您最近主要吃什么类型的食物？\n- 普通饭菜但量少\n- 只能吃软食或半流食\n- 只能喝流质（粥、汤）\n- 基本没怎么吃",
            '体重趋势': "最近两周您的体重变化趋势是？\n- 下降了\n- 基本没变\n- 增加了",
            '1个月前体重': "您还记得1个月前的体重吗？或者可以对比一下，一个月前和现在穿衣服的感觉？",
            '3个月前体重': "您还记得3个月前的体重吗？可以回忆一下季度初的情况。"
        }

        return field_prompts.get(field_name, f"请告诉我您的{field_name}情况：")

    def create_conversation_context(self, patient_data: Dict[str, Any],
                                    target_fields: List[str]) -> Dict[str, Any]:
        """创建对话上下文"""
        context = {
            'patient_info': {
                'name': patient_data.get('name', '患者'),
                'age': patient_data.get('age_at_assessment', 0),
                'gender': '男' if patient_data.get('gender') == 'M' else '女',
                'diagnosis': patient_data.get('primary_diagnosis', '')
            },
            'current_data': {
                'height': patient_data.get('height_cm'),
                'weight': patient_data.get('weight_current_kg'),
                'bmi': patient_data.get('bmi'),
                'symptoms': self._extract_symptoms(patient_data)
            },
            'target_fields': target_fields,
            'conversation_phase': 'initial',
            'extracted_data': {}
        }

        return context

    def _extract_symptoms(self, patient_data: Dict[str, Any]) -> List[str]:
        """提取症状列表"""
        symptoms = []
        symptom_fields = [
            ('has_nausea', '恶心'),
            ('has_vomiting', '呕吐'),
            ('has_diarrhea', '腹泻'),
            ('has_constipation', '便秘'),
            ('has_mouth_dry', '口干'),
            ('has_dysphagia', '吞咽困难'),
            ('has_early_satiety', '早饱'),
            ('has_anorexia', '食欲不振'),
            ('has_pain', '疼痛')
        ]

        for field, name in symptom_fields:
            if patient_data.get(field):
                symptoms.append(name)

        return symptoms

    def generate_system_prompt(self, context: Dict[str, Any]) -> str:
        """生成系统提示"""
        system_prompt = f"""你是一名专业的医疗营养评估助手，负责通过与患者对话收集营养评估所需的信息。

患者信息：
- 姓名：{context['patient_info']['name']}
- 年龄：{context['patient_info']['age']}岁
- 性别：{context['patient_info']['gender']}
- 诊断：{context['patient_info']['diagnosis']}

当前已知信息：
- 身高：{context['current_data']['height'] or '未知'} cm
- 当前体重：{context['current_data']['weight'] or '未知'} kg
- BMI：{context['current_data']['bmi'] or '未知'}
- 现有症状：{', '.join(context['current_data']['symptoms']) or '无'}

需要收集的信息：
{chr(10).join([f'- {field}' for field in context['target_fields']])}

对话要求：
1. 使用友好、关怀的语气，让患者感到舒适
2. 一次只问一个问题，避免多个问题一起问
3. 对于数值型问题（如体重），如果患者不确定，可以询问大概范围
4. 对于分类问题（如饮食减少比例），提供明确的选项
5. 每收集到一个信息后，进行简要确认
6. 所有信息收集完成后，进行总结并感谢患者

请用中文进行对话，保持专业但亲切。"""

        return system_prompt

    def parse_response(self, field_name: str, response: str) -> Any:
        """解析LLM响应"""
        try:
            if field_name in ['6个月前体重', '1个月前体重', '3个月前体重']:
                return self._parse_weight_response(response)

            elif field_name == '进食减少比例':
                return self._parse_intake_reduction_response(response)

            elif field_name == '饮食性状':
                return self._parse_diet_consistency_response(response)

            elif field_name == '体重趋势':
                return self._parse_weight_trend_response(response)

            elif field_name == '疼痛部位':
                return self._parse_pain_location_response(response)

            elif field_name == '症状持续时间':
                return self._parse_duration_response(response)

            else:
                return response.strip()

        except Exception as e:
            logger.error(f"解析响应失败: {e}, field={field_name}, response={response}")
            return None

    def _parse_weight_response(self, response: str) -> Optional[float]:
        """解析体重响应"""
        import re

        # 提取数字
        numbers = re.findall(r'\d+\.?\d*', response)
        if not numbers:
            return None

        weight = float(numbers[0])

        # 检查单位并转换
        if '斤' in response:
            weight = weight / 2  # 斤转公斤

        # 合理性检查
        if 20 <= weight <= 200:
            return round(weight, 1)

        return None

    def _parse_intake_reduction_response(self, response: str) -> Optional[str]:
        """解析进食减少比例响应"""
        response_lower = response.lower()

        if '四分之一' in response_lower or '25%' in response or '25-50%' in response:
            return '25-50%'
        elif '一半' in response_lower or '50%' in response or '50-75%' in response:
            return '50-75%'
        elif '四分之三' in response_lower or '75%' in response or '75-100%' in response:
            return '75-100%'
        elif '没怎么吃' in response_lower or '基本没吃' in response_lower:
            return '75-100%'
        elif '没减少' in response_lower or '正常' in response_lower:
            return 'none'

        return None

    def _parse_diet_consistency_response(self, response: str) -> Optional[str]:
        """解析饮食性状响应"""
        response_lower = response.lower()

        if '普通' in response_lower and '量少' in response_lower:
            return 'suboptimal_solid'
        elif '软食' in response_lower or '半流食' in response_lower:
            return 'suboptimal_solid'
        elif '流质' in response_lower or '粥' in response_lower or '汤' in response_lower:
            return 'full_liquid'
        elif '没怎么吃' in response_lower or '基本没吃' in response_lower:
            return 'starvation'
        elif '正常' in response_lower:
            return 'normal'

        return None

    def _parse_weight_trend_response(self, response: str) -> Optional[str]:
        """解析体重趋势响应"""
        response_lower = response.lower()

        if '下降' in response_lower:
            return 'decrease'
        elif '增加' in response_lower or '上升' in response_lower:
            return 'increase'
        elif '没变' in response_lower or '稳定' in response_lower:
            return 'stable'

        return None

    def _parse_pain_location_response(self, response: str) -> str:
        """解析疼痛部位响应"""
        # 常见疼痛部位
        common_locations = ['头部', '颈部', '胸部', '腹部', '背部',
                            '腰部', '关节', '四肢', '全身']

        response_lower = response.lower()

        for location in common_locations:
            if location in response_lower:
                return location

        # 如果没有匹配到常见部位，返回原文本（截断）
        return response[:50]

    def _parse_duration_response(self, response: str) -> Optional[int]:
        """解析持续时间响应（转换为周数）"""
        import re

        response_lower = response.lower()

        # 提取数字
        numbers = re.findall(r'\d+', response)
        if not numbers:
            return None

        duration = int(numbers[0])

        # 根据单位转换
        if '天' in response_lower:
            weeks = duration / 7
        elif '月' in response_lower:
            weeks = duration * 4
        elif '年' in response_lower:
            weeks = duration * 52
        else:
            weeks = duration  # 默认为周

        return max(1, int(weeks))