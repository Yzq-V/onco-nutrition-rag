import os

# === 🌟 核心修改1：开启 HuggingFace 国内镜像加速 🌟 ===
# 这行代码必须放在最前面！能把速度从 KB/s 提升到 MB/s
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

import chromadb
import uuid
from openai import OpenAI
from sentence_transformers import SentenceTransformer
from data_loader import load_data

# === ⚙️ 配置区域 ===
DB_PATH = "./chroma_db_deepseek"

# 1. 初始化 ChromaDB
client_chroma = chromadb.PersistentClient(path=DB_PATH)
collection = client_chroma.get_or_create_collection(name="nutrition_knowledge")

# 2. 初始化本地向量模型
# === 🌟 核心修改2：换成小模型 🌟 ===
# 原来是 'BAAI/bge-m3' (2.2GB)
# 现在换 'BAAI/bge-small-zh-v1.5' (仅 40MB左右，秒下！)
print("⚙️ 正在加载轻量级向量模型 (bge-small-zh)...")
embed_model = SentenceTransformer('BAAI/bge-small-zh-v1.5')


# === 🛠️ 核心功能函数 ===

def get_embedding(text):
    """
    使用本地 CPU 生成向量 (免费、快速、稳定)
    """
    try:
        # bge-small 的维度是 512 (bge-m3 是 1024)
        # 这里的 tolist() 是必须的，chromadb 只吃 list
        embedding = embed_model.encode(text, normalize_embeddings=True).tolist()
        return embedding
    except Exception as e:
        print(f"⚠️ 向量化出错: {e}")
        # bge-small-zh 的维度通常是 512
        return [0.0] * 512


def get_completion(prompt, api_key):
    """
    调用 DeepSeek 云端 API
    """
    if not api_key:
        return "❌ 请先在侧边栏输入 DeepSeek API Key！"

    client_deepseek = OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com"
    )

    try:
        response = client_deepseek.chat.completions.create(
            model="deepseek-reasoner",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            stream=False
        )

        msg = response.choices[0].message
        content = msg.content
        reasoning = getattr(msg, 'reasoning_content', None)

        if reasoning:
            return f"<think>\n{reasoning}\n</think>\n\n{content}"
        else:
            return content

    except Exception as e:
        return f"☁️ DeepSeek API 调用失败: {e}\n请检查 API Key 余额或网络连接。"


# === 🔌 暴露接口 ===

def build_knowledge_base():
    """构建知识库"""
    texts = load_data()
    if not texts: return "❌ 数据加载失败"

    # 小模型速度飞快，我们可以处理 100 条也没压力
    processing_texts = texts

    print(f"🚀 [Hybrid RAG] 开始构建，处理 {len(processing_texts)} 条数据...")

    try:
        client_chroma.delete_collection("nutrition_knowledge")
        global collection
        collection = client_chroma.get_or_create_collection(name="nutrition_knowledge")
    except:
        pass

    count = 0
    for text in processing_texts:
        if not text.strip(): continue
        count += 1

        # 简单的进度打印
        if count % 10 == 0:
            print(f"🔨 [进度 {count}] 正在向量化...")

        vector = get_embedding(text)

        collection.add(
            documents=[text],
            embeddings=[vector],
            ids=[str(uuid.uuid4())]
        )

    return f"✅ 知识库构建完成！已索引 {count} 条数据 (bge-small + ChromaDB)。"


def query_nutrition_system(query_text, api_key):
    """查询接口"""
    print(f"🔍 用户查询: {query_text}")

    # 1. 搜索
    query_vec = get_embedding(query_text)

    # 注意：n_results 不能超过数据库里的总条数
    try:
        results = collection.query(query_embeddings=[query_vec], n_results=3)
    except:
        # 如果数据太少，就全拿出来
        results = collection.query(query_embeddings=[query_vec], n_results=1)

    if not results['documents'] or not results['documents'][0]:
        return "⚠️ 知识库为空，请先构建知识库。"

    retrieved_docs = results['documents'][0]
    context_str = "\n\n".join(retrieved_docs)

    print(f"📖 检索到 {len(retrieved_docs)} 条参考资料")

    # 2. 提问
    final_prompt = f"""
    【背景知识】：
    {context_str}

    【用户问题】：
    {query_text}

    请根据背景知识，分析患者的营养状况，并给出具体的营养干预方案。
    """

    return get_completion(final_prompt, api_key)