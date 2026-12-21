import os
import re
import cv2
import json
import hashlib
import numpy as np
import time
import torch
import platform
from paddleocr import PaddleOCR
from openai import OpenAI
from json_repair import repair_json
from transformers import AutoModelForCausalLM, AutoTokenizer

# [修改点1] 参考 controll2.py，使用 get_logger
from logger_module import get_logger


# ==========================================
# 模块1：硬件与显卡管理
# ==========================================
class HardwareManager:
    def __init__(self):
        # [修改点2] 获取标准 logger 实例
        self.logger = get_logger("HardwareManager")
        self.device = "cpu"
        self.dtype = torch.float32
        self.use_gpu_for_ocr = False
        self._detect_hardware()

    def _detect_hardware(self):
        # [修改点3] 移除 .log("SYS", ...) 写法，改为标准的 .info(f"[SYS] ...")
        self.logger.info(f"[SYS] 正在探测硬件环境 (系统: {platform.system()})...")

        if torch.cuda.is_available():
            try:
                _ = torch.tensor([1.0], device="cuda")
                gpu_name = torch.cuda.get_device_name(0)
                self.logger.info(f"[SYS] ✅ 发现可用 GPU: {gpu_name}")
                self.device = "cuda"
                self.use_gpu_for_ocr = True

                # 开启 BF16 优化
                if torch.cuda.is_bf16_supported():
                    self.logger.info("[SYS] 🚀 显卡支持 BF16，本地脱敏将启用加速")
                    self.dtype = torch.bfloat16
                else:
                    self.dtype = torch.float32
            except Exception as e:
                # [修改点4] error 调用也改为标准格式
                self.logger.error(f"[SYS] ⚠️ GPU 异常: {e}，切回 CPU")
        else:
            self.device = "cpu"
            self.dtype = torch.float32

    def get_llm_config(self):
        return {"torch_dtype": self.dtype, "device": self.device}


