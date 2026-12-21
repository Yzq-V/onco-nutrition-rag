"""
通用工具函数
"""
import re
import json
import hashlib
import datetime
from datetime import date
from typing import Any, Dict, List, Optional, Tuple, Union
from decimal import Decimal, ROUND_HALF_UP
import os
from .logger import get_logger

logger = get_logger(__name__)


class CommonUtils:
    """通用工具类"""

    @staticmethod
    def calculate_bmi(height_cm: float, weight_kg: float) -> float:
        """
        计算BMI

        Args:
            height_cm: 身高(cm)
            weight_kg: 体重(kg)

        Returns:
            BMI值，保留1位小数
        """
        try:
            if not height_cm or not weight_kg or height_cm <= 0:
                return 0.0

            height_m = height_cm / 100
            bmi = weight_kg / (height_m * height_m)
            return round(bmi, 1)
        except Exception as e:
            logger.error(f"计算BMI失败: {e}")
            return 0.0

    @staticmethod
    def calculate_weight_loss_percentage(previous_weight: float,
                                         current_weight: float) -> float:
        """
        计算体重丢失百分比

        Args:
            previous_weight: 之前的体重(kg)
            current_weight: 当前体重(kg)

        Returns:
            体重丢失百分比，保留1位小数
        """
        try:
            if not previous_weight or not current_weight or previous_weight <= 0:
                return 0.0

            loss = ((previous_weight - current_weight) / previous_weight) * 100
            loss = max(0, loss)  # 确保非负
            return round(loss, 1)
        except Exception as e:
            logger.error(f"计算体重丢失百分比失败: {e}")
            return 0.0

    @staticmethod
    def calculate_age(birth_date: Union[str, date],
                      reference_date: Union[str, date] = None) -> float:
        """
        计算年龄（精确到小数）

        Args:
            birth_date: 出生日期
            reference_date: 参考日期，默认为今天

        Returns:
            年龄（岁）
        """
        try:
            # 转换日期格式
            if isinstance(birth_date, str):
                birth_date = datetime.datetime.strptime(birth_date, '%Y-%m-%d').date()

            if reference_date is None:
                reference_date = datetime.date.today()
            elif isinstance(reference_date, str):
                reference_date = datetime.datetime.strptime(reference_date, '%Y-%m-%d').date()

            # 计算年龄
            age_days = (reference_date - birth_date).days
            age_years = age_days / 365.25

            return round(age_years, 2)
        except Exception as e:
            logger.error(f"计算年龄失败: {e}")
            return 0.0

    @staticmethod
    def format_date(date_obj: Union[str, datetime.date, datetime.datetime],
                    format_str: str = '%Y-%m-%d') -> str:
        """
        格式化日期

        Args:
            date_obj: 日期对象或字符串
            format_str: 格式字符串

        Returns:
            格式化后的日期字符串
        """
        try:
            if date_obj is None:
                return ""

            if isinstance(date_obj, str):
                # 尝试解析日期字符串
                for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%Y%m%d']:
                    try:
                        date_obj = datetime.datetime.strptime(date_obj, fmt).date()
                        break
                    except ValueError:
                        continue
                else:
                    return date_obj  # 无法解析，返回原字符串

            if isinstance(date_obj, datetime.datetime):
                date_obj = date_obj.date()

            return date_obj.strftime(format_str)
        except Exception as e:
            logger.error(f"格式化日期失败: {e}")
            return str(date_obj)

    @staticmethod
    def validate_height(height_cm: float) -> Tuple[bool, str]:
        """
        验证身高

        Args:
            height_cm: 身高(cm)

        Returns:
            (是否有效, 错误信息)
        """
        if not height_cm:
            return False, "身高不能为空"

        if not isinstance(height_cm, (int, float)):
            return False, "身高必须是数字"

        if height_cm <= 0:
            return False, "身高必须大于0"

        if height_cm < 30:  # 假设最小身高30cm（新生儿）
            return False, "身高过小"

        if height_cm > 300:  # 假设最大身高300cm
            return False, "身高过大"

        return True, ""

    @staticmethod
    def validate_weight(weight_kg: float) -> Tuple[bool, str]:
        """
        验证体重

        Args:
            weight_kg: 体重(kg)

        Returns:
            (是否有效, 错误信息)
        """
        if not weight_kg:
            return False, "体重不能为空"

        if not isinstance(weight_kg, (int, float)):
            return False, "体重必须是数字"

        if weight_kg <= 0:
            return False, "体重必须大于0"

        if weight_kg < 1:  # 假设最小体重1kg（极低体重）
            return False, "体重过轻"

        if weight_kg > 300:  # 假设最大体重300kg
            return False, "体重过重"

        return True, ""

    @staticmethod
    def validate_email(email: str) -> bool:
        """
        验证邮箱格式

        Args:
            email: 邮箱地址

        Returns:
            是否有效
        """
        if not email:
            return False

        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))

    @staticmethod
    def validate_phone(phone: str) -> bool:
        """
        验证手机号格式

        Args:
            phone: 手机号

        Returns:
            是否有效
        """
        if not phone:
            return False

        # 简单的手机号验证（11位数字）
        pattern = r'^1[3-9]\d{9}$'
        return bool(re.match(pattern, phone))

    @staticmethod
    def calculate_percentile(value: float, values: List[float]) -> float:
        """
        计算百分位数

        Args:
            value: 要计算的值
            values: 参考值列表

        Returns:
            百分位数（0-100）
        """
        try:
            if not values:
                return 0.0

            sorted_values = sorted(values)
            n = len(sorted_values)

            # 计算小于等于value的个数
            count = sum(1 for v in sorted_values if v <= value)

            percentile = (count / n) * 100
            return round(percentile, 1)
        except Exception as e:
            logger.error(f"计算百分位数失败: {e}")
            return 0.0

    @staticmethod
    def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
        """
        安全除法（避免除零错误）

        Args:
            numerator: 分子
            denominator: 分母
            default: 默认值

        Returns:
            除法结果
        """
        try:
            if denominator == 0:
                return default
            return numerator / denominator
        except Exception as e:
            logger.error(f"除法计算失败: {e}")
            return default

    @staticmethod
    def round_half_up(value: float, decimals: int = 2) -> float:
        """
        四舍五入（银行家舍入法）

        Args:
            value: 要舍入的值
            decimals: 小数位数

        Returns:
            舍入后的值
        """
        try:
            decimal_value = Decimal(str(value))
            rounded = decimal_value.quantize(
                Decimal(f'1e-{decimals}'),
                rounding=ROUND_HALF_UP
            )
            return float(rounded)
        except Exception as e:
            logger.error(f"四舍五入失败: {e}")
            return value

    @staticmethod
    def generate_hash(data: Any, algorithm: str = 'md5') -> str:
        """
        生成数据的哈希值

        Args:
            data: 要哈希的数据
            algorithm: 哈希算法（md5, sha1, sha256）

        Returns:
            哈希字符串
        """
        try:
            # 将数据转换为字符串
            if isinstance(data, dict) or isinstance(data, list):
                data_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
            else:
                data_str = str(data)

            # 选择哈希算法
            if algorithm == 'md5':
                hasher = hashlib.md5()
            elif algorithm == 'sha1':
                hasher = hashlib.sha1()
            elif algorithm == 'sha256':
                hasher = hashlib.sha256()
            else:
                raise ValueError(f"不支持的哈希算法: {algorithm}")

            hasher.update(data_str.encode('utf-8'))
            return hasher.hexdigest()

        except Exception as e:
            logger.error(f"生成哈希失败: {e}")
            return ""

    @staticmethod
    def extract_numbers(text: str) -> List[float]:
        """
        从文本中提取数字

        Args:
            text: 文本

        Returns:
            数字列表
        """
        try:
            # 匹配整数和小数
            pattern = r'\d+\.?\d*'
            matches = re.findall(pattern, text)
            return [float(match) for match in matches]
        except Exception as e:
            logger.error(f"提取数字失败: {e}")
            return []

    @staticmethod
    def format_duration(seconds: int) -> str:
        """
        格式化持续时间

        Args:
            seconds: 秒数

        Returns:
            格式化的时间字符串（如：1天2小时3分钟）
        """
        try:
            if seconds < 0:
                return "0秒"

            days = seconds // (24 * 3600)
            seconds %= 24 * 3600
            hours = seconds // 3600
            seconds %= 3600
            minutes = seconds // 60
            seconds %= 60

            parts = []
            if days > 0:
                parts.append(f"{days}天")
            if hours > 0:
                parts.append(f"{hours}小时")
            if minutes > 0:
                parts.append(f"{minutes}分钟")
            if seconds > 0 or not parts:
                parts.append(f"{seconds}秒")

            return "".join(parts)
        except Exception as e:
            logger.error(f"格式化持续时间失败: {e}")
            return f"{seconds}秒"

    @staticmethod
    def dict_to_sorted_list(data_dict: Dict[Any, Any],
                            sort_by: str = 'key') -> List[Tuple[Any, Any]]:
        """
        将字典转换为排序后的列表

        Args:
            data_dict: 字典
            sort_by: 排序方式（'key'或'value'）

        Returns:
            排序后的键值对列表
        """
        try:
            if sort_by == 'key':
                return sorted(data_dict.items(), key=lambda x: x[0])
            elif sort_by == 'value':
                return sorted(data_dict.items(), key=lambda x: x[1])
            else:
                return list(data_dict.items())
        except Exception as e:
            logger.error(f"转换字典到排序列表失败: {e}")
            return list(data_dict.items())

    @staticmethod
    def flatten_dict(data_dict: Dict[str, Any],
                     parent_key: str = '',
                     separator: str = '.') -> Dict[str, Any]:
        """
        展平嵌套字典

        Args:
            data_dict: 嵌套字典
            parent_key: 父键
            separator: 分隔符

        Returns:
            展平后的字典
        """
        items = {}

        for key, value in data_dict.items():
            new_key = f"{parent_key}{separator}{key}" if parent_key else key

            if isinstance(value, dict):
                items.update(CommonUtils.flatten_dict(value, new_key, separator))
            else:
                items[new_key] = value

        return items

    @staticmethod
    def parse_boolean(value: Any) -> bool:
        """
        解析布尔值

        Args:
            value: 要解析的值

        Returns:
            布尔值
        """
        if isinstance(value, bool):
            return value

        if isinstance(value, str):
            value_lower = value.lower()
            return value_lower in ['true', 'yes', '1', 't', 'y']

        if isinstance(value, (int, float)):
            return value != 0

        return bool(value)

    @staticmethod
    def get_file_size(file_path: str, unit: str = 'MB') -> float:
        """
        获取文件大小

        Args:
            file_path: 文件路径
            unit: 单位（B, KB, MB, GB）

        Returns:
            文件大小
        """
        try:
            if not os.path.exists(file_path):
                return 0.0

            size_bytes = os.path.getsize(file_path)

            units = {
                'B': 1,
                'KB': 1024,
                'MB': 1024 * 1024,
                'GB': 1024 * 1024 * 1024
            }

            if unit not in units:
                unit = 'MB'

            size = size_bytes / units[unit]
            return round(size, 2)
        except Exception as e:
            logger.error(f"获取文件大小失败: {e}")
            return 0.0


# 创建全局实例
common = CommonUtils()

# 导出常用函数
calculate_bmi = common.calculate_bmi
calculate_weight_loss_percentage = common.calculate_weight_loss_percentage
calculate_age = common.calculate_age
format_date = common.format_date
validate_height = common.validate_height
validate_weight = common.validate_weight
validate_email = common.validate_email
validate_phone = common.validate_phone
safe_divide = common.safe_divide
round_half_up = common.round_half_up
parse_boolean = common.parse_boolean