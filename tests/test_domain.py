import unittest

from app.domain.contracts import DEMOS, OTHER_POLICY, POLICY, RECORDS
from app.domain.engine import evaluate
from app.domain.workflow import apply


class WatershedTests(unittest.TestCase):
    def search(self, **updates):
        return evaluate({"text": "birds", "day": "2026-12-09", "weather": "dry", **updates}, RECORDS, POLICY, {})

    def test_demos(self):
        for query, expected in DEMOS:
            result = evaluate(query, RECORDS[::-1], POLICY, {})["items"]
            self.assertEqual(result[0]["id"] if result else None, expected)

    def test_date_embargo_then_unblocks(self):
        self.assertEqual(self.search()["metadata"]["excluded"]["embargo"], 1)
        self.assertIn("south-pool", {r["id"] for r in self.search(day="2026-12-16")["items"]})

    def test_itinerary_orders_by_chainage(self):
        itinerary = self.search(text="birds mud")["metadata"]["itineraries"][0]
        self.assertEqual(itinerary["card_order"], ["reed-field", "reed-east", "silt-ruler"])
        self.assertEqual(itinerary["round_trip_m"], 610)

    def test_stale_document_veto_even_if_old_term_matches(self):
        patch = apply("edit-card", {"id": "reed-east", "patch": {"terms": ["fish"]}}, RECORDS, POLICY, {})
        rows = [r for r in RECORDS if r["id"] != "reed-east"] + patch["changes"]
        result = evaluate(DEMOS[0][0], rows, POLICY, {})
        self.assertEqual(result["metadata"]["stale_count"], 1)
        self.assertNotIn("reed-east", {r["id"] for r in result["items"]})

    def test_partial_reindex_replaces_old_term_and_keeps_other_digests(self):
        patch = apply("edit-card", {"id": "reed-east", "patch": {"terms": ["fish"]}}, RECORDS, POLICY, {})
        rows = [r for r in RECORDS if r["id"] != "reed-east"] + patch["changes"]
        new = apply("reindex-cards", {"ids": ["reed-east"]}, rows, POLICY, {})["policy"]
        self.assertNotIn("reed-east", new["index"]["terms"]["birds"])
        self.assertEqual(new["index"]["checksums"]["reed-field"], POLICY["index"]["checksums"]["reed-field"])
        query = dict(DEMOS[0][0], text="fish")
        self.assertEqual(evaluate(query, rows, new, {})["items"][0]["id"], "reed-east")

    def test_preview_park_closure(self):
        self.assertEqual(evaluate(DEMOS[1][0], RECORDS, OTHER_POLICY, {})["metadata"]["status"], "weather_closure")

    def test_rejects_bad_date_and_unknown_reindex(self):
        with self.assertRaises(ValueError):
            self.search(day="2026-02-30")
        with self.assertRaises(ValueError):
            apply("reindex-cards", {"ids": ["unknown"]}, RECORDS, POLICY, {})
