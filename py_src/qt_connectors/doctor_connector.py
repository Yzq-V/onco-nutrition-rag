"""
医生UI连接器 - 处理医生端界面交互
"""
import logging
import json
from typing import Dict, Any, List
from PySide6.QtCore import QObject, Signal, Slot, Property

from ..utils.logger import get_logger
from ..core.assessment_flow import AssessmentFlow
from ..scoring.glim_scorer import GLIMScorer
from ..scoring.nrs2002_scorer import NRS2002Scorer
from ..scoring.sga_scorer import SGAScorer
from ..scoring.pg_sga_scorer import PGSGAScorer
from ..scoring.stamp_scorer import STAMPScorer
from ..core.data_merge import DataMerger
from db.db_utils import get_db

logger = get_logger(__name__)


class DoctorConnector(QObject):
    """医生UI连接器"""

    # 信号定义
    dataSaved = Signal(bool, str)  # (是否成功, 消息)
    scoresCalculated = Signal(dict)  # 评分结果
    patientDataLoaded = Signal(dict)  # 患者数据加载完成

    def __init__(self, parent=None):
        super().__init__(parent)
        self.assessment_flow = AssessmentFlow()
        self.data_merger = DataMerger()
        self.db = get_db()
        self.current_assessment_id = None

        # 初始化评分器
        self.scorers = {
            'glim': GLIMScorer(),
            'nrs2002': NRS2002Scorer(),
            'sga': SGAScorer(),
            'pg_sga': PGSGAScorer(),
            'stamp': STAMPScorer()
        }

        # 缓存数据
        self._anthropometrics_data = {}
        self._risks_function_data = {}
        self._doctor_notes = ""

        # 疾病选项
        self._nrs_disease_options = {
            'score_1': [
                {'id': 'hip_fracture', 'name': '髋骨骨折'},
                {'id': 'chronic_acute_attack', 'name': '慢性病急性发作'},
                {'id': 'copd', 'name': 'COPD'},
                {'id': 'hemodialysis', 'name': '血液透析'},
                {'id': 'diabetes', 'name': '糖尿病'},
                {'id': 'tumor', 'name': '肿瘤'}
            ],
            'score_2': [
                {'id': 'major_abdominal_surgery', 'name': '腹部大手术'},
                {'id': 'stroke', 'name': '脑卒中'},
                {'id': 'severe_pneumonia', 'name': '严重肺炎'},
                {'id': 'hematologic_malignancy', 'name': '血液恶性疾病'}
            ],
            'score_3': [
                {'id': 'head_injury', 'name': '颅脑损伤'},
                {'id': 'bone_marrow_transplant', 'name': '骨髓移植'},
                {'id': 'icu_apache_gt10', 'name': 'ICU APACHE>10分'}
            ]
        }

    @Slot(int)
    def setCurrentAssessment(self, assessment_id: int):
        """设置当前评估ID"""
        try:
            self.current_assessment_id = assessment_id
            self._load_assessment_data()
            logger.info(f"医生端设置当前评估: {assessment_id}")
        except Exception as e:
            logger.error(f"设置当前评估失败: {e}")

    def _load_assessment_data(self):
        """加载评估数据"""
        if not self.current_assessment_id:
            return

        try:
            # 获取合并后的数据
            data = self.data_merger.merge_assessment_data(self.current_assessment_id)

            # 加载人体测量数据
            self._anthropometrics_data = {
                'is_edema_present': data.get('is_edema_present'),
                'edema_severity': data.get('edema_severity', 'none'),
                'is_muscle_wasting_present': data.get('is_muscle_wasting_present'),
                'muscle_wasting_severity': data.get('muscle_wasting_severity', 'none'),
                'is_subcutaneous_fat_loss': data.get('is_subcutaneous_fat_loss'),
                'albumin_g_L': data.get('albumin_g_L')
            }

            # 加载疾病评分数据
            nrs_diseases = {
                'score_1': [],
                'score_2': [],
                'score_3': []
            }

            # 解析已选择的疾病
            score_1_diseases = data.get('nrs_score_1_diseases', '')
            if score_1_diseases:
                nrs_diseases['score_1'] = score_1_diseases.split(',')

            score_2_diseases = data.get('nrs_score_2_diseases', '')
            if score_2_diseases:
                nrs_diseases['score_2'] = score_2_diseases.split(',')

            score_3_diseases = data.get('nrs_score_3_diseases', '')
            if score_3_diseases:
                nrs_diseases['score_3'] = score_3_diseases.split(',')

            self._risks_function_data = {
                'nrs_diseases': nrs_diseases,
                'stamp_high_risk_diseases': data.get('stamp_high_risk_diseases', '')
            }

            # 发送患者数据信号
            self.patientDataLoaded.emit(data)

        except Exception as e:
            logger.error(f"加载评估数据失败: {e}")

    # 查体数据相关方法
    @Slot(bool)
    def setEdemaPresent(self, is_present: bool):
        """设置水肿情况"""
        self._anthropometrics_data['is_edema_present'] = is_present
        logger.debug(f"设置水肿: {is_present}")

    @Slot(str)
    def setEdemaSeverity(self, severity: str):
        """设置水肿严重程度"""
        if severity in ['none', 'mild', 'severe']:
            self._anthropometrics_data['edema_severity'] = severity
            logger.debug(f"设置水肿严重程度: {severity}")

    @Slot(bool)
    def setMuscleWastingPresent(self, is_present: bool):
        """设置肌肉消耗情况"""
        self._anthropometrics_data['is_muscle_wasting_present'] = is_present
        logger.debug(f"设置肌肉消耗: {is_present}")

    @Slot(str)
    def setMuscleWastingSeverity(self, severity: str):
        """设置肌肉消耗严重程度"""
        if severity in ['none', 'mild_moderate', 'severe']:
            self._anthropometrics_data['muscle_wasting_severity'] = severity
            logger.debug(f"设置肌肉消耗严重程度: {severity}")

    @Slot(float)
    def setAlbumin(self, albumin: float):
        """设置白蛋白值"""
        self._anthropometrics_data['albumin_g_L'] = albumin
        logger.debug(f"设置白蛋白: {albumin}g/L")

    @Property(bool)
    def edemaPresent(self):
        """获取水肿情况"""
        return self._anthropometrics_data.get('is_edema_present', False)

    @Property(str)
    def edemaSeverity(self):
        """获取水肿严重程度"""
        return self._anthropometrics_data.get('edema_severity', 'none')

    @Property(bool)
    def muscleWastingPresent(self):
        """获取肌肉消耗情况"""
        return self._anthropometrics_data.get('is_muscle_wasting_present', False)

    @Property(str)
    def muscleWastingSeverity(self):
        """获取肌肉消耗严重程度"""
        return self._anthropometrics_data.get('muscle_wasting_severity', 'none')

    @Property(float)
    def albumin(self):
        """获取白蛋白值"""
        return self._anthropometrics_data.get('albumin_g_L', 0.0)

    # 疾病评分相关方法
    @Slot(str, str, bool)
    def setNrsDisease(self, category: str, disease_id: str, selected: bool):
        """设置NRS疾病选择"""
        try:
            if category not in self._risks_function_data['nrs_diseases']:
                self._risks_function_data['nrs_diseases'][category] = []

            diseases = self._risks_function_data['nrs_diseases'][category]

            if selected:
                if disease_id not in diseases:
                    diseases.append(disease_id)
            else:
                if disease_id in diseases:
                    diseases.remove(disease_id)

            logger.debug(f"设置NRS疾病: {category}.{disease_id} = {selected}")

        except Exception as e:
            logger.error(f"设置NRS疾病失败: {e}")

    @Slot(str, bool)
    def setNrsScore1Disease(self, disease_id: str, selected: bool):
        """设置NRS 1分疾病"""
        self.setNrsDisease('score_1', disease_id, selected)

    @Slot(str, bool)
    def setNrsScore2Disease(self, disease_id: str, selected: bool):
        """设置NRS 2分疾病"""
        self.setNrsDisease('score_2', disease_id, selected)

    @Slot(str, bool)
    def setNrsScore3Disease(self, disease_id: str, selected: bool):
        """设置NRS 3分疾病"""
        self.setNrsDisease('score_3', disease_id, selected)

    @Slot(str)
    def setStampHighRiskDiseases(self, diseases: str):
        """设置STAMP高风险疾病"""
        self._risks_function_data['stamp_high_risk_diseases'] = diseases
        logger.debug(f"设置STAMP高风险疾病: {diseases}")

    @Slot(result=list)
    def getNrsDiseaseOptions(self) -> list:
        """获取NRS疾病选项"""
        options = []
        for category, diseases in self._nrs_disease_options.items():
            for disease in diseases:
                options.append({
                    'category': category,
                    'id': disease['id'],
                    'name': disease['name'],
                    'selected': disease['id'] in self._risks_function_data.get('nrs_diseases', {}).get(
                        category.replace('score_', ''), [])
                })
        return options

    @Slot(result=str)
    def getStampHighRiskDiseases(self) -> str:
        """获取STAMP高风险疾病"""
        return self._risks_function_data.get('stamp_high_risk_diseases', '')

    # 医生备注
    @Slot(str)
    def setDoctorNotes(self, notes: str):
        """设置医生备注"""
        self._doctor_notes = notes
        logger.debug(f"设置医生备注: {notes[:50]}...")

    @Property(str)
    def doctorNotes(self):
        """获取医生备注"""
        return self._doctor_notes

    @Slot()
    def saveDoctorInput(self):
        """保存医生输入数据"""
        if not self.current_assessment_id:
            self.dataSaved.emit(False, "未选择评估")
            return

        try:
            # 准备人体测量数据
            anthro_data = {}
            if 'is_edema_present' in self._anthropometrics_data:
                anthro_data['is_edema_present'] = self._anthropometrics_data['is_edema_present']
            if 'edema_severity' in self._anthropometrics_data:
                anthro_data['edema_severity'] = self._anthropometrics_data['edema_severity']
            if 'is_muscle_wasting_present' in self._anthropometrics_data:
                anthro_data['is_muscle_wasting_present'] = self._anthropometrics_data['is_muscle_wasting_present']
            if 'muscle_wasting_severity' in self._anthropometrics_data:
                anthro_data['muscle_wasting_severity'] = self._anthropometrics_data['muscle_wasting_severity']
            if 'is_subcutaneous_fat_loss' in self._anthropometrics_data:
                anthro_data['is_subcutaneous_fat_loss'] = self._anthropometrics_data['is_subcutaneous_fat_loss']
            if 'albumin_g_L' in self._anthropometrics_data:
                anthro_data['albumin_g_L'] = self._anthropometrics_data['albumin_g_L']

            # 准备疾病评分数据
            risks_data = {}
            nrs_diseases = self._risks_function_data.get('nrs_diseases', {})

            if nrs_diseases.get('score_1'):
                risks_data['nrs_score_1_diseases'] = ','.join(nrs_diseases['score_1'])
            if nrs_diseases.get('score_2'):
                risks_data['nrs_score_2_diseases'] = ','.join(nrs_diseases['score_2'])
            if nrs_diseases.get('score_3'):
                risks_data['nrs_score_3_diseases'] = ','.join(nrs_diseases['score_3'])

            if 'stamp_high_risk_diseases' in self._risks_function_data:
                risks_data['stamp_high_risk_diseases'] = self._risks_function_data['stamp_high_risk_diseases']

            # 保存到数据库
            success = self.assessment_flow.update_doctor_input(
                assessment_id=self.current_assessment_id,
                anthropometrics=anthro_data,
                risks_function=risks_data
            )

            if success:
                message = "医生输入保存成功"
                self.dataSaved.emit(True, message)
                logger.info(f"医生输入保存成功: assessment_id={self.current_assessment_id}")
            else:
                message = "医生输入保存失败"
                self.dataSaved.emit(False, message)
                logger.error(f"医生输入保存失败: assessment_id={self.current_assessment_id}")

        except Exception as e:
            message = f"保存医生输入时发生错误: {str(e)}"
            self.dataSaved.emit(False, message)
            logger.error(f"保存医生输入异常: {e}")

    @Slot()
    def calculateScores(self):
        """计算所有评分"""
        if not self.current_assessment_id:
            return

        try:
            # 获取合并后的数据
            data = self.data_merger.merge_assessment_data(self.current_assessment_id)

            scores = {}

            # 根据年龄选择评分表
            age = data.get('age_at_assessment', 0)

            if age < 18:
                # 儿童使用STAMP
                scores['stamp'] = self.scorers['stamp'].calculate(data)
            else:
                # 成人使用其他评分表
                scores['glim'] = self.scorers['glim'].calculate(data)
                scores['nrs2002'] = self.scorers['nrs2002'].calculate(data)
                scores['sga'] = self.scorers['sga'].calculate(data)
                scores['pg_sga'] = self.scorers['pg_sga'].calculate(data)

            # 保存评分结果
            self._save_scores_to_db(scores)

            # 发送评分结果信号
            self.scoresCalculated.emit(scores)

            logger.info(f"评分计算完成: assessment_id={self.current_assessment_id}")

        except Exception as e:
            logger.error(f"计算评分失败: {e}")

    def _save_scores_to_db(self, scores: Dict[str, Any]):
        """保存评分结果到数据库"""
        if not self.current_assessment_id:
            return

        try:
            # 准备结果数据
            results_data = {
                'assessment_id': self.current_assessment_id,
                'doctor_notes': self._doctor_notes
            }

            # 设置各评分表结果
            if 'glim' in scores:
                results_data['glim_diagnosis'] = scores['glim'].get('diagnosis')

            if 'nrs2002' in scores:
                results_data['nrs_total_score'] = scores['nrs2002'].get('total_score')

            if 'sga' in scores:
                results_data['sga_grade'] = scores['sga'].get('grade')

            if 'pg_sga' in scores:
                results_data['pg_sga_score'] = scores['pg_sga'].get('total_score')

            if 'stamp' in scores:
                results_data['stamp_score'] = scores['stamp'].get('total_score')

            # 更新结果表
            self.db.update(
                'results_summary',
                results_data,
                'assessment_id = ?',
                (self.current_assessment_id,)
            )

        except Exception as e:
            logger.error(f"保存评分结果失败: {e}")

    @Slot()
    def completeAssessment(self):
        """完成评估"""
        if not self.current_assessment_id:
            self.dataSaved.emit(False, "未选择评估")
            return

        try:
            # 计算评分
            self.calculateScores()

            # 完成评估
            success = self.assessment_flow.complete_assessment(
                assessment_id=self.current_assessment_id,
                doctor_notes=self._doctor_notes
            )

            if success:
                message = "评估完成"
                self.dataSaved.emit(True, message)
                logger.info(f"评估完成: assessment_id={self.current_assessment_id}")
            else:
                message = "评估完成失败"
                self.dataSaved.emit(False, message)
                logger.error(f"评估完成失败: assessment_id={self.current_assessment_id}")

        except Exception as e:
            message = f"完成评估时发生错误: {str(e)}"
            self.dataSaved.emit(False, message)
            logger.error(f"完成评估异常: {e}")

    @Slot(result=dict)
    def getCurrentData(self) -> dict:
        """获取当前数据"""
        return {
            'anthropometrics': self._anthropometrics_data,
            'risks_function': self._risks_function_data,
            'doctor_notes': self._doctor_notes
        }

    @Slot(result=bool)
    def canCompleteAssessment(self) -> bool:
        """检查是否可以完成评估"""
        if not self.current_assessment_id:
            return False

        try:
            # 检查数据完整性
            completeness = self.data_merger.validate_data_completeness(self.current_assessment_id)
            return completeness['overall']
        except Exception as e:
            logger.error(f"检查评估完成条件失败: {e}")
            return False