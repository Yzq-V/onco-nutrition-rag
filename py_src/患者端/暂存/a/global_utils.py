from sqlalchemy import inspect
import datetime
# 引入全局标准化日志
from logger_module import get_logger

log = get_logger("StateMachine")

# 全局字段映射字典（保持不变）
FIELD_LABELS = {
    # --- 1. 基础档案与就诊信息 ---
    "name": "患者姓名", "gender": "性别", "dob": "出生日期",
    "department": "就诊科室", "ward_name": "病区", "bed_number": "床位号",
    "primary_diagnosis": "第一诊断", "assessment_purpose": "评估目的",
    # --- 2. AI 提取类 (AICollectedData) ---
    "weight_current_kg": "当前体重(AI提取)",
    "weight_1_month_ago_kg": "一月前体重",
    "weight_3_months_ago_kg": "三月前体重",
    "weight_6_months_ago_kg": "半年前体重",
    "weight_change_description": "体重变化总结",
    "usual_food_intake": "平时食量",
    "recent_food_intake_change": "近期食量变化",
    "appetite_change_description": "胃口描述",
    "difficulty_eating": "进食困难情况",
    "food_preferences": "饮食禁忌/偏好",
    "symptoms_description": "全身症状摘要",
    "pain_description": "疼痛描述",
    "digestive_issues_description": "消化道问题详述",
    "daily_activity_description": "日常活动情况",
    # --- 3. 患者选项卡类 (TabCollectedData) ---
    "has_nausea": "恶心", "has_vomiting": "呕吐", "has_diarrhea": "腹泻",
    "has_constipation": "便秘", "has_mouth_dry": "口干", "has_dysphagia": "吞咽困难",
    "has_early_satiety": "早饱感", "has_anorexia": "厌食", "has_pain": "疼痛", "has_fever": "发热",
    "intake_reduction_ratio": "进食减少比例",
    "diet_consistency": "饮食性状",
    "weight_change_2w_trend": "两周体重趋势",
    "activity_level": "活动能力等级",
    # --- 4. 医生查体类 (DoctorCollectedData) ---
    "height_cm": "精确身高", "weight_measured_kg": "精确体重", "bmi": "BMI指数",
    "edema_present": "是否有水肿", "edema_severity": "水肿程度",
    "muscle_wasting_present": "是否有肌肉消耗", "subcutaneous_fat_loss": "皮下脂肪减少",
    "albumin_g_L": "白蛋白浓度", "disease_severity_score": "疾病严重程度评分",
    "nutritional_risk_level": "营养风险等级", "recommended_intervention": "干预方案"
}


class ModelStateMixin:
    """
    解耦后的状态机：集成标准化日志审计
    """

    def get_field_status(self):
        # 排除非业务字段
        exclude = {
            'id', 'patient_id', 'visit_id', 'assessment_id', 'mrn',
            'created_at', 'updated_at', 'session_id', 'turn_number'
        }

        # 动态获取当前实例的属性
        mapper = inspect(self.__class__)
        status = {"filled": [], "missing": [], "raw_missing": []}

        for column in mapper.attrs:
            key = column.key
            if key in exclude:
                continue

            value = getattr(self, key)
            label = FIELD_LABELS.get(key, key)

            # 判定为空的逻辑
            if value is None or (isinstance(value, str) and value.strip() == ""):
                status["missing"].append(label)
                status["raw_missing"].append(key)
            else:
                status["filled"].append(label)

        # 埋点：记录状态机扫描结果
        log.audit("SYS", f"执行状态机扫描 ({self.__class__.__name__})", {
            "filled_count": len(status["filled"]),
            "missing_count": len(status["missing"]),
            "raw_missing": status["raw_missing"]
        })

        return status

    @property
    def completion_stats(self):
        s = self.get_field_status()
        total = len(s["filled"]) + len(s["missing"])
        return f"{len(s['filled'])}/{total}" if total > 0 else "0/0"