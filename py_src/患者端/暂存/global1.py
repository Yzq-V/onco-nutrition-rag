import datetime
from sqlalchemy.orm import Session
from logger_module import get_logger

log = get_logger("GlobalUtils")


def calculate_age(dob_str: str) -> int:
    """
    根据出生日期计算当前年龄
    支持格式: "YYYY-MM-DD", "YYYY/MM/DD", "YYYY"
    """
    if not dob_str:
        return 0

    birth_date = None
    today = datetime.date.today()

    # 支持的日期格式列表
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%Y"]

    for fmt in formats:
        try:
            dt = datetime.datetime.strptime(dob_str, fmt).date()
            # 如果只填了年份 (例如 "2015")，默认设为1月1日
            if fmt == "%Y":
                dt = datetime.date(dt.year, 1, 1)
            birth_date = dt
            break  # 解析成功，跳出循环
        except ValueError:
            continue  # 尝试下一种格式

    if not birth_date:
        log.error("UTILS", f"日期格式无法解析: {dob_str}")
        return 0  # 解析失败返回0

    # 计算年龄
    age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    return age if age >= 0 else 0


def get_current_time_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def seed_test_data(session: Session):
    """防止外键报错的数据预种"""
    from models import Patient, SystemState
    try:
        if not session.query(SystemState).filter_by(key="active_patient_id").first():
            session.add(SystemState(key="active_patient_id", value="1"))

        if not session.query(Patient).filter_by(id=1).first():
            # 这里的 dob 必须是字符串
            p = Patient(
                id=1, mrn="TEST001", name="张测试", gender="M", dob="1980-01-01",
                ward_name="测试科", bed_number="01", is_pinned=1
            )
            session.add(p)

        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Seed Error: {e}")