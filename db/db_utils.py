"""
数据库工具类 - 封装SQLite数据库操作
"""
import sqlite3
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
from pathlib import Path

logger = logging.getLogger(__name__)


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, db_path: str = None):
        """
        初始化数据库管理器

        Args:
            db_path: 数据库文件路径，如果为None则使用默认路径
        """
        if db_path is None:
            # 默认数据库路径：项目根目录下的 db/medical_nutrition.db
            base_dir = Path(__file__).parent.parent.parent
            db_path = str(base_dir / "med"/ "db" / "medical_nutrition.db")

        self.db_path = db_path
        self.conn = None
        self.init_database()

    def get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row  # 返回字典格式
            # 启用外键约束
            self.conn.execute("PRAGMA foreign_keys = ON")
        return self.conn

    def close_connection(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            self.conn = None

    def init_database(self):
        """初始化数据库，创建所有表"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # 读取建表SQL
            init_sql_path = Path(__file__).parent / "init_db.sql"
            if init_sql_path.exists():
                with open(init_sql_path, 'r', encoding='utf-8') as f:
                    sql_script = f.read()

                # 执行SQL脚本
                cursor.executescript(sql_script)
                conn.commit()
                logger.info("数据库初始化成功")
            else:
                logger.error(f"建表脚本不存在: {init_sql_path}")

        except Exception as e:
            logger.error(f"数据库初始化失败: {e}")
            raise

    def execute_query(self, query: str, params: tuple = None) -> sqlite3.Cursor:
        """
        执行查询语句

        Args:
            query: SQL查询语句
            params: 查询参数

        Returns:
            sqlite3.Cursor对象
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            return cursor
        except sqlite3.Error as e:
            logger.error(f"SQL执行错误: {e}, Query: {query}, Params: {params}")
            raise

    def execute_many(self, query: str, params_list: list):
        """
        批量执行SQL语句

        Args:
            query: SQL语句
            params_list: 参数列表
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.executemany(query, params_list)
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"批量SQL执行错误: {e}")
            raise

    def fetch_one(self, query: str, params: tuple = None) -> Optional[Dict]:
        """
        获取单条记录

        Args:
            query: SQL查询语句
            params: 查询参数

        Returns:
            字典格式的记录，如果没有则返回None
        """
        cursor = self.execute_query(query, params)
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    def fetch_all(self, query: str, params: tuple = None) -> List[Dict]:
        """
        获取所有记录

        Args:
            query: SQL查询语句
            params: 查询参数

        Returns:
            字典列表
        """
        cursor = self.execute_query(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

    def insert(self, table: str, data: Dict) -> int:
        """
        插入单条记录

        Args:
            table: 表名
            data: 要插入的数据字典

        Returns:
            插入行的ID
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            columns = ', '.join(data.keys())
            placeholders = ', '.join(['?' for _ in data])
            query = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"

            cursor.execute(query, tuple(data.values()))
            conn.commit()
            return cursor.lastrowid
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"插入数据失败: {e}, Table: {table}, Data: {data}")
            raise

    def update(self, table: str, data: Dict, where: str, where_params: tuple = None) -> int:
        """
        更新记录

        Args:
            table: 表名
            data: 要更新的数据字典
            where: WHERE条件
            where_params: WHERE条件参数

        Returns:
            影响的行数
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            set_clause = ', '.join([f"{k} = ?" for k in data.keys()])
            query = f"UPDATE {table} SET {set_clause} WHERE {where}"

            params = tuple(data.values())
            if where_params:
                params = params + where_params

            cursor.execute(query, params)
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"更新数据失败: {e}, Table: {table}, Data: {data}")
            raise

    def delete(self, table: str, where: str, where_params: tuple = None) -> int:
        """
        删除记录

        Args:
            table: 表名
            where: WHERE条件
            where_params: WHERE条件参数

        Returns:
            影响的行数
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            query = f"DELETE FROM {table} WHERE {where}"

            if where_params:
                cursor.execute(query, where_params)
            else:
                cursor.execute(query)

            conn.commit()
            return cursor.rowcount
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"删除数据失败: {e}, Table: {table}")
            raise

    def get_patient_by_mrn(self, mrn: str) -> Optional[Dict]:
        """根据病历号获取患者信息"""
        query = "SELECT * FROM patients WHERE mrn = ?"
        return self.fetch_one(query, (mrn,))

    def create_assessment(self, visit_id: int, assessor_name: str = None) -> int:
        """
        创建新的评估记录

        Args:
            visit_id: 就诊ID
            assessor_name: 评估人姓名

        Returns:
            评估ID
        """
        # 获取患者年龄
        visit_query = """
                      SELECT p.dob, v.admission_date
                      FROM visits v
                               JOIN patients p ON v.patient_id = p.patient_id
                      WHERE v.visit_id = ? \
                      """
        visit_data = self.fetch_one(visit_query, (visit_id,))

        if not visit_data:
            raise ValueError(f"就诊记录不存在: {visit_id}")

        # 计算年龄
        dob = datetime.strptime(visit_data['dob'], '%Y-%m-%d').date()
        admission_date = datetime.strptime(visit_data['admission_date'], '%Y-%m-%d').date()
        age = (admission_date - dob).days / 365.25

        # 创建评估记录
        assessment_data = {
            'visit_id': visit_id,
            'assessor_name': assessor_name,
            'age_at_assessment': age,
            'status': 'draft'
        }

        return self.insert('assessments', assessment_data)

    def get_assessment_data(self, assessment_id: int) -> Dict[str, Any]:
        """
        获取评估的所有数据

        Args:
            assessment_id: 评估ID

        Returns:
            包含所有相关数据的字典
        """
        result = {}

        # 获取评估基本信息
        assessment_query = """
                           SELECT a.*, p.name, p.gender, p.dob, v.ward_name, v.bed_number, v.primary_diagnosis
                           FROM assessments a
                                    JOIN visits v ON a.visit_id = v.visit_id
                                    JOIN patients p ON v.patient_id = p.patient_id
                           WHERE a.assessment_id = ? \
                           """
        assessment = self.fetch_one(assessment_query, (assessment_id,))

        if not assessment:
            return result

        result['assessment'] = assessment

        # 获取人体测量数据
        anthro = self.fetch_one(
            "SELECT * FROM data_anthropometrics WHERE assessment_id = ?",
            (assessment_id,)
        )
        if anthro:
            result['anthropometrics'] = anthro

        # 获取饮食数据
        dietary = self.fetch_one(
            "SELECT * FROM data_dietary WHERE assessment_id = ?",
            (assessment_id,)
        )
        if dietary:
            result['dietary'] = dietary

        # 获取症状数据
        symptoms = self.fetch_one(
            "SELECT * FROM data_symptoms WHERE assessment_id = ?",
            (assessment_id,)
        )
        if symptoms:
            result['symptoms'] = symptoms

        # 获取功能与风险数据
        risks = self.fetch_one(
            "SELECT * FROM data_risks_function WHERE assessment_id = ?",
            (assessment_id,)
        )
        if risks:
            result['risks_function'] = risks

        # 获取结果数据
        results = self.fetch_one(
            "SELECT * FROM results_summary WHERE assessment_id = ?",
            (assessment_id,)
        )
        if results:
            result['results'] = results

        return result

    def update_assessment_status(self, assessment_id: int, status: str) -> bool:
        """
        更新评估状态

        Args:
            assessment_id: 评估ID
            status: 新状态

        Returns:
            是否成功
        """
        try:
            self.update(
                'assessments',
                {'status': status},
                'assessment_id = ?',
                (assessment_id,)
            )
            return True
        except Exception as e:
            logger.error(f"更新评估状态失败: {e}")
            return False

    def log_conversation(self, assessment_id: int, session_uuid: str,
                         summary: str, transcript: str) -> int:
        """
        记录LLM对话日志

        Args:
            assessment_id: 评估ID
            session_uuid: 会话ID
            summary: 提取的摘要
            transcript: 完整对话记录

        Returns:
            日志ID
        """
        data = {
            'assessment_id': assessment_id,
            'session_uuid': session_uuid,
            'extracted_summary': summary,
            'raw_transcript': transcript
        }
        return self.insert('llm_conversation_logs', data)

    def calculate_bmi(self, height_cm: float, weight_kg: float) -> float:
        """
        计算BMI

        Args:
            height_cm: 身高(cm)
            weight_kg: 体重(kg)

        Returns:
            BMI值
        """
        if not height_cm or not weight_kg or height_cm <= 0:
            return 0.0

        height_m = height_cm / 100
        return round(weight_kg / (height_m * height_m), 1)

    def calculate_weight_loss_percentage(self, previous_weight: float,
                                         current_weight: float) -> float:
        """
        计算体重丢失百分比

        Args:
            previous_weight: 之前的体重(kg)
            current_weight: 当前体重(kg)

        Returns:
            体重丢失百分比
        """
        if not previous_weight or not current_weight or previous_weight <= 0:
            return 0.0

        loss = ((previous_weight - current_weight) / previous_weight) * 100
        return round(max(0, loss), 1)


# 全局数据库实例
_db_instance = None


def get_db() -> DatabaseManager:
    """获取数据库实例（单例模式）"""
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseManager()
    return _db_instance


def close_db():
    """关闭数据库连接"""
    global _db_instance
    if _db_instance:
        _db_instance.close_connection()
        _db_instance = None