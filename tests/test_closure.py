from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.domain.contracts import POLICY, RECORDS
from app.errors import BusinessError, Conflict, Forbidden
from tests.support import CatalogCase, EDITOR, PUBLISHER, VIEWER

QUERY = {"text": "birds mud", "day": "2026-12-09", "weather": "dry"}
TARGET = RECORDS[0]["id"]


def new_version():
    record = dict(RECORDS[0])
    record["title"] = "东苇湾泥痕盘·雨后新线"
    record["terms"] = ["birds", "mud", "riverbank", "fish"]
    return record


class StationClosureTests(CatalogCase):
    def operate(self, command, payload, generation, key, actor=PUBLISHER):
        return self.edit("operate", {"command": command, "payload": payload,
                                     "expected_generation": generation}, key, actor)

    def close(self, generation, key="close-station", actor=PUBLISHER):
        return self.operate("close-station", {"id": TARGET}, generation, key, actor)

    def restore(self, generation, record=None, key="restore-card", rid=TARGET):
        return self.operate("restore-card", {"id": rid, "record": record or new_version()}, generation, key)

    def search_ids(self, query=QUERY):
        return {item["id"] for item in self.catalog.search(VIEWER, query)["items"]}

    def test_confirmed_withdrawal_recomputes_relevance_and_reroutes_walking(self):
        generation = self.seed()
        before = self.catalog.search(VIEWER, QUERY)
        self.assertEqual(before["items"][0]["id"], TARGET)
        scores_before = {item["id"]: item["score"] for item in before["items"]}
        self.assertIn(TARGET, before["metadata"]["itineraries"][0]["card_order"])
        closed = self.close(generation)
        self.assertEqual(closed["changed"], [TARGET])
        self.assertEqual(closed["response"], {"id": TARGET, "station_state": "closed"})
        self.assertEqual(closed["generation"], generation + 1)
        after = self.catalog.search(VIEWER, QUERY)
        self.assertNotIn(TARGET, {item["id"] for item in after["items"]})
        scores_after = {item["id"]: item["score"] for item in after["items"]}
        self.assertNotEqual(scores_after["reed-field"], scores_before["reed-field"])
        itineraries = after["metadata"]["itineraries"]
        self.assertEqual(len(itineraries), 1)
        self.assertEqual(itineraries[0]["card_order"], ["reed-field", "silt-ruler"])
        self.assertEqual(itineraries[0]["round_trip_m"], 610)

    def test_withdrawal_does_not_promote_pending_draft(self):
        generation = self.seed()
        draft = dict(RECORDS[1], title="未发布的草稿标题")
        self.edit("ingest", {"events": [{"id": draft["id"], "sequence": 2, "record": draft}]}, "draft")
        with self.assertRaisesRegex(Conflict, "draft differs"):
            self.close(generation, key="close-with-draft")
        self.assertEqual(self.catalog.status()["generation"], generation)
        result = self.catalog.search(VIEWER, QUERY)
        self.assertIn(TARGET, {item["id"] for item in result["items"]})
        titles = {item["id"]: item["title"] for item in result["items"]}
        self.assertEqual(titles[draft["id"]], RECORDS[1]["title"])

    def test_rollback_cannot_bring_withdrawn_card_back(self):
        initial = self.seed()
        closed = self.close(initial)
        rollback = self.edit("rollback", {"expected_generation": closed["generation"],
                                          "target_generation": initial}, "rollback")
        self.assertEqual(rollback["reason"], "rollback")
        self.assertNotIn(TARGET, self.search_ids())
        with self.catalog.store.transaction() as db:
            from app import releases
            snapshot = releases.checked_snapshot(db, releases.get_release(db, rollback["generation"]))
        self.assertNotIn(TARGET, {key for key, _, _ in snapshot})

    def test_concurrent_close_and_publish_only_one_wins(self):
        before = self.seed()
        staged = self.edit("stage", {"policy": {**POLICY, "marker": "rain-plan"}}, "stage")["revision"]
        gate = Barrier(2)

        def run(kind):
            gate.wait(timeout=5)
            try:
                if kind == "close":
                    return self.close(before, key="close-race")["generation"]
                return self.edit("publish", {"revision": staged,
                                             "expected_generation": before}, "publish-race")["generation"]
            except Conflict:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, ["close", "publish"]))
        self.assertEqual(results.count("conflict"), 1)
        self.assertEqual(self.catalog.status()["generation"], before + 1)
        if isinstance(results[0], int):
            self.edit("publish", {"revision": staged, "expected_generation": before + 1}, "publish-retry")
        else:
            self.close(before + 1, key="close-retry")
        self.assertEqual(self.catalog.status()["generation"], before + 2)
        self.assertNotIn(TARGET, self.search_ids())

    def test_restore_publishes_new_card_and_matching_index_together(self):
        generation = self.seed()
        closed = self.close(generation)
        self.assertNotIn(TARGET, self.search_ids())
        restored = self.restore(closed["generation"])
        self.assertEqual(restored["changed"], [TARGET])
        self.assertEqual(restored["response"], {"id": TARGET, "station_state": "restored"})
        self.assertEqual(restored["generation"], closed["generation"] + 1)
        result = self.catalog.search(VIEWER, QUERY)
        self.assertEqual(result["metadata"]["status"], "ok")
        titles = {item["id"]: item["title"] for item in result["items"]}
        self.assertEqual(titles[TARGET], new_version()["title"])
        fish = self.catalog.search(VIEWER, {"text": "fish", "day": "2026-12-09", "weather": "dry"})
        self.assertEqual(fish["items"][0]["id"], TARGET)

    def test_failed_restore_keeps_station_hidden(self):
        generation = self.seed()
        closed = self.close(generation)
        for index, record in enumerate((dict(new_version(), weather=["hurricane"]),
                                        {key: value for key, value in new_version().items() if key != "terms"},
                                        dict(new_version(), chainage_m=-5),
                                        dict(new_version(), start="2027-03-01", end="2027-01-01"))):
            with self.subTest(record=record), self.assertRaises(BusinessError):
                self.restore(closed["generation"], record=record, key=f"bad-{index}")
        with self.assertRaises(Conflict):
            self.restore(generation, key="stale-generation")
        self.assertEqual(self.catalog.status()["generation"], closed["generation"])
        self.assertNotIn(TARGET, self.search_ids())

    def test_restore_requires_hidden_station_and_matching_id(self):
        generation = self.seed()
        with self.assertRaisesRegex(BusinessError, "edit-card"):
            self.restore(generation, key="restore-online")
        closed = self.close(generation)
        with self.assertRaisesRegex(BusinessError, "不一致"):
            self.restore(closed["generation"], record=dict(new_version(), id="other"), key="id-mismatch")
        self.assertNotIn(TARGET, self.search_ids())

    def test_close_requires_online_card_and_publish_permission(self):
        generation = self.seed()
        with self.assertRaises(Forbidden):
            self.close(generation, key="editor-close", actor=EDITOR)
        with self.assertRaises(Forbidden):
            self.close(generation, key="viewer-close", actor=VIEWER)
        with self.assertRaises(BusinessError):
            self.operate("close-station", {"id": TARGET, "extra": 1}, generation, "bad-payload")
        closed = self.close(generation)
        with self.assertRaisesRegex(BusinessError, "在线站卡"):
            self.close(closed["generation"], key="close-again")
        with self.assertRaisesRegex(BusinessError, "在线站卡"):
            self.operate("close-station", {"id": "unknown-station"}, closed["generation"], "close-unknown")
