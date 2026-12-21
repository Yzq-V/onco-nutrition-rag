#llm交互，双层大模型架构
import json
from openai import OpenAI
from logger_module import get_logger

log = get_logger("LLM_Engine")


class IntegratedProcessor:
    def __init__(self, api_key: str):
        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com"
        )
        self.model = "deepseek-chat"
        log.audit("SYS", "LLM 处理器初始化成功 (双层架构 + 约束注入)")

    # =========================================================================
    # Layer 1: 数据提取层 (The Analyst)
    # 职责：冷酷、逻辑严密，将自然语言转化为符合数据库约束的 JSON
    # =========================================================================
    def analyze_data(self, user_input: str, target_field: str, field_desc: str, field_req: str, history_context: str = ""):
        """
        [Layer 1] 数据提取 (已修复上下文功能)
        :param user_input: 用户原始回答
        :param target_field: 目标字段名
        :param field_desc: 字段含义 (来自 _DESC)
        :param field_req:  格式约束 (来自 _REQ)
        :param history_context: [新增] 传入最近几轮对话背景，用于指代消除
        :return: JSON {"extraction_status": "...", "extracted_data": {...}}
        """

        system_prompt = f"""
        # Role
        你是一个严谨的医疗数据提取引擎。你的任务是将用户的自然语言转换为符合数据库约束的结构化数据。

        # Context (对话历史背景)
        {history_context if history_context else "无"}

        # Goal
        结合上下文，提取字段【{target_field}】的值。

        # Definition
        - 含义: {field_desc}
        - **格式约束 (必须严格遵守)**: {field_req}

        # Extraction Rules
        1. **精确映射**: 如果格式约束是 Enum (如 "0=否, 1=是")，你提取的值必须是整数 0 或 1，绝对不能输出 "是"、"true" 或 "Yes"。
        2. **指代消除 (关键)**: 
           - 如果用户回答 "是"、"对"、"没错"、"就是这个"，请检查上下文背景。
           - 如果 AI 在上一轮提问中提到了某个具体数值或选项，且用户此时确认，请提取该对应值。
        3. **默认推断**: 如果用户回答具有"无变化"、"正常"、"不知道"、"没有"等含义，请根据字段含义推断默认值（通常是 0 或 False）。
           - 例如：问"体重有非自主下降吗？"，答"没觉得瘦"，则提取为 0。
        4. **放弃/跳过识别**: 
           - 如果用户明确表示 **"不知道"、"不记得了"、"没测过"、"遗忘了"等含义**。
           - 或者用户表示无法提供该信息。
           - 请返回 extraction_status = "skip" (注意不是 "none")。
        5. **数值处理**: 提取纯数字。例如 "一百斤" -> 50 (kg)。
        6. **无关处理**: 如果用户完全没回答相关内容，extraction_status = "none"。
        7. **多分支识别**: 
           - 对于体重趋势：如果用户说“重了”、“胖了”，提取为 2。
           - 对于饭量类型：如果用户说“胃口变好了”、“吃得比以前多”，提取为 1。
        8. 语义兼容: 
           - 对于二选一字段 (0=否, 1=是)，用户说 "不是"、"没这回事"、"没有"等语义必须果断提取为 0。
           - 用户说 "是"、"对的"、"没错" 等语义必须果断提取为 1。
           - 不要因为缺少单位 (如 "69" 而非 "69kg") 就返回 none，只要数值在合理临床范围内且上下文匹配，就判定为 complete。

        # Output Schema (JSON Only)
        {{
            "extraction_status": "complete" | "skip"| "none",
            "extracted_data": {{ "{target_field}": value }},
            "reasoning": "结合上下文背景的简短推断理由"
        }}
        """

        try:
            log.audit("LLM_L1", f"分析开始 | Target: {target_field} | Input: {user_input}")

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"用户当前回答: {user_input}"}
                ],
                response_format={'type': 'json_object'},
                temperature=0.2  # 低温度，确保绝对遵循 Enum 映射
            )

            result_json = json.loads(response.choices[0].message.content)

            # 安全检查：确保提取的数据非空
            if result_json.get("extraction_status") == "complete" and not result_json.get("extracted_data"):
                result_json["extraction_status"] = "none"

            log.audit("LLM_L1", "分析结果", result_json)
            return result_json

        except Exception as e:
            log.error("LLM_L1", "分析失败", e)
            return {"extraction_status": "none", "extracted_data": {}}

    # =========================================================================
    # Layer 2: 对话生成层 (The Speaker)
    # 职责：温暖、高情商，根据 Controller 指令生成引导语
    # =========================================================================
    def generate_reply(self, user_context: str, system_instruction: str):
        """
        [Layer 2] 对话生成
        :param user_context: 上下文背景 (用户刚才说了啥，或者做了啥操作)
        :param system_instruction: 控制器下达的具体指令
        :return: 纯文本回复
        """

        system_prompt = f"""
        # Role
        你是一位专业、温柔、耐心的营养师助理。
        你正在通过语音与病床上的患者交流。

        # Context
        用户当前状态/操作: "{user_context}"
        **系统指令 (必须执行)**: {system_instruction}

        # Generation Rules
        1. **执行指令**: 
           - 如果指令要求"引导填写卡片"，请明确提示用户看向屏幕并操作，不要口头提问卡片里的内容。
           - 如果指令要求"追问"，请用温柔的口语提问。
           - 如果指令要求"结束"，请礼貌道别。
        2. **口语化**: 像真人一样自然，使用连接词（"好的"、"明白"、"那..."）。
        3. **简洁**: 回复控制在 40 字以内。
        4. **格式**: 直接输出纯文本，不要包含 Markdown 或 JSON。
        """

        try:
            log.audit("LLM_L2", f"生成回复 | Instr: {system_instruction}")

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt}
                ],
                temperature=0.7  # 较高温度，让语气更自然
            )

            reply_text = response.choices[0].message.content.strip()
            log.audit("LLM_L2", "回复内容", reply_text)
            return reply_text

        except Exception as e:
            log.error("LLM_L2", "生成失败", e)
            return "抱歉，刚才信号不太好，请您看下屏幕上的提示。"

    # =========================================================================
    # Helper: 总结生成 (保留功能)
    # =========================================================================
    def generate_summary(self, history: list):
        """
        生成最终评估摘要
        """
        prompt = "请用 150 字以内总结该患者的主观叙述，只保留核心临床信息（体重变化、进食情况、主要症状、活动能力），剔除寒暄。"
        try:
            messages = [{"role": "system", "content": prompt}]
            for log_entry in history:
                content = log_entry.content if hasattr(log_entry, 'content') else log_entry.get('content', '')
                sender = log_entry.sender if hasattr(log_entry, 'sender') else log_entry.get('sender', 'user')

                role = "user" if sender == "user" else "assistant"
                messages.append({"role": role, "content": content})

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.3
            )
            return response.choices[0].message.content
        except Exception as e:
            log.error("SYS", "生成总结失败", e)
            return "无法生成总结。"