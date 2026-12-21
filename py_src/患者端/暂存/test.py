import json
import os
import sys

# 确保能导入当前目录下的模块
sys.path.append(os.getcwd())

from rag_core import KnowledgeBaseManager


def archive_data(json_file_path, model_path):
    print(f"🚀 开始归档流程...")
    print(f"📂 数据源: {json_file_path}")
    print(f"🧠 模型路径: {model_path}")

    # 1. 检查文件是否存在
    if not os.path.exists(json_file_path):
        print(f"❌ 错误: 找不到数据文件 {json_file_path}")
        return

    if not os.path.exists(model_path):
        print(f"❌ 错误: 找不到模型路径 {model_path}，请确认路径正确")
        return

    # 2. 初始化向量数据库管理器
    try:
        # 注意：这里会加载模型，可能需要一点时间
        kb = KnowledgeBaseManager(embedding_path=model_path)
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return

    # 3. 读取 JSON 数据
    with open(json_file_path, 'r', encoding='utf-8') as f:
        data_list = json.load(f)

    print(f"📊 发现 {len(data_list)} 条待归档记录")

    # 4. 遍历并转换数据结构
    success_count = 0
    for i, item in enumerate(data_list):
        try:
            # 构造符合 rag_core 预期的结构
            # 你的 json 是扁平的 gender/age，但 rag_core 似乎期待 base_info
            record_to_save = {
                "base_info": {
                    "gender": item.get("gender", "未知"),
                    "age": item.get("age", "未知"),
                    "patient_id_hash": item.get("patient_id_hash", "")
                },
                "history": item.get("history", [])
            }

            # 调用入库方法
            kb.add_record(record_to_save)
            print(f"  [+] 成功归档第 {i + 1} 条: 患者Hash {item.get('patient_id_hash', 'N/A')[:8]}...")
            success_count += 1

        except Exception as e:
            print(f"  [-] 第 {i + 1} 条归档失败: {e}")

    print("-" * 30)
    print(f"✅ 归档完成! 成功入库: {success_count}/{len(data_list)}")
    print(f"💾 向量库已更新至: {kb.index_path}")


if __name__ == "__main__":
    # 配置你的路径
    JSON_FILE = "sanitized_results_final.json"

    # 请确认这个路径是你本地 m3e-base 的真实路径
    # 如果路径不同，请修改这里
    MODEL_PATH = os.path.join("models", "embedding", "m3e-base")

    archive_data(JSON_FILE, MODEL_PATH)