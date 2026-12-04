from .engine import WEATHER, live_cards
from .postings import tokenize, update_index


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
