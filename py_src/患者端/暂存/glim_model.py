# glim_model.py
class GlimModel:
    """
    GLIM 营养不良评定模型
    """
    REQUIRED_FIELDS = {
        'age': '年龄',
        'height_cm': '身高 (cm)',
        'weight_kg': '体重 (kg)',
        'wl_pct_6m': '近6个月体重丢失百分比',
        'muscle_status': '肌肉减少状况',
        # 病因数据
        # 注意：这里我们简化提示，具体字段逻辑在 validate 内部处理
    }

    def __init__(self, data: dict):
        self.data = data
        self.result = {}

    def validate(self) -> dict:
        missing = []
        # 1. 必填数值检查
        for field, label in self.REQUIRED_FIELDS.items():
            val = self.data.get(field)
            if val is None:
                missing.append(f"{label}")

        # 2. 逻辑校验
        if 'height_cm' in self.data and (not self.data['height_cm'] or self.data['height_cm'] <= 0):
            if "身高 (cm)" not in missing: missing.append("身高数值无效")

        return {
            'is_valid': len(missing) == 0,
            'missing_fields': missing,
            'msg': "数据完整" if len(missing) == 0 else f"缺失数据: {', '.join(missing)}"
        }

    def calculate(self) -> dict:
        if not self.data: return {'error': '无数据'}

        # 1. 提取
        try:
            height_m = float(self.data.get('height_cm', 0)) / 100.0
            weight_kg = float(self.data.get('weight_kg', 0))
            age = float(self.data.get('age', 0))
            bmi = round(weight_kg / (height_m ** 2), 1) if height_m > 0 else 0.0
        except:
            return {'error': '数据格式错误'}

        wl_pct_6m = float(self.data.get('wl_pct_6m', 0))
        wl_pct_long = float(self.data.get('wl_pct_long', 0))
        muscle_status = int(self.data.get('muscle_status', 0))

        input_intake_severe = bool(self.data.get('input_intake_severe', False))
        input_intake_mild = bool(self.data.get('input_intake_mild', False))
        input_gi_chronic = bool(self.data.get('input_gi_chronic', False))
        input_acute_disease = bool(self.data.get('input_acute_disease', False))
        input_chronic_disease = bool(self.data.get('input_chronic_disease', False))

        # 2. 逻辑
        is_wl_severe = (wl_pct_6m > 10) or (wl_pct_long > 20)
        is_wl_moderate = ((5 < wl_pct_6m <= 10) or (10 < wl_pct_long <= 20))
        has_pheno_wl = is_wl_severe or is_wl_moderate

        is_bmi_severe = False
        is_bmi_moderate = False
        if age < 70:
            if bmi < 18.5:
                is_bmi_severe = True
            elif bmi < 20:
                is_bmi_moderate = True
        else:
            if bmi < 20:
                is_bmi_severe = True
            elif bmi < 22:
                is_bmi_moderate = True
        has_pheno_bmi = is_bmi_severe or is_bmi_moderate

        is_muscle_severe = (muscle_status == 2)
        is_muscle_moderate = (muscle_status == 1)
        has_pheno_muscle = muscle_status > 0

        has_etio_intake = input_intake_severe or input_intake_mild or input_gi_chronic
        has_etio_inflammation = input_acute_disease or input_chronic_disease

        # 3. 结论
        is_malnutrition = (has_pheno_wl or has_pheno_bmi or has_pheno_muscle) and \
                          (has_etio_intake or has_etio_inflammation)

        grade = "正常"
        if is_malnutrition:
            if is_wl_severe or is_bmi_severe or is_muscle_severe:
                grade = "重度营养不良"
            else:
                grade = "中度营养不良"

        self.result = {
            'bmi': bmi,
            'diagnosis_result': "存在营养不良" if is_malnutrition else "无营养不良",
            'grade_result': grade,
            'is_valid': True  # 标记计算成功
        }
        return self.result