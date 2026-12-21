#word导出的所有逻辑与模板映射
import os
from datetime import datetime
from docxtpl import DocxTemplate
from logger_module import get_logger
from global1 import calculate_age

log = get_logger("ExportService")


class ExportService:
    """
    Word 导出服务层
    职责：
    1. 接收业务数据 (Patient, Assessment, Calculation Result)
    2. 将数据严格映射到 Word 模板字段 (Context)
    3. 执行渲染与文件保存
    """

    @staticmethod
    def _render_template(template_path, save_path, context):
        """通用模板渲染内核"""
        if not os.path.exists(template_path):
            return False, f"未找到模板文件: {template_path}"

        try:
            doc = DocxTemplate(template_path)
            doc.render(context)

            # 兼容 file:/// 前缀
            if save_path.startswith("file:///"):
                save_path = save_path[8:]

            doc.save(save_path)
            return True, f"成功导出至:\n{save_path}"

        except Exception as e:
            log.error("ExportService", f"导出失败: {template_path}", e)
            return False, f"导出异常: {str(e)}"

    @classmethod
    def export_glim(cls, save_path, patient, assessment, data, calc_res):
        """
        GLIM 报告导出逻辑
        :param data: 由 Handler._pack_data 生成的基础字典
        :param calc_res: 由 GlimModel.calculate 生成的计算结果
        """
        chk = lambda condition: "☑" if condition else "□"

        # 提取关键计算值
        wl_pct_6m = data.get('wl_pct_6m', 0)
        bmi = calc_res.get('bmi', 0)
        age = data.get('age', 0)
        muscle_status = data.get('muscle_status', 0)

        is_malnutrition = calc_res.get('diagnosis_result') == "存在营养不良"
        grade = calc_res.get('grade_result')

        # 复杂的 BMI 分级逻辑 (原样保留)
        is_bmi_mod = (age < 70 and 18.5 <= bmi < 20) or (age >= 70 and 20 <= bmi < 22)
        is_bmi_sev = (age < 70 and bmi < 18.5) or (age >= 70 and bmi < 20)

        # 构造 Context
        context = {
            # 患者基础信息
            'name': patient.name,
            'department': "营养科",
            'ward': patient.ward_name or "",
            'bed_no': patient.bed_number or "",
            'case_no': patient.mrn,
            'gender': patient.gender,
            'age': str(age),
            'height_cm': str(data.get('height_cm', '')),
            'weight_kg': str(data.get('weight_kg', '')),
            'bmi_text': str(bmi),

            # GLIM 表型判据 (Phenotypic)
            'box_pheno_wl_6m': chk(wl_pct_6m > 5),
            'box_pheno_wl_long': chk(False),
            'box_pheno_bmi': chk(is_bmi_mod or is_bmi_sev),
            'box_pheno_muscle': chk(muscle_status > 0),

            # GLIM 病因判据 (Etiologic)
            'box_etio_intake_severe': chk(data.get('input_intake_severe')),
            'box_etio_intake_mild': chk(data.get('input_intake_mild')),
            'box_etio_gi': chk(data.get('input_gi_chronic')),
            'box_etio_acute': chk(False),
            'box_etio_chronic': chk(data.get('input_chronic_disease')),

            # 诊断结论
            'box_diag_no': chk(not is_malnutrition),
            'box_diag_yes': chk(is_malnutrition),

            # 详情勾选逻辑 (复现 Handler 中的逻辑)
            'box_grade1_wl': chk(is_malnutrition and (5 < wl_pct_6m <= 10)),
            'box_grade1_bmi': chk(is_malnutrition and is_bmi_mod),
            'box_grade1_muscle': chk(is_malnutrition and (muscle_status == 1)),
            'box_grade2_wl': chk(is_malnutrition and (wl_pct_6m > 10)),
            'box_grade2_bmi': chk(is_malnutrition and is_bmi_sev),
            'box_grade2_muscle': chk(is_malnutrition and (muscle_status == 2)),

            # 严重程度分级
            'box_res_moderate': chk(grade == "中度营养不良"),
            'box_res_severe': chk(grade == "重度营养不良"),

            # 日期
            'year': datetime.now().year,
            'month': datetime.now().month,
            'day': datetime.now().day,
        }

        return cls._render_template("GLIM模板.docx", save_path, context)

    @classmethod
    def export_pgsga(cls, save_path, patient, assessment, pg_res):
        """
        CPG-SGA 报告导出逻辑
        :param pg_res: Handler.process_pgsga 返回的完整结果字典 (含 detail 和 bmi 等 UI 字段)
        """
        chk = lambda condition: "☑" if condition else "□"
        a = assessment
        age = calculate_age(patient.dob)

        # 构造 Context
        context = {
            'name': patient.name,
            'gender': patient.gender,
            'age': str(age),
            'ward': patient.ward_name or "",
            'bed_no': patient.bed_number or "",
            'diag': patient.principal_diagnosis or "",

            # --- Box 1: 体重 ---
            'height': str(a.height_cm) if a.height_cm else "",
            'weight': str(a.weight_current_kg) if a.weight_current_kg else "",
            'weight_1m': str(a.weight_1m_ago_kg) if a.weight_1m_ago_kg else "",
            'weight_6m': str(a.weight_6m_ago_kg) if a.weight_6m_ago_kg else "",
            'chk_wt_dec': chk(a.weight_change_2w_trend == 1),
            'chk_wt_same': chk(a.weight_change_2w_trend == 0),
            'chk_wt_inc': chk(a.weight_change_2w_trend == 2),
            # 注意：从 UI 字符串 "体重得分: 4" 中提取数字
            'box1_score': pg_res['detail'].get('wl_val', '0').split(':')[-1].strip(),

            # --- Box 2: 摄入 ---
            'chk_in_same': chk(getattr(a, 'intake_change_type', 0) == 0),
            'chk_in_inc': chk(getattr(a, 'intake_change_type', 0) == 1),
            'chk_in_dec': chk(getattr(a, 'intake_change_type', 0) == 2),
            'chk_diet_norm': chk(a.diet_consistency_type == 0),
            'chk_diet_solid': chk(a.diet_consistency_type == 1),
            'chk_diet_liq': chk(a.diet_consistency_type == 2),
            'chk_diet_few': chk(a.diet_consistency_type == 3),
            'chk_diet_tube': chk(a.diet_consistency_type == 4),
            'box2_score': pg_res['detail'].get('intake_val', '0').split(':')[-1].strip(),

            # --- Box 3: 症状 ---
            'chk_sym_none': chk(
                (a.sym_no_appetite or 0) == 0 and
                (a.sym_nausea or 0) == 0 and
                (a.sym_vomiting or 0) == 0 and
                (getattr(a, 'sym_pain_level', 0) == 0) and
                (getattr(a, 'sym_dysphagia', 0) == 0)
            ),
            'chk_sym_no_app': chk(a.sym_no_appetite == 1),
            'chk_sym_nausea': chk(a.sym_nausea == 1),
            'chk_sym_vomit': chk(a.sym_vomiting == 1),
            'chk_sym_const': chk(a.sym_constipation == 1),
            'chk_sym_diarrhea': chk(a.sym_diarrhea == 1),
            'chk_sym_dry_mouth': chk(getattr(a, 'sym_dry_mouth', 0) == 1),
            'chk_sym_swallow': chk(getattr(a, 'sym_dysphagia', 0) == 1),
            'chk_sym_taste': chk(getattr(a, 'sym_taste_abnormal', 0) == 1),
            'chk_sym_smell': chk(getattr(a, 'sym_smell_bothers', 0) == 1),
            'chk_sym_full': chk(getattr(a, 'sym_early_satiety', 0) == 1),
            'chk_sym_pain': chk(getattr(a, 'sym_pain_level', 0) == 1),
            # UI 映射中 'muscle_val' 对应 Box 3
            'box3_score': pg_res['detail'].get('muscle_val', '0').split(':')[-1].strip(),

            # --- Box 4: 活动 ---
            'chk_act_0': chk(a.activity_level == 0),
            'chk_act_1': chk(a.activity_level == 1),
            'chk_act_2': chk(a.activity_level == 2),
            'chk_act_3': chk(a.activity_level == 3),
            'chk_act_4': chk(a.activity_level == 4),
            # UI 映射中 'disease_val' 对应 Box 4
            'box4_score': pg_res['detail'].get('disease_val', '0').split(':')[-1].strip(),

            # --- Box 5: 年龄 ---
            'chk_age_65': chk(age >= 65),
            # UI 映射中 'bmi_val' 对应 Box 5
            'box5_score': pg_res['detail'].get('bmi_val', '0').split(':')[-1].strip(),

            # --- 结论 ---
            # 'bmi' 字段在 PG-SGA UI 中被借用为 总分显示
            'total_score': pg_res.get('bmi', '0').split(':')[-1].strip(),
            'grade': pg_res.get('grade', ''),
            'year': datetime.now().year,
            'month': datetime.now().month,
            'day': datetime.now().day
        }

        return cls._render_template("改良CPG-SGA模板.docx", save_path, context)