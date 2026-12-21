# 肿瘤营养风险评估 RAG 应用 · Onco Nutrition RAG

> 面向肿瘤患者的营养风险评估与干预建议系统（医院合作 · 河北省开放课题）

## 功能

- **病案采集与脱敏**：扫描件预处理（CLAHE）→ PaddleOCR 识别 → 时间戳切分 → 结构化提取；患者 ID 做 SHA-256，姓名 / 医生 / 其他 ID 占位替换
- **多量表规则评分**：GLIM、NRS-2002、PG-SGA、SGA、STAMP（`py_src/scoring/`），规则引擎防幻觉
- **医生端冲突仲裁**：患者端与医生端评估结果比对，支持人工仲裁
- **RAG 建议生成**：pgvector 检索 Top-K 知识片段 → DeepSeek API 生成营养干预建议 → CosyVoice 语音播报
- **双端界面**：PySide6 + QML（患者端 / 医生端）
- **早期原型**：`streamlit-prototype/`（Streamlit + DeepSeek + 向量检索）

## 目录结构

```
main.py / run.py / a.py               启动入口
py_src/core/                          评估流程、数据合并
py_src/scoring/                       5 种营养风险量表评分器
py_src/llm/                           对话管理、Prompt 引擎
py_src/qt_connectors/                 患者端 / 医生端 / LLM 连接器
py_src/患者端/暂存/                    病案扫描、OCR、脱敏、RAG、导出等模块
db/                                   数据库工具与模型
qt_res/qml/                           QML 界面
config/config.json                    配置模板（密钥已脱敏为 YOUR_DEEPSEEK_API_KEY）
streamlit-prototype/                  早期 Streamlit 原型（app.py / data_loader.py / rag_engine.py）
```

## 运行说明

1. Python 3.10+；安装 PySide6、PaddleOCR、OpenCV、psycopg2/pgvector、requests 等依赖
2. 在 `config/config.json` 或环境变量中填入 DeepSeek API Key（`YOUR_DEEPSEEK_API_KEY` 为占位符）
3. 准备 PostgreSQL（pgvector）与本地/远程 Ollama 模型；准备脱敏后的病案目录
4. `python main.py`（或 `python run.py`）

## 数据与安全

- 仓库不包含任何真实病案、患者数据、模型权重、向量库与日志
- 代码中的 API Key 已全部改为环境变量或占位符，请勿提交真实密钥
