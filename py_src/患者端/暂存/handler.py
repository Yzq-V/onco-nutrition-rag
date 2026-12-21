import json
import os
from datetime import datetime
# [Modified] 移除 docxtpl，引入 ExportService
from service_exporter import ExportService

from logger_module import get_logger
from global1 import calculate_age
from glim_model import GlimModel
from pgsga_model import PgSgaModel

log = get_logger("GlimHandler")


class GlimHandler:
    """
    GLIM 与 CPG-SGA 审查表业务逻辑处理器 (全流程强校验版)
    核心原则：
    1. 区分 "None" (未填) 和 "0" (无症状)。
    2. GLIM 和 SGA 均需所有涉及字段“必填”，否则状态为“待评估”，并拦截导出。
    """

    @staticmethod
    def _pack_data(patient, assessment):
        """将 ORM 对象打包为 GLIM 计算所需的字典"""
        if not patient or not assessment:
            return {}

        a = assessment
        age = calculate_age(patient.dob)

        # 计算体重丢失率
        wl_pct_6m = 0
        if a.weight_current_kg and a.weight_6m_ago_kg and a.weight_6m_ago_kg > 0:
            wl_pct_6m = (a.weight_6m_ago_kg - a.weight_current_kg) / a.weight_6m_ago_kg * 100
            wl_pct_6m = round(wl_pct_6m, 1)

        # GLIM 症状逻辑：只要有任意一项消化道症状，GLIM 的 GI 症状项即为 True
        # 注意：这里我们假设如果是 None 则视为 False (因为 CPG-SGA 也就是 Box3 会校验必填)
        has_gi = any([a.sym_nausea, a.sym_vomiting, a.sym_diarrhea, a.sym_constipation])

        return {
            'age': age,
            'height_cm': a.height_cm,
            'weight_kg': a.weight_current_kg,
            'wl_pct_6m': wl_pct_6m,
            'weight_6m_ago_kg': a.weight_6m_ago_kg,
            'muscle_status': a.muscle_wasting_level or 0,
            'input_intake_severe': (a.intake_reduction_pct or 0) >= 50,
            'input_intake_mild': (a.intake_reduction_pct or 0) > 0,
            'input_gi_chronic': has_gi,
            'input_acute_disease': False,
            'input_chronic_disease': bool(a.has_chronic_inflammation)
        }

    @classmethod
    def process_assessment(cls, patient, assessment):
        """GLIM 核心处理入口 (已增加强校验)"""
        if not patient or not assessment:
            return {"is_valid": False, "msg": "未选择患者", "diagnosis": "--", "grade": "--", "bmi": "--",
                    "detail": cls._get_empty_detail()}

        a = assessment
        # --- GLIM 严格完整性校验 ---
        # 只有当所有涉及判定的字段都不为 None 时，才允许出结果
        missing = []

        # 1. 基础指标 (BMI)
        if a.height_cm is None: missing.append("身高")
        if a.weight_current_kg is None: missing.append("当前体重")

        # 2. 表型指标 (体重丢失 & 肌肉)
        # 历史体重用来算丢失率，如果没填，就无法判断是否“无丢失”
        if a.weight_6m_ago_kg is None and a.weight_1m_ago_kg is None and a.weight_3m_ago_kg is None:
            missing.append("历史体重(1/3/6月)")
        if a.muscle_wasting_level is None:
            missing.append("肌肉消耗查体")  # 必须明确是“无(0)”还是“没查(None)”

        # 3. 病因指标 (摄入 & 炎症)
        if a.intake_reduction_pct is None:
            missing.append("进食减少比例")  # 必须明确是“未减少(0)”还是“没问(None)”
        if a.has_chronic_inflammation is None:
            missing.append("慢性炎症/疾病负担")

        # 拦截：只要有缺项，直接显示待评估
        if missing:
            return {
                "is_valid": False,
                "msg": f"GLIM 评估尚未完成。\n缺项：{'、'.join(missing)}",
                "diagnosis": "待评估",  # <--- 只有全填了，哪怕是0，才允许算出“无营养不良”
                "grade": "数据待完善",
                "bmi": "--",
                "detail": cls._get_empty_detail()
            }

        data = cls._pack_data(patient, assessment)
        model = GlimModel(data)
        calc_res = model.calculate()
        return cls._format_result_for_ui(data, calc_res)

    @classmethod
    def process_pgsga(cls, patient, assessment):
        """CPG-SGA 处理入口 (已增加强校验)"""
        if not patient or not assessment:
            return {"is_valid": False, "msg": "未选择患者", "diagnosis": "--", "grade": "--", "bmi": "--",
                    "detail": cls._get_empty_detail()}

        a = assessment

        # --- CPG-SGA 完整性校验 ---
        missing = []
        if a.weight_current_kg is None: missing.append("Box1.当前体重")
        if a.weight_1m_ago_kg is None and a.weight_6m_ago_kg is None: missing.append("Box1.历史体重")
        if a.weight_change_2w_trend is None: missing.append("Box1.2周体重趋势")

        # 饭量变化类型必填 (0=无改变 也得选)
        if getattr(a, 'intake_change_type', None) is None:
            missing.append("Box2.1饭量变化")

        # 联动校验：如果选了饭量减少，则必须填质地
        if getattr(a, 'intake_change_type', 0) == 2 and a.diet_consistency_type is None:
            missing.append("Box2.2进食质地")

        if a.sym_no_appetite is None: missing.append("Box3.症状筛查")
        if a.activity_level is None: missing.append("Box4.活动能力")

        if missing:
            return {
                "is_valid": False,
                "msg": f"CPG-SGA 尚未完成。\n缺项：{'、'.join(missing)}",
                "diagnosis": "待评估",
                "grade": "数据待完善",
                "bmi": "待评估",
                "detail": cls._get_empty_detail()
            }

        # --- 校验通过，计算 ---
        diet_score_map = {0: 1, 1: 2, 2: 3, 3: 4, 4: 0}
        box2_score = 0
        if (getattr(a, 'intake_change_type', 0) == 2) or (a.intake_reduction_pct and a.intake_reduction_pct > 0):
            box2_score = diet_score_map.get(a.diet_consistency_type, 0)

        data = {
            'age': calculate_age(patient.dob),
            'weight_kg': a.weight_current_kg,
            'weight_1m_ago_kg': a.weight_1m_ago_kg,
            'weight_6m_ago_kg': a.weight_6m_ago_kg,
            'weight_change_2w_trend': a.weight_change_2w_trend,
            'box2_score': box2_score,
            'activity_level': a.activity_level or 0,

            'sym_no_appetite': a.sym_no_appetite,
            'sym_nausea': a.sym_nausea,
            'sym_vomiting': a.sym_vomiting,
            'sym_constipation': a.sym_constipation,
            'sym_diarrhea': a.sym_diarrhea,

            'sym_dry_mouth': getattr(a, 'sym_dry_mouth', 0),
            'sym_dysphagia': getattr(a, 'sym_dysphagia', 0),
            'sym_taste_abnormal': getattr(a, 'sym_taste_abnormal', 0),
            'sym_smell_bothers': getattr(a, 'sym_smell_bothers', 0),
            'sym_early_satiety': getattr(a, 'sym_early_satiety', 0),
            'sym_pain_level': getattr(a, 'sym_pain_level', 0)
        }

        res = PgSgaModel(data).calculate()

        return {
            "is_valid": True,
            "diagnosis": res['diagnosis_result'],
            "grade": res['grade_result'],
            "bmi": f"总分: {res['total_score']}",
            "msg": "CPG-SGA 评定完成",
            "detail": {
                "wl_val": f"体重得分: {res['detail_scores']['weight']}",
                "intake_val": f"摄入得分: {res['detail_scores']['diet']}",
                "muscle_val": f"症状得分: {res['detail_scores']['symptoms']}",
                "disease_val": f"活动得分: {res['detail_scores']['activity']}",
                "bmi_val": f"年龄得分: {res['detail_scores']['age']}"
            }
        }

    # ========================================================
    # 导出入口 (Delegate to Service)
    # ========================================================

    @classmethod
    def export_pgsga_word(cls, patient, assessment, save_path):
        """导出 CPG-SGA Word 报告 (强校验拦截)"""
        # 1. 强校验
        pg_res = cls.process_pgsga(patient, assessment)
        if not pg_res.get('is_valid', False):
            return False, f"【导出失败】数据不完整\n{pg_res.get('msg')}"

        # 2. 调用服务
        return ExportService.export_pgsga(save_path, patient, assessment, pg_res)

    @classmethod
    def export_word(cls, patient, assessment, save_path):
        """导出 GLIM Word 报告 (强校验拦截)"""
        # 1. 强校验
        check_res = cls.process_assessment(patient, assessment)
        if not check_res.get('is_valid', False):
            return False, f"【导出失败】GLIM数据不完整\n{check_res.get('msg')}"

        # 2. 准备数据 (重新计算获取 Raw Calc Result)
        data = cls._pack_data(patient, assessment)
        model = GlimModel(data)
        calc_res = model.calculate()

        # 3. 调用服务
        return ExportService.export_glim(save_path, patient, assessment, data, calc_res)

    @staticmethod
    def _get_empty_detail():
        return {k: "--" if "val" in k else False for k in
                ["wl_val", "wl_flag", "bmi_val", "bmi_flag", "muscle_val", "muscle_flag", "intake_val", "intake_flag",
                 "disease_val", "disease_flag"]}

    @staticmethod
    def _format_result_for_ui(data, calc_res):
        wl_pct = data.get('wl_pct_6m', 0)
        bmi = calc_res.get('bmi', 0)
        age = data.get('age', 0)

        wl_text = f"{wl_pct}%" + (" (重度丢失)" if wl_pct > 10 else " (中度丢失)" if wl_pct > 5 else " (正常范围)")

        intake_text = "正常"
        if data.get('input_intake_severe'):
            intake_text = "严重减少(≤50%)"
        elif data.get('input_intake_mild'):
            intake_text = "轻度减少"

        m_status = data.get('muscle_status', 0)
        muscle_map = {0: "正常", 1: "轻中度减少", 2: "重度减少"}
        muscle_text = muscle_map.get(m_status, "未知")

        dis_list = []
        if data.get('input_gi_chronic'): dis_list.append("胃肠病")
        if data.get('input_chronic_disease'): dis_list.append("慢性病")
        disease_text = "、".join(dis_list) if dis_list else "无相关记录"

        bmi_val_str = str(bmi)
        bmi_flag = False
        if bmi != 0 and bmi != "--":
            try:
                bmi_float = float(bmi)
                if age < 70:
                    bmi_flag = (bmi_float < 20)
                else:
                    bmi_flag = (bmi_float < 22)
            except:
                pass

        return {
            "is_valid": True,
            "msg": "评定完成",
            "diagnosis": calc_res.get('diagnosis_result', ''),
            "grade": calc_res.get('grade_result', ''),
            "bmi": bmi_val_str,
            "detail": {
                "wl_val": wl_text, "wl_flag": wl_pct > 5,
                "bmi_val": bmi_val_str, "bmi_flag": bmi_flag,
                "muscle_val": muscle_text, "muscle_flag": m_status > 0,
                "intake_val": intake_text,
                "intake_flag": data.get('input_intake_severe') or data.get('input_intake_mild'),
                "disease_val": disease_text, "disease_flag": bool(dis_list)
            }
        }