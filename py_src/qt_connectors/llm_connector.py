"""
LLM对话连接器 - 处理大模型对话交互
"""
import logging
import json
import uuid
from typing import Dict, Any, List, Optional
from PySide6.QtCore import QObject, Signal, Slot, Property, QThread

from ..utils.logger import get_logger
from ..utils.config_loader import get_config
from ..core.assessment_flow import AssessmentFlow
from ..core.data_merge import DataMerger
from ..llm.prompt_engine import PromptEngine
from ..llm.conversation import ConversationManager
from db.db_utils import get_db

logger = get_logger(__name__)


class LLMWorker(QThread):
    """LLM工作线程"""

    responseReceived = Signal(str)  # 收到LLM响应
    conversationUpdated = Signal(dict)  # 对话更新
    errorOccurred = Signal(str)  # 发生错误

    def __init__(self, conversation_manager: ConversationManager):
        super().__init__()
        self.conversation_manager = conversation_manager
        self._stop_flag = False

    def run(self):
        """运行工作线程"""
        try:
            # 开始对话
            response = self.conversation_manager.start_conversation()
            if response:
                self.responseReceived.emit(response)

            # 等待停止信号
            while not self._stop_flag:
                self.msleep(100)

        except Exception as e:
            self.errorOccurred.emit(str(e))

    def stop(self):
        """停止工作线程"""
        self._stop_flag = True

    def send_message(self, message: str):
        """发送消息"""
        try:
            response = self.conversation_manager.send_message(message)
            if response:
                self.responseReceived.emit(response)

                # 检查是否完成数据提取
                if self.conversation_manager.is_data_extraction_complete():
                    data = self.conversation_manager.get_extracted_data()
                    self.conversationUpdated.emit(data)

        except Exception as e:
            self.errorOccurred.emit(str(e))


