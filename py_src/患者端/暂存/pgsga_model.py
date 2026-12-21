# pgsga_model.py

class PgSgaModel:
    """
    改良 CPG-SGA 营养评定算法模型

    设计理念：
    1. 严格对应最新 models.py 字段。
    2. 1:1 还原 改良CPG-SGA模板 的权重计分（Box 1-5）。
    3. 支持 0/1/2 三值体重趋势判断与 5 级活动能力判定。
    """

    def __init__(self, data: dict):
        """
        :param data: 包含计算所需字段的字典
        """
        self.data = data

    def calculate(self) -> dict:
        """执行全量化 CPG-SGA 评分"""
        # Box 1: 体重丢失得分 (丢失率评分 + 趋势加分)
        score_box1 = self._calc_weight_score()

        # Box 2: 膳食摄入得分 (由 Handler 根据 intake_change_type 计算传入)
        score_box2 = int(self.data.get('box2_score', 0))

        # Box 3: 消化道症状得分 (累加所有影响进食的症状)
        score_box3 = self._calc_symptoms_score()

        # Box 4: 活动和功能得分 (取对应等级最高分)
        score_box4 = self._calc_activity_score()

        # Box 5: 年龄得分 (年龄 >= 65 岁计 1 分)
        score_box5 = 1 if self.data.get('age', 0) >= 65 else 0

        total_score = score_box1 + score_box2 + score_box3 + score_box4 + score_box5

        # 分级标准 (对应模板底部结论)
        grade = "无营养不良 (0分)"
        if total_score >= 7:
            grade = "重度营养不良 (SGA C)"
        elif 3 <= total_score <= 6:
            grade = "中度营养不良 (SGA B)"
        elif 1 <= total_score <= 2:
            grade = "轻度营养不良"

        return {
            "total_score": total_score,
            "grade_result": grade,
            "diagnosis_result": "存在营养不良" if total_score >= 1 else "无营养不良",
            "detail_scores": {
                "weight": score_box1,
                "diet": score_box2,
                "symptoms": score_box3,
                "activity": score_box4,
                "age": score_box5
            }
        }

    def _calc_weight_score(self) -> int:
        """Box 1 计算：丢失率得分 + 趋势分"""
        wt_curr = self.data.get('weight_kg', 0)
        wt_1m = self.data.get('weight_1m_ago_kg', 0)
        wt_6m = self.data.get('weight_6m_ago_kg', 0)
        # 对应新 models.py: 0=稳定, 1=持续下降, 2=增加
        trend_2w = self.data.get('weight_change_2w_trend', 0)

        score = 0
        # 1. 计算丢失率基础分 (优先 1 个月数据)
        if wt_1m and wt_1m > 0:
            loss_pct = (wt_1m - wt_curr) / wt_1m * 100
            if loss_pct >= 10:
                score = 4
            elif loss_pct >= 5:
                score = 3
            elif loss_pct >= 3:
                score = 2
            elif loss_pct >= 2:
                score = 1
        elif wt_6m and wt_6m > 0:
            loss_pct = (wt_6m - wt_curr) / wt_6m * 100
            if loss_pct >= 20:
                score = 4
            elif loss_pct >= 10:
                score = 3
            elif loss_pct >= 6:
                score = 2
            elif loss_pct >= 2:
                score = 1

        # 2. 趋势加分：若过去2周内有体重丢失 (trend == 1) 则额外加 1 分
        if trend_2w == 1:
            score += 1

        return score

    def _calc_symptoms_score(self) -> int:
        """Box 3 计算：所有影响进食的症状累加得分"""
        s = 0
        # 基础症状
        if self.data.get('sym_no_appetite'): s += 3  # 没胃口 (3分)
        if self.data.get('sym_nausea'): s += 1  # 恶心 (1分)
        if self.data.get('sym_vomiting'): s += 3  # 呕吐 (3分)
        if self.data.get('sym_constipation'): s += 1  # 便秘 (1分)
        if self.data.get('sym_diarrhea'): s += 3  # 腹泻 (3分)

        # 细分症状 (对应新 models.py 扩展字段)
        if self.data.get('sym_dry_mouth'): s += 1  # 口干 (1分)
        if self.data.get('sym_dysphagia'): s += 2  # 吞咽困难 (2分)
        if self.data.get('sym_taste_abnormal'): s += 1  # 味觉异常 (1分)
        if self.data.get('sym_smell_bothers'): s += 1  # 气味困扰 (1分)
        if self.data.get('sym_early_satiety'): s += 1  # 早饱感 (1分)
        if self.data.get('sym_pain_level'): s += 3  # 疼痛 (3分)

        return s

    def _calc_activity_score(self) -> int:
        """Box 4 计算：映射 5 级活动能力等级分值"""
        lvl = self.data.get('activity_level', 0)
        # 映射逻辑：
        # 0: 正常 (0分)
        # 1: 稍差 (1分)
        # 2: 不胜任但卧床<12h (2分)
        # 3: 活动很少 (3分)
        # 4: 卧床不起 (3分)
        mapping = {0: 0, 1: 1, 2: 2, 3: 3, 4: 3}
        return mapping.get(lvl, 0)