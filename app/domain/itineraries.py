from collections import defaultdict
from math import ceil, log


def rank(query_terms, index, live):
    scores = defaultdict(float)
    matches = defaultdict(list)
    for term in query_terms:
        ids = set(index["terms"].get(term, [])) & live.keys()
        weight = 1 + log((1 + len(live)) / (1 + len(ids)))
        for rid in ids:
            scores[rid] += weight
            matches[rid].append(term)
    return sorted(scores, key=lambda rid: (-scores[rid], live[rid]["chainage_m"], rid)), scores, matches


def itinerary(items, budget):
    grouped = defaultdict(list)
    for row in items:
        grouped[row["route"]].append(row)
    itineraries = []
    for route, rows in sorted(grouped.items()):
        positions = sorted(rows, key=lambda row: (row["chainage_m"], row["id"]))
        meters = 2 * positions[-1]["chainage_m"]
        if meters <= budget:
            itineraries.append({
                "route": route, "card_order": [r["id"] for r in positions],
                "round_trip_m": meters, "estimated_minutes": ceil(meters / 55) + sum(r["visit_minutes"] for r in positions),
            })
    return itineraries
