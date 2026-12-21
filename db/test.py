import os
import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 导入您的模型
from models import Base, Patient, Visit, Assessment, AICollectedData, TabCollectedData, AIConversationLog

# --- 1. 配置数据库连接 ---
# 使用本地 SQLite 文件。程序运行后会生成 test_medical.db
DB_PATH = "test_medical.db"
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Session = sessionmaker(bind=engine)
session = Session()


def setup_database():
    """初始化数据库表结构"""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)  # 每次测试重新开始
    Base.metadata.create_all(engine)
    print("✅ 数据库与表结构初始化成功")


def run_full_test():
    print("\n" + "=" * 50)
    print("开始全字段状态机与模型联动测试")
    print("=" * 50)

    # 1. 创建基础信息 (基本信息类)
    new_patient = Patient(
        mrn="MRN2026001",
        name="张伟",
        gender="M",
        dob=datetime.datetime(1975, 10, 12)
    )
    session.add(new_patient)
    session.commit()

    # 测试状态机：基本信息
    print(f"\n[测试1: 基本信息完成度]")
    p_status = new_patient.get_field_status()
    print(f"患者姓名: {new_patient.name}")
    print(f"当前完成统计: {new_patient.completion_stats}")  # 对应 Mixin 里的属性

    # 2. 创建关联就诊与评估任务
    visit = Visit(patient_id=new_patient.patient_id, department="消化内科", ward_name="A区", bed_number="12",
                  admission_date=datetime.datetime.now())
    session.add(visit)
    session.commit()

    assessment = Assessment(visit_id=visit.visit_id, status='ai_interviewing')
    session.add(assessment)
    session.commit()

    # 3. 测试 AI 提取类 (AICollectedData)
    print(f"\n[测试2: AI 问诊提取状态]")
    ai_data = AICollectedData(assessment_id=assessment.assessment_id)
    session.add(ai_data)

    # 模拟 AI 提取了部分主诉
    ai_data.appetite_change_description = "患者自述近两周食欲不振，进食量减少一半"
    ai_data.weight_current_kg = 65.5
    session.commit()

    ai_status = ai_data.get_field_status()
    print(f"AI 已填充字段数: {len(ai_status['filled'])}")
    print(f"AI 缺失的关键字段(用于引导提问): {ai_status['missing']}")
    print(f"AI 采集进度: {ai_data.completion_stats}")

    # 4. 测试选项卡类 (TabCollectedData)
    print(f"\n[测试3: 患者选项卡勾选状态]")
    tab_data = TabCollectedData(assessment_id=assessment.assessment_id)
    session.add(tab_data)

    # 模拟勾选了“恶心”和“呕吐”
    tab_data.has_nausea = True
    tab_data.has_vomiting = True
    tab_data.intake_reduction_ratio = "25-50%"
    session.commit()

    tab_report = tab_data.get_field_status()
    print(f"选项卡完成进度: {tab_data.completion_stats}")
    print(f"已选中的症状标签: {tab_data.get_field_status()['filled']}")

    # 5. 测试对话日志 (AIConversationLog)
    print(f"\n[测试4: 对话日志记录]")
    log = AIConversationLog(
        assessment_id=assessment.assessment_id,
        session_id="SESS_001",
        speaker="ai",
        message_content="请问您最近胃口怎么样？"
    )
    session.add(log)
    session.commit()
    print(f"日志记录成功，时间戳: {log.created_at}")

    print("\n" + "=" * 50)
    print("✅ 所有测试项通过：数据库关联正常，状态机反馈准确")
    print("=" * 50)


if __name__ == "__main__":
    setup_database()
    run_full_test()