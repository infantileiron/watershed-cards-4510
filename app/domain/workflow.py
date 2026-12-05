from datetime import date

from .engine import WEATHER, live_cards
from .postings import tokenize, update_index

CARD_FIELDS = {"title", "terms", "route", "chainage_m", "visit_minutes", "start", "end", "release", "weather"}


def _is_day(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _checked_card(raw, rid):
    if not isinstance(raw, dict):
        raise ValueError("新版观测卡须为对象")
    if not CARD_FIELDS <= set(raw) or set(raw) - CARD_FIELDS - {"id"}:
        raise ValueError("新版观测卡字段须为 " + "、".join(sorted(CARD_FIELDS)))
    if raw.get("id", rid) != rid:
        raise ValueError("站卡编号与待恢复站点不一致")
    record = {**raw, "id": rid}
    if not isinstance(record["title"], str) or not 1 <= len(record["title"].strip()) <= 80:
        raise ValueError("标题须为 1 至 80 字")
    terms = record["terms"]
    if not isinstance(terms, list) or not 1 <= len(terms) <= 15 or any(
        not isinstance(term, str) or len(term) > 30 or len(tokenize(term)) != 1 for term in terms
    ):
        raise ValueError("主题词须为 1 至 15 个独立检索词")
    weather = record["weather"]
    if not isinstance(weather, list) or not weather or any(
        not isinstance(item, str) or item not in WEATHER for item in weather
    ):
        raise ValueError("开放天气超出范围")
    if not isinstance(record["route"], str) or not 1 <= len(record["route"]) <= 40:
        raise ValueError("步行路线须为 1 至 40 字")
    if type(record["chainage_m"]) is not int or not 1 <= record["chainage_m"] <= 100000:
        raise ValueError("里程桩号须为 1 至 100000 整数")
    if type(record["visit_minutes"]) is not int or not 1 <= record["visit_minutes"] <= 600:
        raise ValueError("停留分钟须为 1 至 600 整数")
    if any(not _is_day(record[field]) for field in ("start", "end", "release")):
        raise ValueError("日期须为 YYYY-MM-DD")
    if record["start"] > record["end"]:
        raise ValueError("开放起始须不晚于开放结束")
    return record


def apply(command, payload, records, policy, context):
    live = live_cards(records)
    if command == "edit-card":
        if set(payload) != {"id", "patch"} or not isinstance(payload["id"], str) or payload["id"] not in live:
            raise ValueError("须指定已有站卡与 patch")
        row = live[payload["id"]]
        patch = payload["patch"]
        if not isinstance(patch, dict) or not patch or patch.keys() - {"title", "terms", "weather"}:
            raise ValueError("只支持标题、主题词与可访问天气")
        if "title" in patch and (not isinstance(patch["title"], str) or not 1 <= len(patch["title"].strip()) <= 80):
            raise ValueError("标题须为 1 至 80 字")
        if "terms" in patch:
            terms = patch["terms"]
            if not isinstance(terms, list) or not 1 <= len(terms) <= 15 or any(
                not isinstance(term, str) or len(term) > 30 or len(tokenize(term)) != 1 for term in terms
            ):
                raise ValueError("主题词须为 1 至 15 个独立检索词")
        if "weather" in patch:
            weather = patch["weather"]
            if not isinstance(weather, list) or not weather or any(
                not isinstance(item, str) or item not in WEATHER for item in weather
            ):
                raise ValueError("开放天气超出范围")
        changed = {**row, **patch}
        return {"changes": [changed], "response": {"id": row["id"], "index_state": "reindex_required"}}
    if command == "close-station":
        if set(payload) != {"id"} or not isinstance(payload["id"], str) or payload["id"] not in live:
            raise ValueError("须指定在线站卡")
        return {"changes": [{"id": payload["id"], "withdrawn": True}],
                "response": {"id": payload["id"], "station_state": "closed"}}
    if command == "restore-card":
        if set(payload) != {"id", "record"} or not isinstance(payload["id"], str):
            raise ValueError("须指定待恢复站点与新版观测卡")
        rid = payload["id"]
        if rid in live:
            raise ValueError("站卡仍在线，请改用 edit-card")
        record = _checked_card(payload["record"], rid)
        index = update_index(policy["index"], {**live, rid: record}, {rid})
        return {"changes": [record], "policy": {**policy, "index": index},
                "response": {"id": rid, "station_state": "restored"}}
    if command != "reindex-cards":
        raise ValueError("未知索引动作")
    if set(payload) != {"ids"} or not isinstance(payload["ids"], list) or not 1 <= len(payload["ids"]) <= 50:
        raise ValueError("须提供 1 至 50 个待重建站卡编号")
    if any(not isinstance(rid, str) or rid not in live and rid not in policy["index"]["checksums"]
           for rid in payload["ids"]):
        raise ValueError("请求中存在未知站卡")
    ids = set(payload["ids"])
    updated = update_index(policy["index"], live, ids)
    return {"policy": {**policy, "index": updated}, "response": {"reindexed": sorted(ids)}}
