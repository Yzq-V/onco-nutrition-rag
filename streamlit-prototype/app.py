import streamlit as st
import time
from rag_engine import query_nutrition_system, build_knowledge_base

st.set_page_config(page_title="肿瘤营养干预 AI 系统 (Cloud)", page_icon="☁️", layout="wide")

# === 侧边栏 ===
with st.sidebar:
    st.title("☁️ DeepSeek Cloud 版")
    st.info("架构：Cloud LLM + Local Embedding")

    # 🌟 增加 API Key 输入框 🌟
    api_key = st.text_input("请输入 DeepSeek API Key:", type="password", placeholder="sk-...")
    if not api_key:
        st.warning("请先输入 API Key 才能使用！")

    st.markdown("---")
    st.markdown("### 📚 知识库管理")
    if st.button("🔄 重建/更新知识库", type="primary"):
        with st.status("正在本地构建向量库...", expanded=True) as status:
            st.write("正在调用本地 CPU 进行向量化 (BGE-M3)...")
            msg = build_knowledge_base()
            status.update(label="构建完成", state="complete", expanded=False)
        st.success(msg)

# === 主界面 ===
st.title("🏥 肿瘤营养风险评估与干预系统")
st.markdown("**Tumor Nutrition Risk Assessment & Intervention System**")

# 左右分栏
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("📋 患者病历录入")
    default_text = """患者男性，67岁，胃癌术后3个月。
近期体重下降5kg，BMI 18.2。
主诉：进食后腹胀，每日进食量仅为平时的1/3。
生化检查：白蛋白 28g/L，前白蛋白 160mg/L。
既往史：2型糖尿病，血糖控制不佳。"""
    user_input = st.text_area("请输入病历信息：", value=default_text, height=200)

with col2:
    st.subheader("🩺 AI 诊疗分析 (DeepSeek-R1)")

    if st.button("生成营养干预方案 🚀", use_container_width=True):
        if not api_key:
            st.error("❌ 请在左侧侧边栏输入 DeepSeek API Key")
        elif not user_input:
            st.warning("请先输入病历内容")
        else:
            with st.spinner("DeepSeek-R1 正在云端深度思考..."):
                start_time = time.time()
                # 传入 api_key
                response = query_nutrition_system(user_input, api_key)
                end_time = time.time()

            # === 解析思考过程 ===
            thought_content = ""
            answer_content = response

            if "<think>" in response:
                # 尝试解析
                try:
                    parts = response.split("</think>")
                    if len(parts) > 1:
                        thought_content = parts[0].replace("<think>", "").strip()
                        answer_content = parts[1].strip()
                    else:
                        # 只有 think 标签但没闭合（很少见）
                        thought_content = response.replace("<think>", "").strip()
                        answer_content = "（思考未完成或格式截断）"
                except:
                    pass

            # 1. 展示思考过程
            if thought_content:
                with st.expander("🧠 点击查看 AI 的深度推理过程 (Chain of Thought)", expanded=True):
                    st.markdown(thought_content)
            elif "☁️" in response:  # 报错信息
                st.error(response)
            else:
                # 如果是 V3 模型或者没返回 reasoning
                st.info("Thinking process hidden or not available.")

            # 2. 展示最终建议
            if "☁️" not in response:
                st.markdown("### 📝 营养干预建议")
                st.markdown(answer_content)
                st.caption(f"云端推理耗时: {end_time - start_time:.2f} 秒")