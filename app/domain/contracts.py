from .postings import create_index

PROFILE = {
    "title": "汀苇流域馆·自然步道观测卡检索",
    "summary": "流域科普馆把样线站点的物候观测卡按天气、开放日与访问距离检索，再交给讲解员核对步行串点。",
    "direction": "倒排检索、局部索引更新与开放门控",
    "object": "样线站点观测卡、主题词、开放窗口、索引单卡校验码",
    "outcome": "按主题相关性与步行顺序输出可用站卡，标记索引陈旧及受限原因",
    "workflow": [
        "08:00 导入新一轮冬季观测卡",
        "08:15 依访客偏好查询河岸泥痕与留鸟",
        "08:20 降雨后重新核对临水站卡和最大步行范围",
        "08:25 编辑单卡发现倒排指纹落后，结果暂时剔除该卡",
        "08:27 局部重建改动卡倒排，确认其余索引保持一致",
    ],
}

RECORDS = [
    {"id": "reed-east", "title": "东苇湾泥痕盘", "terms": ["birds", "mud", "riverbank"],
     "route": "east", "chainage_m": 220, "visit_minutes": 14, "start": "2026-11-01",
     "end": "2027-02-28", "release": "2026-11-01", "weather": ["dry"]},
    {"id": "reed-field", "title": "流域站连廊留鸟望台", "terms": ["birds", "reeds", "survey"],
     "route": "east", "chainage_m": 110, "visit_minutes": 10, "start": "2026-11-01",
     "end": "2027-02-28", "release": "2026-11-01", "weather": ["dry", "rain"]},
    {"id": "south-pool", "title": "南汊冬季浅滩", "terms": ["birds", "riverbank"],
     "route": "south", "chainage_m": 615, "visit_minutes": 16, "start": "2026-11-20",
     "end": "2027-01-20", "release": "2026-12-15", "weather": ["dry"]},
    {"id": "silt-ruler", "title": "横滩冲刷刻度尺", "terms": ["mud", "riverbank", "survey"],
     "route": "east", "chainage_m": 305, "visit_minutes": 17, "start": "2026-11-01",
     "end": "2027-02-28", "release": "2026-11-01", "weather": ["dry", "rain"]},
]
POLICY = {"index": create_index(RECORDS), "closed_weather": ["storm"]}
OTHER_POLICY = {**POLICY, "closed_weather": ["storm", "rain"]}
DEMOS = [
    ({"text": "birds mud", "day": "2026-12-09", "weather": "dry"}, "reed-east"),
    ({"text": "birds", "day": "2026-12-09", "weather": "rain"}, "reed-field"),
    ({"text": "mud", "day": "2026-12-09", "weather": "dry", "walk_m": 400}, None),
    ({"text": "birds", "day": "2026-12-09", "weather": "storm"}, None),
]
COMMANDS = {
    "edit-card": "修改标题、索引主题词或开放天气，等待局部索引更新",
    "reindex-cards": "只对指定站卡更新倒排项及内容指纹",
    "close-station": "确认撤下封闭站点站卡，新查询按剩余在线站卡重算相关度并重排步行路线",
    "restore-card": "馆员指定新版站卡与匹配索引一起发布，站点恢复检索，切换失败继续隐藏",
}