class LLMConnector(QObject):
    """LLM对话连接器"""

    # 信号定义
    conversationStarted = Signal(bool, str)  # (是否成功, 消息/会话ID)
    messageReceived = Signal(str)  # 收到消息
    dataExtracted = Signal(dict)  # 数据提取完成
    conversationEnded = Signal()  # 对话结束
    errorOccurred = Signal(str)  # 发生错误

    def __init__(self, parent=None):
        super().__init__(parent)
        self.assessment_flow = AssessmentFlow()
        self.data_merger = DataMerger()
        self.db = get_db()
        self.config = get_config()

        self.current_assessment_id = None
        self.current_session_id = None
        self.conversation_manager = None
        self.worker_thread = None

        # 对话状态
        self._is_conversation_active = False
        self._conversation_history = []
        self._extracted_data = {}

        # 初始化提示引擎
        self.prompt_engine = PromptEngine()

    @Slot(int)
    def setCurrentAssessment(self, assessment_id: int):
        """设置当前评估ID"""
        try:
            self.current_assessment_id = assessment_id
            logger.info(f"LLM设置当前评估: {assessment_id}")

            # 检查是否可以开始AI对话
            if self.assessment_flow.can_proceed_to_ai_interview(assessment_id):
                self._prepare_conversation()
            else:
                logger.warning(f"评估 {assessment_id} 尚未准备好进行AI对话")

        except Exception as e:
            logger.error(f"设置当前评估失败: {e}")

    def _prepare_conversation(self):
        """准备对话"""
        try:
            # 获取评估数据
            data = self.data_merger.merge_assessment_data(self.current_assessment_id)

            # 确定需要询问的字段
            missing_fields = self.data_merger.get_missing_fields(self.current_assessment_id)
            target_fields = missing_fields['ai_interview']

            if not target_fields:
                logger.info("没有需要AI询问的字段")
                return

            # 创建会话ID
            self.current_session_id = str(uuid.uuid4())

            # 初始化对话管理器
            self.conversation_manager = ConversationManager(
                assessment_id=self.current_assessment_id,
                session_id=self.current_session_id,
                patient_data=data,
                target_fields=target_fields
            )

            # 准备成功
            self.conversationStarted.emit(True, self.current_session_id)
            logger.info(f"对话准备完成: session_id={self.current_session_id}")

        except Exception as e:
            logger.error(f"准备对话失败: {e}")
            self.conversationStarted.emit(False, str(e))

    @Slot()
    def startConversation(self):
        """开始对话"""
        if not self.conversation_manager:
            self.errorOccurred.emit("对话管理器未初始化")
            return

        if self._is_conversation_active:
            self.errorOccurred.emit("对话已在进行中")
            return

        try:
            # 创建工作线程
            self.worker_thread = LLMWorker(self.conversation_manager)
            self.worker_thread.responseReceived.connect(self._on_response_received)
            self.worker_thread.conversationUpdated.connect(self._on_data_extracted)
            self.worker_thread.errorOccurred.connect(self._on_worker_error)

            # 启动线程
            self.worker_thread.start()
            self._is_conversation_active = True

            logger.info("对话线程启动")

        except Exception as e:
            logger.error(f"启动对话失败: {e}")
            self.errorOccurred.emit(str(e))

    @Slot(str)
    def sendMessage(self, message: str):
        """发送消息"""
        if not self._is_conversation_active or not self.worker_thread:
            self.errorOccurred.emit("对话未启动")
            return

        try:
            # 添加到历史记录
            self._conversation_history.append({
                'role': 'user',
                'content': message,
                'timestamp': self._get_timestamp()
            })

            # 发送到工作线程
            self.worker_thread.send_message(message)

            logger.debug(f"发送消息: {message}")

        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            self.errorOccurred.emit(str(e))

    @Slot()
    def endConversation(self):
        """结束对话"""
        try:
            if self.worker_thread:
                self.worker_thread.stop()
                self.worker_thread.wait()
                self.worker_thread = None

            self._is_conversation_active = False

            # 保存对话记录
            self._save_conversation_log()

            # 更新评估状态
            if self.current_assessment_id:
                self.assessment_flow.update_assessment_status(
                    self.current_assessment_id,
                    'ai_interview_done'
                )

            self.conversationEnded.emit()
            logger.info("对话结束")

        except Exception as e:
            logger.error(f"结束对话失败: {e}")

    def _on_response_received(self, response: str):
        """处理LLM响应"""
        try:
            # 添加到历史记录
            self._conversation_history.append({
                'role': 'assistant',
                'content': response,
                'timestamp': self._get_timestamp()
            })

            # 发送信号
            self.messageReceived.emit(response)

            logger.debug(f"收到响应: {response[:100]}...")

        except Exception as e:
            logger.error(f"处理响应失败: {e}")

    def _on_data_extracted(self, data: Dict[str, Any]):
        """处理提取的数据"""
        try:
            self._extracted_data = data

            # 保存到数据库
            self._save_extracted_data()

            # 发送信号
            self.dataExtracted.emit(data)

            logger.info(f"数据提取完成: {len(data)}个字段")

        except Exception as e:
            logger.error(f"处理提取数据失败: {e}")

    def _on_worker_error(self, error: str):
        """处理工作线程错误"""
        self.errorOccurred.emit(error)
        logger.error(f"工作线程错误: {error}")

    def _save_conversation_log(self):
        """保存对话记录"""
        if not self.current_assessment_id or not self.current_session_id:
            return

        try:
            # 生成摘要
            summary = f"提取了{len(self._extracted_data)}个字段的数据"

            # 转换历史记录为文本
            transcript = ""
            for item in self._conversation_history:
                role = "患者" if item['role'] == 'user' else "AI"
                transcript += f"[{item['timestamp']}] {role}: {item['content']}\n\n"

            # 保存到数据库
            self.db.log_conversation(
                assessment_id=self.current_assessment_id,
                session_uuid=self.current_session_id,
                summary=summary,
                transcript=transcript
            )

            logger.info("对话记录保存成功")

        except Exception as e:
            logger.error(f"保存对话记录失败: {e}")

    def _save_extracted_data(self):
        """保存提取的数据"""
        if not self.current_assessment_id or not self._extracted_data:
            return

        try:
            # 准备数据
            anthropometrics = {}
            dietary = {}
            symptoms = {}

            # 分类数据
            for field, value in self._extracted_data.items():
                if field in ['weight_1_month_ago_kg', 'weight_3_months_ago_kg',
                             'weight_6_months_ago_kg', 'weight_change_2w_trend']:
                    anthropometrics[field] = value
                elif field in ['intake_reduction_ratio', 'reduction_duration_weeks',
                               'diet_consistency']:
                    dietary[field] = value
                elif field in ['pain_location', 'symptom_duration_weeks']:
                    symptoms[field] = value

            # 保存到数据库
            success = self.assessment_flow.update_ai_interview_data(
                assessment_id=self.current_assessment_id,
                anthropometrics=anthropometrics,
                dietary=dietary,
                symptoms=symptoms
            )

            if success:
                logger.info("提取的数据保存成功")
            else:
                logger.error("提取的数据保存失败")

        except Exception as e:
            logger.error(f"保存提取数据失败: {e}")

    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        return datetime.now().strftime('%H:%M:%S')

    # 属性
    @Property(bool)
    def isConversationActive(self) -> bool:
        """获取对话是否活跃"""
        return self._is_conversation_active

    @Property(list)
    def conversationHistory(self) -> list:
        """获取对话历史"""
        return self._conversation_history

    @Property(dict)
    def extractedData(self) -> dict:
        """获取提取的数据"""
        return self._extracted_data

    # 其他方法
    @Slot(result=list)
    def getTargetFields(self) -> list:
        """获取目标字段"""
        if not self.current_assessment_id:
            return []

        try:
            missing = self.data_merger.get_missing_fields(self.current_assessment_id)
            return missing['ai_interview']
        except Exception as e:
            logger.error(f"获取目标字段失败: {e}")
            return []

    @Slot(result=bool)
    def canStartConversation(self) -> bool:
        """检查是否可以开始对话"""
        if not self.current_assessment_id:
            return False

        try:
            return self.assessment_flow.can_proceed_to_ai_interview(self.current_assessment_id)
        except Exception as e:
            logger.error(f"检查是否可以开始对话失败: {e}")
            return False

    @Slot(result=dict)
    def getConversationSummary(self) -> dict:
        """获取对话摘要"""
        return {
            'session_id': self.current_session_id,
            'is_active': self._is_conversation_active,
            'history_count': len(self._conversation_history),
            'extracted_count': len(self._extracted_data),
            'target_fields': self.getTargetFields()
        }