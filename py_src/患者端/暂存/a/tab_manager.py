import json
from logger_module import get_logger

log = get_logger("TabManager")

class TabManager:
    """
    选项卡管理器：负责结构化数据的配置生成与字段映射
    """
    def __init__(self):
        # 补齐了之前被缩减的单选配置项
        self.config_registry = {
            "digestive_symptoms": {
                "title": "消化系统症状勾选",
                "mode": 1,
                "fields": {
                    "has_nausea": "恶心", "has_vomiting": "呕吐", "has_diarrhea": "腹泻",
                    "has_constipation": "便秘", "has_mouth_dry": "口干", "has_dysphagia": "吞咽困难",
                    "has_early_satiety": "早饱感", "has_anorexia": "厌食"
                }
            },
            "intake_status": {
                "title": "近期进食情况选择",
                "mode": 2,
                "fields": {
                    "intake_reduction_ratio": ["没减少", "减少1/4", "减少1/2", "几乎没吃"],
                    "diet_consistency": ["普通饭", "软食", "半流质", "全流质", "仅营养补充"]
                }
            },
            "activity_and_weight": {
                "title": "日常活动与体重趋势",
                "mode": 2,
                "fields": {
                    "activity_level": ["正常活动", "活动受限", "大部分时间卧床", "完全卧床"],
                    "weight_change_2w_trend": ["明显下降", "轻微下降", "基本稳定", "体重增加"]
                }
            }
        }
        log.audit("SYS", "TabManager 映射配置全量加载完成")

    def get_popup_config(self, category_key: str) -> dict:
        group = self.config_registry.get(category_key)
        if not group:
            log.error("SYS", f"未找到配置: {category_key}")
            return {"mode": 0, "text": "暂无选项卡", "options": []}

        options_list = []
        for field, label in group["fields"].items():
            # 模式 2 支持子选项列表
            if isinstance(label, list):
                options_list.append({"field": field, "label": field, "sub_options": label})
            else:
                options_list.append({"field": field, "label": label})

        config = {
            "title": group["title"],
            "mode": group["mode"],
            "options": options_list,
            "category": category_key
        }
        log.audit("SYS", f"触发选项卡: {category_key}")
        return config

    def map_ui_to_db(self, category_key: str, ui_data: dict) -> dict:
        log.audit("UI", f"映射前端数据 ({category_key})", ui_data)
        group = self.config_registry.get(category_key)
        db_data = {}
        if not group: return db_data

        if group["mode"] == 1:
            for field in group["fields"].keys():
                db_data[field] = ui_data.get(field, False)
        elif group["mode"] == 2:
            # 模式 2 直接透传用户选择的字符串
            db_data = ui_data

        log.audit("DB", "映射完成", db_data)
        return db_data