# ==========================================
# 模块2：混合处理器主类
# ==========================================
class HybridMedicalProcessor:
    def __init__(self, api_key, base_url, deepseek_model="deepseek-chat"):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        # 获取 logger
        self.logger = get_logger("HybridProcessor")
        self.hw_config = HardwareManager()

        # 1. 初始化 OCR
        self.logger.info(f"[SYS] >>> [初始化] 加载 PaddleOCR (GPU: {self.hw_config.use_gpu_for_ocr})...")
        self.ocr = PaddleOCR(
            use_angle_cls=True, lang='ch', show_log=False,
            use_gpu=self.hw_config.use_gpu_for_ocr,
            enable_mkldnn=not self.hw_config.use_gpu_for_ocr
        )

        # 2. 初始化 本地模型
        self.tokenizer = None
        self.local_model = None
        local_model_path = os.path.join(self.base_dir, "models", "llm_sanitizer", "qwen-1.5b")

        if os.path.exists(local_model_path):
            self._load_local_sanitizer(local_model_path)
        else:
            self.logger.error(f"[SYS] ⚠️ 本地模型未找到: {local_model_path}，脱敏仅依赖正则")

        # 3. 初始化 远程 API
        self.logger.info(f"[SYS] >>> [初始化] 连接远程 API ({deepseek_model})...")
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.remote_model_name = deepseek_model

        self.logger.info("[SYS] >>> [初始化] 系统准备就绪。")

    def _load_local_sanitizer(self, model_path):
        config = self.hw_config.get_llm_config()
        self.logger.info(f"[SYS] 加载本地脱敏模型... (目标: {config['device']}, 精度: {config['torch_dtype']})")
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
            self.local_model = AutoModelForCausalLM.from_pretrained(
                model_path,
                torch_dtype=config['torch_dtype'],
                trust_remote_code=True,
                attn_implementation="eager"
            )
            self.local_model.to(config['device'])
            self.local_model.eval()
            self.logger.info("[SYS] ✅ 本地脱敏模型加载完毕")
        except Exception as e:
            self.logger.error(f"[SYS] ❌ 本地模型加载失败: {e}")

    # -----------------------
    # 步骤 1: 图像增强 & OCR
    # -----------------------
    def _enhance_image(self, img):
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)
            blurred = cv2.GaussianBlur(enhanced, (3, 3), 0)
            kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
            return cv2.filter2D(blurred, -1, kernel)
        except Exception:
            return img

    def _extract_text_ocr(self, img_path):
        try:
            img_data = np.fromfile(img_path, dtype=np.uint8)
            img = cv2.imdecode(img_data, cv2.IMREAD_COLOR)
            if img is None: return ""

            img = self._enhance_image(img)
            h, w = img.shape[:2]
            result = self.ocr.ocr(img, cls=True)

            lines = []
            if result and result[0]:
                for line in result[0]:
                    box, (text, conf) = line
                    y_center = sum([p[1] for p in box]) / 4
                    if y_center < h * 0.15 or y_center > h * 0.90:
                        if any(kw in text for kw in ['医院', '第', '页']): continue
                    lines.append(text)
            return "\n".join(lines)
        except Exception as e:
            self.logger.error(f"[SYS] OCR 错误 {os.path.basename(img_path)}: {e}")
            return ""

    # -----------------------
    # 步骤 2: 本地 LLM 脱敏
    # -----------------------
    def _run_local_sanitization(self, full_text):
        if not full_text: return ""
        self.logger.info("[LLM_L1] >>> 正在进行本地 AI 脱敏...")

        text = self._scrub_regex_first(full_text)

        if self.local_model:
            CHUNK_SIZE = 2000
            chunks = [text[i:i + CHUNK_SIZE] for i in range(0, len(text), CHUNK_SIZE)]
            all_sensitive = set()

            for i, chunk in enumerate(chunks):
                found = self._extract_sensitive_with_qwen(chunk)
                if found: all_sensitive.update(found)

            text = self._apply_mask(text, all_sensitive)

        return text

    def _scrub_regex_first(self, text):
        text = re.sub(r'(姓名|患者姓名)[:：\s]*[\u4e00-\u9fa5]{2,4}', r'\1:[姓名]', text)
        text = re.sub(r'(?m)^\s*\d{7,12}\s*$', '[病案号]', text)
        keywords = r"(病案号|住院号|ID号|No\.)"
        text = re.sub(fr"{keywords}[:：\s]*[a-zA-Z0-9]+", r"\1:[号码]", text)
        return text

    def _extract_sensitive_with_qwen(self, chunk_text):
        sys_prompt = "你是一个隐私清洗员。请从文本中提取：【人名】、【医院/机构名】、【纯数字编号】。严禁提取'姓名'、'性别'等标签词。结果只输出JSON列表。"
        example_input = "北京协和医院\n出院记录\n姓名:李四 性别:男\n1008611\n入院诊断: 高血压。"
        example_output = '["北京协和医院", "李四", "1008611"]'

        try:
            messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": example_input},
                {"role": "assistant", "content": example_output},
                {"role": "user", "content": chunk_text}
            ]
            text_input = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = self.tokenizer([text_input], return_tensors="pt").to(self.local_model.device)

            with torch.no_grad():
                generated_ids = self.local_model.generate(
                    **inputs,
                    max_new_tokens=512,
                    do_sample=True, temperature=0.1, top_p=0.9, repetition_penalty=1.05,
                    pad_token_id=self.tokenizer.eos_token_id
                )
            response = self.tokenizer.decode(generated_ids[0][len(inputs.input_ids[0]):], skip_special_tokens=True)
            return self._parse_local_json(response)
        except Exception:
            return []

    def _parse_local_json(self, json_str):
        try:
            json_str = json_str.replace("```json", "").replace("```", "").strip()
            start = json_str.find("[")
            end = json_str.rfind("]") + 1
            if start == -1 or end == 0: return []
            items = json.loads(json_str[start:end])
            return [str(x) for x in items if len(str(x)) > 1 and "[" not in str(x)]
        except:
            return []

    def _apply_mask(self, text, words):
        whitelist = {"姓名", "性别", "年龄", "科室", "床号", "入院", "出院", "诊断", "中医", "西医", "记录", "时间",
                     "描述", "方案"}
        sorted_words = sorted([w for w in words if w not in whitelist], key=len, reverse=True)
        for w in sorted_words:
            if w.isdigit():
                text = text.replace(w, "[号码]")
            elif "医院" in w or "大学" in w:
                text = text.replace(w, "[医院]")
            else:
                text = text.replace(w, "[姓名]")
        return text

    # -----------------------
    # 步骤 3: 文本分块
    # -----------------------
    def _split_records(self, full_text, min_chars=400):
        pattern = r'(\d{4}[\s\-/.~]{1,3}\d{1,2}[\s\-/.~]{1,3}\d{1,2}(?:\s+\d{1,2}[:：]\d{2})?)'
        full_text = full_text.replace('：', ':')
        parts = re.split(pattern, full_text)
        combined_blocks = []

        if len(parts) <= 1:
            chunk_size = 1500
            for i in range(0, len(full_text), chunk_size):
                combined_blocks.append({"date": "未识别日期", "content": full_text[i:i + chunk_size]})
            return combined_blocks

        temp_txt, last_time = "", "未知时间"
        for i in range(1, len(parts), 2):
            time_raw = parts[i].strip()
            content = parts[i + 1].strip()
            clean_date = re.sub(r'[\s\-/.~]+', '-', time_raw)
            temp_txt += f"[{time_raw}]\n{content}\n"
            if len(temp_txt) >= min_chars:
                combined_blocks.append({"date": clean_date, "content": temp_txt})
                temp_txt = ""
            last_time = clean_date
        if temp_txt:
            combined_blocks.append({"date": last_time, "content": temp_txt})
        return combined_blocks

    # -----------------------
    # 步骤 4: DeepSeek 分析
    # -----------------------
    def _analyze_with_deepseek(self, text, block_idx):
        system_prompt = """你是一名肿瘤科数据专家。将病历转化为JSON。
规则：1. 提取 gender, age。2. profile: 概括病情，禁止出现药物名。3. strategy: 治疗方案，须含药名剂量。"""

        for attempt in range(3):
            try:
                self.logger.info(f"[LLM_L2] DeepSeek 分析中 (块 {block_idx + 1}, 尝试 {attempt + 1})...")
                response = self.client.chat.completions.create(
                    model=self.remote_model_name,
                    messages=[{"role": "system", "content": system_prompt},
                              {"role": "user", "content": f"文本内容：\n{text[:12000]}"}],
                    response_format={'type': 'json_object'},
                    temperature=0.1, timeout=60
                )
                return json.loads(repair_json(response.choices[0].message.content))
            except Exception as e:
                self.logger.error(f"[LLM_L2] API 请求失败: {e}")
                time.sleep(2)
        return None

    # -----------------------
    # 主工作流
    # -----------------------
    def process_folder(self, folder_path):
        folder_name = os.path.basename(folder_path)
        # 生成匿名Hash
        patient_hash = hashlib.md5(folder_name.encode()).hexdigest()[:16]

        self.logger.info(f"[SYS] >>> [1/5] 开始处理患者任务 (Hash: {patient_hash})")

        if not os.path.exists(folder_path):
            self.logger.error("[SYS] 路径不存在")
            return {"error": "路径不存在"}

        # 1. 收集图片
        files = [os.path.join(folder_path, f) for f in os.listdir(folder_path)
                 if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp'))]
        files.sort(key=lambda x: [int(c) if c.isdigit() else c for c in re.split(r'(\d+)', x)])

        # 2. OCR 提取
        self.logger.info(f"[SYS] >>> [2/5] OCR 识别中 (共 {len(files)} 张)...")
        raw_text = ""
        for i, f in enumerate(files):
            raw_text += self._extract_text_ocr(f) + "\n"

        # 3. 本地脱敏
        sanitized_text = self._run_local_sanitization(raw_text)

        # 4. 逻辑分块
        self.logger.info("[SYS] >>> [4/5] 文本分块...")
        blocks = self._split_records(sanitized_text)
        self.logger.info(f"[SYS] 切分为 {len(blocks)} 个逻辑块")

        # 5. DeepSeek 分析
        self.logger.info("[LLM_L2] >>> [5/5] DeepSeek 结构化提取中...")
        history = []
        patient_base = {"gender": "未知", "age": "未知"}

        for i, block in enumerate(blocks):
            res = self._analyze_with_deepseek(block['content'], i)
            if res:
                if patient_base["gender"] == "未知":
                    patient_base["gender"] = res.get("gender", "未知")
                    patient_base["age"] = res.get("age", "未知")
                res['date'] = block['date']
                history.append(res)
            else:
                self.logger.error(f"[LLM_L2] 块 {i + 1} 提取失败")

        return {
            "patient_id_hash": patient_hash,
            "base_info": patient_base,
            "history": history
        }


# --- 运行示例 ---
if __name__ == "__main__":
    API_KEY = "YOUR_DEEPSEEK_API_KEY"
    BASE_URL = "https://api.deepseek.com"
    # 请修改为您的实际路径
    TARGET_DIR = r"D:\小楼外的窗台\第一次数据\向量数据库粗筛\病案[25008802][李计锁][2025-01-28]"

    processor = HybridMedicalProcessor(api_key=API_KEY, base_url=BASE_URL)
    result = processor.process_folder(TARGET_DIR)

    with open("hybrid_output.json", 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("\n[完成] 结果已保存。")