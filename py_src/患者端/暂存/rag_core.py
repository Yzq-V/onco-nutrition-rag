import os
import json
import faiss
import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from logger_module import get_logger  # 复用你的日志模块


class KnowledgeBaseManager:
    def __init__(self, embedding_path, index_path="vector_store/malnutrition.index",
                 data_path="vector_store/data.json"):
        self.logger = get_logger("RAG_Manager")
        self.embedding_path = embedding_path
        self.index_path = index_path
        self.data_path = data_path

        # 1. 加载 Embedding 模型 (M3E-base)
        self.logger.info(f"[RAG] 正在加载 Embedding 模型: {embedding_path} ...")
        # 自动检测设备
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.encoder = SentenceTransformer(embedding_path, device=device)
        self.dim = 768  # M3E-base 输出维度通常为 768

        # 2. 初始化或加载向量数据库
        self.metadata = []  # 用于存储原始文本/JSON，因为FAISS只存向量
        self.index = None
        self._load_vector_db()

    def _load_vector_db(self):
        """加载本地的FAISS索引和元数据"""
        if os.path.exists(self.index_path) and os.path.exists(self.data_path):
            self.logger.info("[RAG] 发现现有向量库，正在加载...")
            self.index = faiss.read_index(self.index_path)
            with open(self.data_path, 'r', encoding='utf-8') as f:
                self.metadata = json.load(f)
            self.logger.info(f"[RAG] 加载完成，当前库容量: {self.index.ntotal}")
        else:
            self.logger.info("[RAG] 未发现向量库，初始化空索引...")
            # 使用内积(IP)或L2距离，M3E推荐使用余弦相似度（归一化后用IP）
            self.index = faiss.IndexFlatIP(self.dim)
            self.metadata = []

            # 确保目录存在
            os.makedirs(os.path.dirname(self.index_path), exist_ok=True)

    def _save_vector_db(self):
        """持久化保存索引和数据"""
        faiss.write_index(self.index, self.index_path)
        with open(self.data_path, 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)
        self.logger.info("[RAG] 向量库已保存到磁盘")

    def add_record(self, record_json):
        """
        动态添加新病例到向量库
        :param record_json: 患者的结构化JSON数据
        """
        # 1. 文本化：将JSON转为利于语义检索的字符串
        # 重点提取：诊断、主诉、生化指标等
        text_content = self._json_to_semantic_string(record_json)

        # 2. 向量化
        vector = self.encoder.encode([text_content])
        faiss.normalize_L2(vector)  # M3E 归一化处理

        # 3. 存入 FAISS
        self.index.add(vector)

        # 4. 存入元数据 (保留完整JSON以便回溯)
        self.metadata.append({
            "text": text_content,
            "raw_data": record_json,
            "timestamp": str(np.datetime64('now'))
        })

        # 5. 立即落盘保存
        self._save_vector_db()

    def search_relevant_cases(self, current_patient_json, top_k=3):
        """
        检索相似病例
        """
        if self.index.ntotal == 0:
            return []

        query_text = self._json_to_semantic_string(current_patient_json)
        query_vector = self.encoder.encode([query_text])
        faiss.normalize_L2(query_vector)

        # 搜索
        distances, indices = self.index.search(query_vector, top_k)

        results = []
        for i, idx in enumerate(indices[0]):
            if idx != -1:
                results.append({
                    "score": float(distances[0][i]),
                    "content": self.metadata[idx]
                })
        return results

    def _json_to_semantic_string(self, data):
        """
        辅助函数：将复杂的JSON扁平化为一段描述性文本，用于Embedding
        """
        # 这里需要根据你的具体JSON结构定制
        # 假设 data 结构包含 base_info 和 history
        base = data.get('base_info', {})
        history = data.get('history', [])

        summary = f"患者性别{base.get('gender')}，年龄{base.get('age')}。"
        for record in history:
            summary += f" {record.get('date', '')} 诊断详情：{record.get('profile', '')} 治疗方案：{record.get('strategy', '')}"

        return summary