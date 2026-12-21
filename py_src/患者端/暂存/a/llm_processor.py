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
        log.audit("SYS", "LLM 处理器初始化成功 (双核模式)")

    def process_turn(self, history: list, raw_missing_keys: list, current_target: str):
        """
        双核处理逻辑：先分析(Analyze)，后表达(Speak)
        """
        # =================================================
        # 第一步：分析 (The Analyst) - 专注数据提取与逻辑流转
        # =================================================

        # 1. 计算下一个目标 (保持之前的修复逻辑)
        next_target_key = current_target
        if raw_missing_keys:
            for key in raw_missing_keys:
                if key != current_target:
                    next_target_key = key
                    break

        # 2. 分析专用 Prompt (极简、冷酷、逻辑优先)
        analyze_prompt = f"""
        # Role
        你是一个医疗数据分析引擎。

        # Task
        1. 分析用户输入的最近一句话，提取关于字段【{current_target}】的信息。
        2. 你的任务仅仅是提取数据，不要生成任何对话。

        # Rules
        1. 如果是数值类型（如体重），提取纯数字。
        2. 如果是描述类型（如饮食习惯），提取摘要。
        3. 如果用户说“没变化/不知道/正常”，标记 extraction_status 为 'complete'，extracted_data 填 "无变化"。

        # Output Format (JSON Only)
        {{
            "extraction_status": "complete | none",
            "extracted_data": {{ "{current_target}": "提取值" }},
            "reasoning": "分析依据"
        }}
        """

        try:
            log.audit("LLM_REQ", f"Step 1: 分析意图 | Target: {current_target}")

            # 这里的 history 可以只包含用户最后一句，或者最近两句，减少干扰
            analyze_response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": analyze_prompt}] + history[-2:],
                response_format={'type': 'json_object'},
                temperature=0.1  # 极低温度，保证逻辑绝对准确
            )

            analyze_json = json.loads(analyze_response.choices[0].message.content)
            log.audit("LLM_RES", "Step 1: 分析结果", analyze_json)

        except Exception as e:
            log.error("LLM_REQ", "Step 1 分析失败", e)
            # 兜底
            analyze_json = {"extraction_status": "none", "extracted_data": {}}

        # =================================================
        # 第二步：表达 (The Speaker) - 专注情商与 TTS 优化
        # =================================================

        # 准备上下文给“表达者”
        # 我们告诉表达者：刚才发生了什么，现在数据提取情况如何，下一个任务是什么

        speak_prompt = f"""
        # Role
        你是一位温暖、专业的营养师助理。你正在通过语音与患者交流。

        # Context
        - 当前任务状态: {"数据已提取成功" if analyze_json.get("extraction_status") == "complete" else "尚未获得有效信息"}
        - 用户刚才说的话: "{history[-1]['content'] if history else ''}"
        - 下一步目标: 询问【{next_target_key}】。

        # Task
        请生成一句口语回复。

        # Rules (TTS Optimization)
        1. 如果任务状态是“成功”：先给出一个自然的反馈（如“好的，记下了”），然后顺滑过渡到【下一步目标】。
        2. 如果任务状态是“失败”：温柔地追问当前问题，或者换个方式问。
        3. 语气：像真人一样，使用连接词，禁止机械重复。
        4. 长度：40字以内。
        5. 输出：直接输出纯文本，不要JSON。
        """

        try:
            log.audit("LLM_REQ", f"Step 2: 生成回复 | Next: {next_target_key}")

            speak_response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": speak_prompt}],  # 这里不需要 history，Context 已经给了摘要
                temperature=0.7  # 较高温度，让说话更灵动
            )

            ai_text = speak_response.choices[0].message.content.strip()

        except Exception as e:
            ai_text = "抱歉，信号不太好，我们继续聊聊？"

        # =================================================
        # 第三步：组装结果 (Mock 原有接口格式)
        # =================================================
        # 为了不改动 controller，我们将两步的结果拼成 controller 期望的格式
        final_result = {
            "extraction_status": analyze_json.get("extraction_status", "none"),
            "extracted_data": analyze_json.get("extracted_data", {}),
            "ai_response": ai_text,
            "next_target_key": next_target_key
        }

        return final_result
    def generate_summary(self, history: list):
        """
        生成最终评估摘要
        """
        log.audit("SYS", "开始生成问诊总结")
        prompt = "请用 150 字以内总结该患者的主观叙述，只保留核心临床信息，剔除寒暄。"
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=history + [{"role": "user", "content": prompt}]
            )
            return response.choices[0].message.content
        except Exception as e:
            log.error("SYS", "生成总结失败", e)
            return "无法生成总结。"