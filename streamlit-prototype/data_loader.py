import json
import os
import pickle

# === 配置路径 ===
# 原始 JSON 数据文件
SOURCE_JSON = "preprocessed_for_ollama_final.json"
# 处理后的二进制缓存文件 (程序会自动生成这个文件)
CACHE_FILE = "extracted_data_cache.pkl"


def load_data(force_refresh=False):
    """
    加载数据函数。
    逻辑：优先读取 .pkl 缓存；如果没有缓存或指定强制刷新，则读取 JSON 并生成缓存。

    :param force_refresh: 布尔值，如果为 True，则忽略缓存强制重新解析 JSON。
    :return: 包含所有病历文本的列表 List[str]
    """

    # --- 1. 尝试读取缓存 ---
    if os.path.exists(CACHE_FILE) and not force_refresh:
        print(f"⚡ [系统] 检测到缓存文件 '{CACHE_FILE}'，正在快速加载...")
        try:
            with open(CACHE_FILE, 'rb') as f:
                texts = pickle.load(f)
            print(f"✅ [成功] 缓存加载完毕！共获取 {len(texts)} 条数据。")
            return texts
        except Exception as e:
            print(f"⚠️ [警告] 缓存文件损坏 ({e})，将重新解析原始 JSON。")
            # 如果缓存坏了，不返回，继续向下执行读取 JSON 的逻辑

    # --- 2. 读取原始 JSON ---
    print(f"🔄 [系统] 正在读取原始文件 '{SOURCE_JSON}' ...")
    try:
        with open(SOURCE_JSON, 'r', encoding='utf-8') as f:
            data = json.load(f)

        texts = []
        # 解析逻辑：遍历 patient -> records -> content
        for patient in data:
            records = patient.get('records', [])
            for record in records:
                content = record.get('content', '')
                # 只有非空的内容才添加
                if content and isinstance(content, str):
                    texts.append(content)

        if not texts:
            print("❌ [错误] JSON 文件读取成功，但未提取到有效内容，请检查数据结构。")
            return []

        # --- 3. 生成缓存文件 ---
        print(f"💾 [系统] 正在创建缓存文件 '{CACHE_FILE}' ...")
        try:
            with open(CACHE_FILE, 'wb') as f:
                pickle.dump(texts, f)
            print("✅ [成功] 缓存已保存，下次运行将实现秒开。")
        except Exception as e:
            print(f"⚠️ [警告] 缓存写入失败: {e} (不影响本次运行)")

        print(f"✅ [完成] 数据准备就绪，共 {len(texts)} 条。")
        return texts

    except FileNotFoundError:
        print(f"❌ [错误] 找不到源文件 '{SOURCE_JSON}'。请确保文件在当前目录下。")
        return []
    except json.JSONDecodeError:
        print(f"❌ [错误] '{SOURCE_JSON}' 不是有效的 JSON 格式。")
        return []


# --- 单元测试 ---
if __name__ == "__main__":
    # 直接运行此文件测试效果
    print("--- 第一次运行 (应该读取 JSON) ---")
    data1 = load_data()

    print("\n--- 第二次运行 (应该读取 Cache) ---")
    data2 = load_data()

    # 打印一条数据看看样子
    if data2:
        print(f"\n数据示例 (前100字):\n{data2[0][:100]}...")