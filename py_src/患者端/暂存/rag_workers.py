# rag_workers.py
from PySide6.QtCore import QObject, Signal, QRunnable, Slot
import json
import traceback  # [新增]用于打印详细堆栈
from picture import HybridMedicalProcessor
from rag_core import KnowledgeBaseManager
from logger_module import get_logger  # [新增]引入日志模块

# 获取专用日志实例
worker_log = get_logger("WorkerThread")


# 定义信号类（QRunnable 无法直接定义信号）
class WorkerSignals(QObject):
    finished = Signal(dict)  # 任务完成，返回结果字典
    error = Signal(str)  # 发生错误
    progress = Signal(str)  # 进度提示


class ImageProcessWorker(QRunnable):
    """负责 OCR 和 结构化提取的后台任务"""

    def __init__(self, folder_path, processor: HybridMedicalProcessor):
        super().__init__()
        self.folder_path = folder_path
        self.processor = processor
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        worker_log.info(f"[Task] ImageProcessWorker 启动，目标路径: {self.folder_path}")
        try:
            self.signals.progress.emit("正在进行OCR识别与隐私脱敏...")

            worker_log.info("[Task] 开始调用 processor.process_folder ...")
            # 调用 picture.py 的核心逻辑
            result = self.processor.process_folder(self.folder_path)

            if "error" in result:
                worker_log.error("LLM_L1", f"处理逻辑返回错误: {result['error']}")
                self.signals.error.emit(result["error"])
            else:
                worker_log.info(f"[Task] 处理成功，获取到 {len(result.get('history', []))} 条历史记录")
                self.signals.finished.emit(result)

        except Exception as e:
            # [关键] 捕获并打印完整堆栈
            error_details = traceback.format_exc()
            worker_log.error("SYS", f"Worker 线程发生严重崩溃: {str(e)}\n{error_details}")
            self.signals.error.emit(f"处理异常: {str(e)}")


class RagSearchWorker(QRunnable):
    """负责 RAG 检索和建议生成的后台任务"""

    # [修改1] 增加 extra_context 参数，默认为空
    def __init__(self, patient_data, kb_manager, client, model_name, extra_context=""):
        super().__init__()
        self.patient_data = patient_data
        self.kb_manager = kb_manager
        self.client = client
        self.model_name = model_name
        self.extra_context = extra_context  # <--- 保存传进来的数据库文本
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        worker_log.info("[Task] RagSearchWorker 启动...")
        try:
            self.signals.progress.emit("正在检索历史相似病例...")

            # 1. 检索 (用 OCR 识别到的病历文本去搜)
            similar_cases = self.kb_manager.search_relevant_cases(self.patient_data, top_k=3)
            worker_log.info(f"[Task] 检索完成，找到 {len(similar_cases)} 个参考")

            # 2. 构造参考病例字符串
            ref_str = ""
            for i, case in enumerate(similar_cases):
                raw = case['content']['raw_data']
                # 尝试提取治疗方案
                strategy = "无详细记录"
                if 'history' in raw and len(raw['history']) > 0:
                    strategy = raw['history'][0].get('strategy', '')
                ref_str += f"\n>>> [参考病例 {i + 1} (相似度 {case['score']:.2f})]:\n方案参考：{strategy}\n"

            # 3. [核心修改] 构造 Prompt：把数据库数据放在最显眼的位置
            system_prompt = """你是一名临床营养科专家。请根据【当前患者实测数据】和【OCR病历详情】，参考【历史病例】，给出一份诊疗建议。

            输出要求：
            1. 必须优先基于【实测数据】(如白蛋白、BMI) 进行评估。
            2. 给出的建议必须包含：营养诊断、能量/蛋白质目标、具体饮食/肠内营养建议、监测指标。
            3. 语气专业、简洁。"""

            user_prompt = f"""
            {self.extra_context}  <-- 这里就是你刚才从数据库读出来的那些“实打实”的指标

            【OCR识别的病历详情 (辅助参考)】
            {json.dumps(self.patient_data, ensure_ascii=False)}

            【历史相似病例经验 (参考方案)】
            {ref_str}

            请生成该患者的诊疗方案：
            """

            # 4. LLM 生成
            self.signals.progress.emit("正在生成AI诊疗建议...")

            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "system", "content": system_prompt},
                          {"role": "user", "content": user_prompt}],
                temperature=0.4
            )
            advice = response.choices[0].message.content

            self.signals.finished.emit({
                "advice": advice,
                "similar_cases": similar_cases
            })

        except Exception as e:
            import traceback
            worker_log.error("SYS", f"RAG 崩溃: {traceback.format_exc()}")
            self.signals.error.emit(f"RAG分析失败: {str(e)}")