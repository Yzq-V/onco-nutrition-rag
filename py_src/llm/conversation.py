"""
对话管理器 - 管理与大模型的对话流程
"""
import logging
import json
from typing import Dict, Any, List, Optional
import requests

from ..utils.logger import get_logger
from ..utils.config_loader import get_config
from .prompt_engine import PromptEngine

logger = get_logger(__name__)


class ConversationManager:
    """对话管理器"""

    def __init__(self, assessment_id: int, session_id: str,
                 patient_data: Dict[str, Any], target_fields: List[str]):
        """
        初始化对话管理器

        Args:
            assessment_id: 评估ID
            session_id: 会话ID
            patient_data: 患者数据
            target_fields: 目标字段列表
        """
        self.assessment_id = assessment_id
        self.session_id = session_id
        self.patient_data = patient_data
        self.target_fields = target_fields

        self.config = get_config()
        self.prompt_engine = PromptEngine()

        # 对话状态
        self.conversation_context = None
        self.conversation_history = []
        self.extracted_data = {}
        self.current_field_index = 0
        self.is_complete = False

        # DeepSeek API配置
        self.api_key = self.config.get('deepseek', {}).get('api_key', '')
        self.api_url = self.config.get('deepseek', {}).get('api_url',
                                                           'https://api.deepseek.com/v1/chat/completions')
        self.model = self.config.get('deepseek', {}).get('model', 'deepseek-chat')

        # 初始化对话
        self._initialize_conversation()

    def _initialize_conversation(self):
        """初始化对话"""
        try:
            # 创建对话上下文
            self.conversation_context = self.prompt_engine.create_conversation_context(
                self.patient_data, self.target_fields
            )

            # 生成系统提示
            system_prompt = self.prompt_engine.generate_system_prompt(self.conversation_context)

            # 初始化对话历史
            self.conversation_history = [
                {"role": "system", "content": system_prompt}
            ]

            logger.info(f"对话初始化完成: assessment_id={self.assessment_id}, "
                        f"target_fields={len(self.target_fields)}")

        except Exception as e:
            logger.error(f"初始化对话失败: {e}")
            raise

    def start_conversation(self) -> Optional[str]:
        """开始对话"""
        try:
            if not self.target_fields:
                logger.warning("没有目标字段，无需对话")
                self.is_complete = True
                return None

            # 获取开场白
            patient_name = self.patient_data.get('name')
            opening_prompt = self.prompt_engine.get_opening_prompt(patient_name)

            # 添加到历史记录
            self.conversation_history.append({
                "role": "assistant",
                "content": opening_prompt
            })

            # 获取第一个问题的提示
            first_field = self.target_fields[0]
            first_prompt = self._get_field_prompt(first_field)

            # 组合消息
            message = f"{opening_prompt}\n\n{first_prompt}"

            # 更新历史记录
            self.conversation_history.append({
                "role": "assistant",
                "content": message
            })

            logger.info(f"对话开始: 第一个字段={first_field}")

            return message

        except Exception as e:
            logger.error(f"开始对话失败: {e}")
            return None

    def send_message(self, user_message: str) -> Optional[str]:
        """发送消息并获取响应"""
        try:
            # 添加到历史记录
            self.conversation_history.append({
                "role": "user",
                "content": user_message
            })

            # 处理用户消息
            self._process_user_response(user_message)

            # 检查是否完成
            if self.is_complete:
                return self._generate_completion_message()

            # 获取下一个问题
            next_prompt = self._get_next_question()
            if not next_prompt:
                self.is_complete = True
                return self._generate_completion_message()

            # 添加到历史记录
            self.conversation_history.append({
                "role": "assistant",
                "content": next_prompt
            })

            return next_prompt

        except Exception as e:
            logger.error(f"处理消息失败: {e}")
            return None

    def _process_user_response(self, user_message: str):
        """处理用户响应"""
        try:
            if self.current_field_index >= len(self.target_fields):
                return

            current_field = self.target_fields[self.current_field_index]

            # 解析响应
            parsed_value = self.prompt_engine.parse_response(current_field, user_message)

            if parsed_value is not None:
                # 保存提取的数据
                self._save_extracted_data(current_field, parsed_value)

                # 确认信息
                confirmation = self._generate_confirmation(current_field, parsed_value)
                if confirmation:
                    self.conversation_history.append({
                        "role": "assistant",
                        "content": confirmation
                    })

                # 移动到下一个字段
                self.current_field_index += 1

                logger.debug(f"字段提取成功: {current_field} = {parsed_value}")
            else:
                # 解析失败，重新询问
                logger.warning(f"字段解析失败: {current_field}")

        except Exception as e:
            logger.error(f"处理用户响应失败: {e}")

    def _save_extracted_data(self, field_name: str, value: Any):
        """保存提取的数据"""
        # 映射字段名到数据库字段名
        field_mapping = {
            '6个月前体重': 'weight_6_months_ago_kg',
            '1个月前体重': 'weight_1_month_ago_kg',
            '3个月前体重': 'weight_3_months_ago_kg',
            '进食减少比例': 'intake_reduction_ratio',
            '饮食性状': 'diet_consistency',
            '体重趋势': 'weight_change_2w_trend',
            '疼痛部位': 'pain_location',
            '症状持续时间': 'symptom_duration_weeks'
        }

        db_field = field_mapping.get(field_name, field_name)
        self.extracted_data[db_field] = value

        # 更新上下文
        self.conversation_context['extracted_data'][db_field] = value

    def _get_field_prompt(self, field_name: str) -> str:
        """获取字段询问提示"""
        context = {
            'current_weight': self.patient_data.get('weight_current_kg')
        }

        return self.prompt_engine.get_field_specific_prompt(field_name, context)

    def _get_next_question(self) -> Optional[str]:
        """获取下一个问题"""
        try:
            if self.current_field_index >= len(self.target_fields):
                return None

            next_field = self.target_fields[self.current_field_index]
            prompt = self._get_field_prompt(next_field)

            return prompt

        except Exception as e:
            logger.error(f"获取下一个问题失败: {e}")
            return None

    def _generate_confirmation(self, field_name: str, value: Any) -> Optional[str]:
        """生成确认信息"""
        try:
            # 创建摘要
            if isinstance(value, (int, float)):
                summary = f"{field_name}: {value}"
            else:
                summary = f"{field_name}: {value}"

            # 生成确认提示
            return self.prompt_engine.get_confirmation_prompt(summary)

        except Exception as e:
            logger.error(f"生成确认信息失败: {e}")
            return None

    def _generate_completion_message(self) -> str:
        """生成完成消息"""
        try:
            # 创建数据摘要
            summary_items = []
            for field, value in self.extracted_data.items():
                summary_items.append(f"{field}: {value}")

            summary = "\n".join(summary_items)

            # 生成感谢消息
            thanks_message = self.prompt_engine.get_thanks_prompt(summary)

            # 标记完成
            self.is_complete = True

            logger.info(f"对话完成: 提取了{len(self.extracted_data)}个字段")

            return thanks_message

        except Exception as e:
            logger.error(f"生成完成消息失败: {e}")
            return "对话完成，感谢您的配合！"

    def call_deepseek_api(self, messages: List[Dict[str, str]]) -> Optional[str]:
        """调用DeepSeek API"""
        try:
            if not self.api_key:
                logger.error("DeepSeek API密钥未配置")
                return None

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 1000,
                "stream": False
            }

            response = requests.post(self.api_url, headers=headers, json=data, timeout=30)
            response.raise_for_status()

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            return content

        except requests.exceptions.RequestException as e:
            logger.error(f"DeepSeek API调用失败: {e}")
            return None
        except (KeyError, IndexError) as e:
            logger.error(f"解析DeepSeek响应失败: {e}")
            return None

    def is_data_extraction_complete(self) -> bool:
        """检查数据提取是否完成"""
        return self.is_complete

    def get_extracted_data(self) -> Dict[str, Any]:
        """获取提取的数据"""
        return self.extracted_data

    def get_conversation_summary(self) -> Dict[str, Any]:
        """获取对话摘要"""
        return {
            'assessment_id': self.assessment_id,
            'session_id': self.session_id,
            'target_fields': self.target_fields,
            'extracted_fields': list(self.extracted_data.keys()),
            'is_complete': self.is_complete,
            'conversation_length': len(self.conversation_history)
        }

    def get_missing_fields(self) -> List[str]:
        """获取仍然缺失的字段"""
        if self.is_complete:
            return []

        missing = []
        for i in range(self.current_field_index, len(self.target_fields)):
            field = self.target_fields[i]
            db_field = self._map_field_name(field)
            if db_field not in self.extracted_data:
                missing.append(field)

        return missing

    def _map_field_name(self, field_name: str) -> str:
        """映射字段名"""
        mapping = {
            '6个月前体重': 'weight_6_months_ago_kg',
            '1个月前体重': 'weight_1_month_ago_kg',
            '3个月前体重': 'weight_3_months_ago_kg',
            '进食减少比例': 'intake_reduction_ratio',
            '饮食性状': 'diet_consistency',
            '体重趋势': 'weight_change_2w_trend',
            '疼痛部位': 'pain_location',
            '症状持续时间': 'symptom_duration_weeks'
        }

        return mapping.get(field_name, field_name)