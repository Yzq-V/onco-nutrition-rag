# state.py
# 数据库状态机工具 (修复版)
from models import Assessment


class AssessmentStateMachine:
    """
    通用评估状态机引擎 (配置驱动版)
    职责：根据当前 Assessment 对象的字段填充情况，计算下一个待采集字段。
    支持字段忽略（ignore_list），解决用户“不记得/没测过”导致的无限循环问题。
    """

    def __init__(self):
        # 定义临床路径配置表 (Clinical Pathway Configuration)
        # 格式: (字段名, 描述, 格式要求, 关联的UI动作/Tab, 依赖条件函数)
        self.pathway = [
            # --- 阶段 1: 基础体格 ---
            ("height_cm", Assessment.HEIGHT_CM_DESC, Assessment.HEIGHT_CM_REQ, None, None),
            ("weight_current_kg", Assessment.WEIGHT_CURRENT_KG_DESC, Assessment.WEIGHT_CURRENT_KG_REQ, None, None),

            # --- 阶段 2: 历史体重 (核心 GLIM/CPG-SGA 指标) ---
            ("weight_1m_ago_kg", Assessment.WEIGHT_1M_AGO_KG_DESC, Assessment.WEIGHT_1M_AGO_KG_REQ, None, None),
            ("weight_3m_ago_kg", Assessment.WEIGHT_3M_AGO_KG_DESC, Assessment.WEIGHT_3M_AGO_KG_REQ, None, None),
            ("weight_6m_ago_kg", Assessment.WEIGHT_6M_AGO_KG_DESC, Assessment.WEIGHT_6M_AGO_KG_REQ, None, None),

            # --- 阶段 3: 体重性质 (逻辑分支) ---
            ("is_weight_loss_unintentional", Assessment.IS_WEIGHT_LOSS_UNINTENTIONAL_DESC,
             Assessment.IS_WEIGHT_LOSS_UNINTENTIONAL_REQ, None,
             lambda asm: self._check_weight_drop(asm)),

            ("weight_change_2w_trend", Assessment.WEIGHT_CHANGE_2W_TREND_DESC, Assessment.WEIGHT_CHANGE_2W_TREND_REQ,
             "activity_and_weight",
             lambda asm: self._check_weight_drop(asm)),

            # --- 阶段 4: 膳食摄入 ---
            ("intake_reduction_pct", Assessment.INTAKE_REDUCTION_PCT_DESC, Assessment.INTAKE_REDUCTION_PCT_REQ,
             "intake_status", None),

            ("diet_consistency_type", Assessment.DIET_CONSISTENCY_TYPE_DESC, Assessment.DIET_CONSISTENCY_TYPE_REQ,
             "intake_status",
             lambda asm: asm.intake_reduction_pct is not None and asm.intake_reduction_pct > 0),

            ("reduction_duration_days", Assessment.REDUCTION_DURATION_DAYS_DESC, Assessment.REDUCTION_DURATION_DAYS_REQ,
             None,
             lambda asm: asm.intake_reduction_pct is not None and asm.intake_reduction_pct > 0),

            # --- 阶段 5: 消化道症状 ---
            ("sym_no_appetite", Assessment.SYM_NO_APPETITE_DESC, Assessment.SYM_NO_APPETITE_REQ,
             "digestive_symptoms", None),

            # 依赖条件: 只有存在任意 GI 症状才问持续时间
            ("symptom_duration_weeks", Assessment.SYMPTOM_DURATION_WEEKS_DESC, Assessment.SYMPTOM_DURATION_WEEKS_REQ,
             None,
             lambda asm: self._has_gi_symptoms(asm)),

            # --- 阶段 6: 活动能力 ---
            ("activity_level", Assessment.ACTIVITY_LEVEL_DESC, Assessment.ACTIVITY_LEVEL_REQ,
             "activity_and_weight", None),
        ]

    def get_next_step(self, asm: Assessment, ignore_list=None):
        """
        核心方法：遍历配置表，找到第一个符合条件且未填写、且未被忽略的字段
        :param asm: 当前数据库 Assessment 对象
        :param ignore_list: [新增] 存放用户明确表示“不知道”或“跳过”的字段名列表
        :return: (field_name, desc, req, ui_action)
        """
        if ignore_list is None:
            ignore_list = []

        for field, desc, req, ui_action, condition_func in self.pathway:
            # 1. 如果字段在忽略列表中，直接跳过 (解决 TypeError 的关键逻辑点)
            if field in ignore_list:
                continue

            # 2. 检查字段是否已填充数据
            val = getattr(asm, field)

            # 3. 如果数据已存在，跳过此步
            if val is not None:
                continue

            # 4. 检查是否满足进入此问题的依赖条件 (condition_func)
            if condition_func and not condition_func(asm):
                continue

            # 5. 命中目标字段，返回其采集元数据供 LLM 使用
            return field, desc, req, ui_action

        # 若全部遍历完且均已填或被忽略，则标记完成
        return "complete", "评估已完成", "无", None

    # --- 辅助逻辑判断函数 ---

    def _check_weight_drop(self, asm):
        """判断是否存在体重下降趋势"""
        if asm.weight_current_kg is None:
            return True
        # 兼容 1m, 3m, 6m 任意一处历史数据
        history = asm.weight_6m_ago_kg or asm.weight_3m_ago_kg or asm.weight_1m_ago_kg
        if history is None:
            return True
        return asm.weight_current_kg < history

    def _has_gi_symptoms(self, asm):
        """
        判断是否有消化道相关症状
        已对齐 models.py 中 CPG-SGA 扩展出的症状字段
        """
        gi_fields = [
            'sym_no_appetite', 'sym_nausea', 'sym_vomiting',
            'sym_diarrhea', 'sym_constipation', 'sym_mouth_pain',
            'sym_dysphagia', 'sym_early_satiety', 'sym_taste_abnormal'
        ]
        for f in gi_fields:
            if hasattr(asm, f) and getattr(asm, f) == 1:
                return True
        return False