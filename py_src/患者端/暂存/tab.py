# tab.py
import json
from logger_module import get_logger

log = get_logger("TabManager")


class TabManager:
    """
    选项卡管理器：负责结构化数据的配置生成与字段映射

    设计核心：
    1. 配置与最新 models.py 字段名严格 1:1 对应。
    2. 完全覆盖 改良CPG-SGA模板 中的 Box 1.2, Box 2, Box 3, Box 4。
    """

    def __init__(self):
        self.config_registry = {
            # ====================================================
            # 1. 消化系统症状 (对应 CPG-SGA Box 3)
            # 模式: 多选 (Checkbox)
            # ====================================================
            "digestive_symptoms": {
                "title": "最近2周影响进食的问题 (可多选)",
                "mode": "multi_select",
                "fields": {
                    "sym_no_appetite": "没有胃口/不想吃",
                    "sym_nausea": "恶心/反胃",
                    "sym_vomiting": "呕吐",
                    "sym_diarrhea": "腹泻",
                    "sym_constipation": "便秘",
                    "sym_dry_mouth": "口干",  # 新增字段
                    "sym_dysphagia": "吞咽困难",  # 字段名已对齐 models.py
                    "sym_taste_abnormal": "味觉异常/味道不好",
                    "sym_smell_bothers": "食物气味不好",
                    "sym_early_satiety": "吃一点就饱了 (早饱)",
                    "sym_pain_level": "疼痛 (影响进食)"  # 字段名已对齐 models.py
                }
            },

            # ====================================================
            # 2. 进食情况 (对应 CPG-SGA Box 2)
            # 模式: 组合单选 (Grouped Radio)
            # ====================================================
            "intake_status": {
                "title": "近期进食情况评估",
                "mode": "grouped_radio",
                "groups": [
                    {
                        "field": "intake_change_type",  # 新增：对应 2.1 整体饭量
                        "title": "2.1 与正常饮食相比，上月整体饭量？",
                        "options": [
                            {"value": 0, "label": "无改变"},
                            {"value": 1, "label": "大于平常"},
                            {"value": 2, "label": "小于平常"}
                        ]
                    },
                    {
                        "field": "intake_reduction_pct",
                        "title": "如果饭量减少，大约减少了多少？",
                        "options": [
                            {"value": 0, "label": "没减少 (正常)"},
                            {"value": 25, "label": "减少了一点 (<25%)"},
                            {"value": 50, "label": "减少了一半 (25%-50%)"},
                            {"value": 75, "label": "吃得很少 (50%-75%)"},
                            {"value": 100, "label": "基本不吃/禁食 (>75%)"}
                        ]
                    },
                    {
                        "field": "diet_consistency_type",  # 对应 2.2 进食方式
                        "title": "2.2 您现在的进食质地/方式是？",
                        "options": [
                            {"value": 0, "label": "普通饮食，只是饭量下降"},
                            {"value": 1, "label": "可进食少量固体食物"},
                            {"value": 2, "label": "只能进食流食或营养液"},
                            {"value": 3, "label": "每日总体进食量非常少"},
                            {"value": 4, "label": "仅依赖管饲或静脉营养"}  # 对应分值逻辑
                        ]
                    }
                ]
            },

            # ====================================================
            # 3. 活动与体重 (对应 CPG-SGA Box 1 & Box 4)
            # 模式: 组合单选 (Grouped Radio)
            # ====================================================
            "activity_and_weight": {
                "title": "活动能力与体重趋势",
                "mode": "grouped_radio",
                "groups": [
                    {
                        "field": "weight_change_2w_trend",  # 对应 1.2 体重趋势
                        "title": "1.2 最近 2 周体重变化趋势",
                        "options": [
                            {"value": 0, "label": "无改变 (稳定)"},
                            {"value": 1, "label": "下降"},
                            {"value": 2, "label": "增加"}  # 新增
                        ]
                    },
                    {
                        "field": "activity_level",  # 对应 Box 4
                        "title": "Box 4. 上个月的总体活动情况",
                        "options": [
                            {"value": 0, "label": "正常无限制"},
                            {"value": 1, "label": "稍差，但尚能正常活动"},
                            {"value": 2, "label": "多数不胜任，卧床/坐着 <12h"},
                            {"value": 3, "label": "活动很少，多数时间卧床/坐着"},
                            {"value": 4, "label": "卧床不起，很少下床"}
                        ]
                    }
                ]
            }
        }
        log.audit("SYS", "TabManager 配置已全量更新以匹配改良 CPG-SGA 模板")

    def get_popup_config(self, category_key: str) -> dict:
        """获取前端渲染所需的 JSON 配置"""
        group = self.config_registry.get(category_key)
        if not group:
            log.error("SYS", f"未找到配置: {category_key}")
            return {"mode": "error", "title": "配置缺失", "data": []}

        response_data = {
            "category": category_key,
            "title": group["title"],
            "mode": group["mode"],
            "items": []
        }

        if group["mode"] == "multi_select":
            options = []
            for field, label in group["fields"].items():
                options.append({"field": field, "label": label, "value": 1})
            response_data["items"] = options

        elif group["mode"] == "grouped_radio":
            response_data["items"] = group["groups"]

        return response_data

    def map_ui_to_db(self, category_key: str, ui_data: dict) -> dict:
        """将前端提交的数据清洗为符合 DB 规范的字典"""
        log.audit("UI", f"接收数据修正 ({category_key})", ui_data)

        group = self.config_registry.get(category_key)
        db_data = {}
        if not group: return db_data

        try:
            if group["mode"] == "multi_select":
                for field in group["fields"].keys():
                    raw_val = ui_data.get(field)
                    # 严格映射为 0 或 1
                    if raw_val is True or raw_val == 1 or str(raw_val) == "1":
                        db_data[field] = 1
                    else:
                        db_data[field] = 0

            elif group["mode"] == "grouped_radio":
                for item in group["groups"]:
                    field = item["field"]
                    val = ui_data.get(field)
                    if val is not None:
                        db_data[field] = int(val)

        except Exception as e:
            log.error("DATA", f"数据映射异常: {e}")

        return db_data