from datetime import date

from .itineraries import itinerary, rank
from .postings import digest, tokenize

WEATHER = {"dry", "rain", "storm"}


def live_cards(records):
    return {r["id"]: r for r in records if not r.get("withdrawn")}


def query_values(query):
    if set(query) - {"text", "day", "weather", "walk_m", "limit"}:
        raise ValueError("查询字段不受支持")
    if not isinstance(query.get("text"), str) or not 1 <= len(query["text"]) <= 180:
        raise ValueError("查询词须为 1 至 180 字")
    terms = sorted(set(tokenize(query["text"])))
    day = query.get("day")
    if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
        raise ValueError("day 须为 YYYY-MM-DD")
    weather = query.get("weather")
    if not isinstance(weather, str) or weather not in WEATHER:
        raise ValueError("weather 须为 dry、rain 或 storm")
    budget = query.get("walk_m", 1600)
    limit = query.get("limit", 10)
    if type(budget) is not int or not 100 <= budget <= 6000:
        raise ValueError("walk_m 须为 100 至 6000 整数")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("limit 须为 1 至 50 整数")
    return terms, day, weather, budget, limit


def exclusion(row, day, weather, budget):
    if day < row["release"]:
        return "embargo"
    if not row["start"] <= day <= row["end"]:
        return "outside_season"
    if weather not in row["weather"]:
        return "weather"
    if 2 * row["chainage_m"] > budget:
        return "walking_budget"
    return None


def evaluate(query, records, policy, context):
    query_terms, day, weather, budget, limit = query_values(query)
    if weather in policy["closed_weather"]:
        return {"items": [], "metadata": {"status": "weather_closure", "itineraries": []}}
    live, index = live_cards(records), policy["index"]
    stale = {rid for rid, row in live.items() if index["checksums"].get(rid) != digest(row)}
    fresh = {rid: row for rid, row in live.items() if rid not in stale}
    ordered, scores, matches = rank(query_terms, index, fresh)
    items, excluded = [], {}
    for rid in ordered:
        row = fresh[rid]
        reason = exclusion(row, day, weather, budget)
        if reason:
            excluded[reason] = excluded.get(reason, 0) + 1
            continue
        items.append({"id": rid, "title": row["title"], "route": row["route"],
                      "chainage_m": row["chainage_m"], "visit_minutes": row["visit_minutes"],
                      "score": round(scores[rid], 4), "matched": matches[rid]})
    permitted = items[:limit]
    return {"items": permitted, "metadata": {
        "status": "index_review" if stale else "ok", "stale_count": len(stale),
        "excluded": excluded, "itineraries": itinerary(permitted, budget),
    }}
